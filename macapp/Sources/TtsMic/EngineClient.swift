import Foundation
import Observation

/// Spawns the Python helper and exchanges newline-delimited JSON with it.
@MainActor
@Observable
final class EngineClient {
    static let shared = EngineClient()

    let model = EngineModel()
    private var process: Process?
    private var stdin: FileHandle?
    private var stdoutRead: FileHandle?
    private var readerTask: Task<Void, Never>?
    private var restartTask: Task<Void, Never>?
    private var lineBuffer = LineBuffer()
    private var intentionalStop = false
    private var restartPolicy = RestartPolicy()
    /// Bumped on every start()/stop() so a stale terminationHandler from a
    /// process we already replaced can't drive a restart (double-spawn race).
    private var generation = 0
    private var lastSpawn = Date.distantPast
    /// A helper that stays up this long earns a fresh retry budget.
    private let stableUptime: TimeInterval = 30

    // ----- lifecycle -----

    func start() {
        intentionalStop = false
        generation += 1
        restartPolicy.reset()
        spawn(resync: false)
    }

    func stop() {
        intentionalStop = true
        generation += 1
        restartTask?.cancel()
        restartTask = nil
        teardownReader()
        process?.terminate()
        process = nil
        stdin = nil
        model.running = false
    }

    /// Cancel stdout consumption and detach the pipe's readabilityHandler so a
    /// dying process's final flush can't call ingest() after we've torn down.
    private func teardownReader() {
        readerTask?.cancel()
        readerTask = nil
        stdoutRead?.readabilityHandler = nil
        stdoutRead = nil
    }

    private func spawn(resync: Bool) {
        teardownReader()

        let (exe, args, cwd) = EngineLauncher.command()
        guard FileManager.default.isExecutableFile(atPath: exe) else {
            model.banner = "Engine not found at \(exe). Set TTSMIC_REPO to the repo path."
            model.bannerKind = "error"
            model.running = false
            return
        }

        let process = Process()
        process.executableURL = URL(fileURLWithPath: exe)
        process.arguments = args
        process.currentDirectoryURL = cwd

        let stdinPipe = Pipe()
        let stdoutPipe = Pipe()
        let stderrPipe = Pipe()
        process.standardInput = stdinPipe
        process.standardOutput = stdoutPipe
        process.standardError = stderrPipe
        lineBuffer = LineBuffer()

        let myGen = generation
        process.terminationHandler = { [weak self] _ in
            let err = String(data: stderrPipe.fileHandleForReading.availableData, encoding: .utf8) ?? ""
            Task { @MainActor in self?.handleTermination(generation: myGen, stderr: err) }
        }

        do {
            try process.run()
        } catch {
            model.banner = "Could not start the engine: \(error.localizedDescription)"
            model.bannerKind = "error"
            model.running = false
            return
        }

        // Ordered, main-actor stdout consumption: a single consumer over an
        // AsyncStream preserves chunk order (independent per-chunk Tasks do not),
        // captures self weakly (no retain cycle), and ends cleanly on teardown.
        let readHandle = stdoutPipe.fileHandleForReading
        stdoutRead = readHandle
        let stream = AsyncStream<Data> { continuation in
            readHandle.readabilityHandler = { handle in
                let data = handle.availableData
                if data.isEmpty {
                    continuation.finish()
                } else {
                    continuation.yield(data)
                }
            }
            continuation.onTermination = { _ in readHandle.readabilityHandler = nil }
        }
        readerTask = Task { @MainActor [weak self] in
            for await data in stream { self?.ingest(data) }
        }

        self.process = process
        self.stdin = stdinPipe.fileHandleForWriting
        self.lastSpawn = Date()
        model.running = true
        send(["action": "ready"])
        if resync {
            // Re-apply the UI's current selection to the fresh helper. The helper
            // echoes setDevices back, correcting the defaults that `ready` pushed.
            send(["action": "setLanguage", "code": model.language])
            if !model.selectedDevices.isEmpty {
                send(["action": "setDevices", "names": model.selectedDevices])
            }
        }
    }

    /// Fired when the helper exits. Auto-restarts with bounded backoff unless the
    /// exit was intentional, superseded by a newer generation, or past the cap.
    private func handleTermination(generation gen: Int, stderr: String) {
        guard gen == generation, !intentionalStop else { return }
        teardownReader()
        model.running = false
        model.status = "idle"  // don't leave the dot stuck on synthesizing/playing
        stdin = nil
        process = nil

        // A helper that ran healthily earns a fresh retry budget — only rapid
        // consecutive crashes should exhaust the cap.
        if Date().timeIntervalSince(lastSpawn) > stableUptime {
            restartPolicy.reset()
        }

        guard restartPolicy.canRetry else {
            let detail = lastLine(of: stderr).map { " (\($0))" } ?? ""
            model.banner = "Engine failed repeatedly\(detail). Quit and relaunch."
            model.bannerKind = "error"
            return
        }
        model.banner = "Engine stopped — restarting…"
        model.bannerKind = "warn"
        let delay = restartPolicy.nextDelay()
        let myGen = gen
        restartTask = Task { @MainActor [weak self] in
            try? await Task.sleep(for: .seconds(delay))
            guard let self, !Task.isCancelled,
                  myGen == self.generation, !self.intentionalStop else { return }
            self.spawn(resync: true)
        }
    }

    private func lastLine(of text: String) -> String? {
        text.split(whereSeparator: \.isNewline).last.map(String.init)
    }

    // ----- commands -----

    func speak(_ text: String) { send(["action": "speak", "text": text]) }
    func replay(_ text: String) { send(["action": "replay", "text": text]) }
    func setLanguage(_ code: String) {
        model.language = code
        send(["action": "setLanguage", "code": code])
    }
    func setDevices(_ names: [String]) {
        model.selectedDevices = names
        send(["action": "setDevices", "names": names])
    }

    /// Encode a command dict to JSON (testable seam).
    static func encode(_ command: [String: Any]) -> Data? {
        try? JSONSerialization.data(withJSONObject: command)
    }

    private func send(_ command: [String: Any]) {
        guard let stdin, let data = Self.encode(command) else { return }
        var packet = data
        packet.append(0x0A)
        do {
            try stdin.write(contentsOf: packet)
        } catch {
            // Broken pipe: the helper is gone. Drop the write rather than crash;
            // terminationHandler will drive the restart.
            self.stdin = nil
        }
    }

    // ----- inbound JSON events -----

    private func ingest(_ data: Data) {
        for line in lineBuffer.append(data) {
            if let event = try? JSONSerialization.jsonObject(with: line) as? [String: Any] {
                applyEvent(event)
            }
        }
    }

    /// Apply one decoded event to the model (testable seam).
    func applyEvent(_ event: [String: Any]) {
        switch event["action"] as? String {
        case "setStatus":
            model.status = event["status"] as? String ?? model.status
        case "setEngine":
            model.engine = event["name"] as? String ?? model.engine
        case "setLanguages":
            if let list = event["list"] as? [[String: Any]] {
                model.languages = list.compactMap { item in
                    guard let code = item["code"] as? String else { return nil }
                    return Language(code: code, name: item["name"] as? String ?? code)
                }
            }
            model.language = event["current"] as? String ?? model.language
        case "setDevices":
            model.devices = event["list"] as? [String] ?? model.devices
            model.selectedDevices = event["selected"] as? [String] ?? model.selectedDevices
        case "setRecent":
            model.recent = event["list"] as? [String] ?? []
        case "setBanner":
            model.banner = event["text"] as? String ?? ""
            model.bannerKind = event["kind"] as? String ?? "warn"
        default:
            break
        }
    }
}
