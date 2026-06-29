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
    private var lineBuffer = LineBuffer()
    private var intentionalStop = false
    private var restartPolicy = RestartPolicy()

    // ----- lifecycle -----

    func start() {
        intentionalStop = false
        restartPolicy.reset()
        spawn(resync: false)
    }

    func stop() {
        intentionalStop = true
        process?.terminate()
        process = nil
        stdin = nil
        model.running = false
    }

    private func spawn(resync: Bool) {
        let (exe, args, cwd) = EngineLauncher.command()
        let process = Process()
        process.executableURL = URL(fileURLWithPath: exe)
        process.arguments = args
        process.currentDirectoryURL = cwd

        let stdinPipe = Pipe()
        let stdoutPipe = Pipe()
        process.standardInput = stdinPipe
        process.standardOutput = stdoutPipe
        lineBuffer = LineBuffer()

        stdoutPipe.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            guard !data.isEmpty else { return }
            Task { @MainActor in self.ingest(data) }
        }
        process.terminationHandler = { [weak self] _ in
            Task { @MainActor in self?.handleTermination() }
        }

        do {
            try process.run()
        } catch {
            model.banner = "Could not start the engine: \(error.localizedDescription)"
            model.bannerKind = "error"
            model.running = false
            return
        }

        self.process = process
        self.stdin = stdinPipe.fileHandleForWriting
        model.running = true
        send(["action": "ready"])
        if resync {
            // Re-apply the UI's current selection to the fresh helper.
            send(["action": "setLanguage", "code": model.language])
            if !model.selectedDevices.isEmpty {
                send(["action": "setDevices", "names": model.selectedDevices])
            }
        }
    }

    /// Fired when the helper exits. Auto-restarts with bounded backoff unless
    /// the exit was intentional (app quit) or the retry cap is hit.
    private func handleTermination() {
        guard !intentionalStop else { return }
        model.running = false
        stdin = nil
        process = nil

        guard restartPolicy.canRetry else {
            model.banner = "Engine failed repeatedly. Quit and relaunch."
            model.bannerKind = "error"
            return
        }
        model.banner = "Engine stopped — restarting…"
        model.bannerKind = "warn"
        let delay = restartPolicy.nextDelay()
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(delay))
            if !self.intentionalStop { self.spawn(resync: true) }
        }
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
        stdin.write(data)
        stdin.write(Data([0x0A]))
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
