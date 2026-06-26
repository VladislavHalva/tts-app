import Foundation

/// Resolves how to launch the Python engine helper.
///
/// This is the distributability seam: today it returns the repo venv's Python
/// running `-m tts_mic.engine_server`; a future frozen-binary build would
/// return that binary instead, with no change to `EngineClient`.
enum EngineLauncher {
    static func command() -> (executable: String, arguments: [String], cwd: URL) {
        let repo = repoRoot()
        if let python = ProcessInfo.processInfo.environment["TTSMIC_PYTHON"] {
            return (python, ["-m", "tts_mic.engine_server"], repo)
        }
        let venvPython = repo.appendingPathComponent(".venv/bin/python").path
        return (venvPython, ["-m", "tts_mic.engine_server"], repo)
    }

    /// Walk up from the executable to the repo root.
    /// `<repo>/macapp/dist/TtsMic.app/Contents/MacOS/TtsMic` → `<repo>`.
    static func repoRoot() -> URL {
        if let override = ProcessInfo.processInfo.environment["TTSMIC_REPO"] {
            return URL(fileURLWithPath: override)
        }
        var url = Bundle.main.executableURL
            ?? URL(fileURLWithPath: CommandLine.arguments.first ?? ".")
        for _ in 0..<6 { url.deleteLastPathComponent() }
        return url
    }
}
