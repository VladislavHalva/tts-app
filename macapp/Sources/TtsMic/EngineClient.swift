import Foundation
import Observation

struct Language: Identifiable, Hashable {
    let code: String
    let name: String
    var id: String { code }
}

/// Observable state the bar renders — fed by the helper's JSON events.
@MainActor
@Observable
final class EngineModel {
    var status: String = "idle"
    var engine: String = ""
    var languages: [Language] = [Language(code: "en", name: "English")]
    var language: String = "en"
    var devices: [String] = []
    var selectedDevices: [String] = []
    var recent: [String] = []
    var banner: String = ""
    var bannerKind: String = "warn"
    var running: Bool = false
}

/// Spawns the Python helper and exchanges newline-delimited JSON with it.
@MainActor
@Observable
final class EngineClient {
    static let shared = EngineClient()

    let model = EngineModel()
    private var process: Process?
    private var stdin: FileHandle?
    private var buffer = Data()

    // ----- lifecycle -----

    func start() {
        let (exe, args, cwd) = EngineLauncher.command()
        let process = Process()
        process.executableURL = URL(fileURLWithPath: exe)
        process.arguments = args
        process.currentDirectoryURL = cwd

        let stdinPipe = Pipe()
        let stdoutPipe = Pipe()
        process.standardInput = stdinPipe
        process.standardOutput = stdoutPipe

        stdoutPipe.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            guard !data.isEmpty else { return }
            Task { @MainActor in self.ingest(data) }
        }

        do {
            try process.run()
        } catch {
            model.banner = "Could not start the engine: \(error.localizedDescription)"
            model.bannerKind = "error"
            return
        }

        self.process = process
        self.stdin = stdinPipe.fileHandleForWriting
        model.running = true
        send(["action": "ready"])
    }

    func stop() {
        process?.terminate()
        process = nil
        stdin = nil
        model.running = false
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

    private func send(_ command: [String: Any]) {
        guard let stdin,
              let data = try? JSONSerialization.data(withJSONObject: command) else { return }
        stdin.write(data)
        stdin.write(Data([0x0A]))
    }

    // ----- inbound JSON events -----

    private func ingest(_ data: Data) {
        buffer.append(data)
        while let newline = buffer.firstIndex(of: 0x0A) {
            let line = buffer.subdata(in: buffer.startIndex..<newline)
            buffer.removeSubrange(buffer.startIndex...newline)
            if let event = try? JSONSerialization.jsonObject(with: line) as? [String: Any] {
                apply(event)
            }
        }
    }

    private func apply(_ event: [String: Any]) {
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
