import Observation

/// A supported synthesis language.
struct Language: Identifiable, Hashable {
    let code: String
    let name: String
    var id: String { code }
}

/// Observable UI state, fed by the engine helper's JSON events and rendered by
/// the bar. The single source of truth the views bind to.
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
