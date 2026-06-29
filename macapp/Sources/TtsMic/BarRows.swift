import SwiftUI

/// Row 1: the text input, the prominent send action, and the language picker.
struct InputRow: View {
    let model: EngineModel
    let client: EngineClient
    @Binding var text: String

    var body: some View {
        HStack(spacing: 8) {
            TextField("Speak…", text: $text)
                .textFieldStyle(.plain)
                .font(.system(size: 14))
                .padding(.horizontal, 12)
                .padding(.vertical, 10)
                .onSubmit(speak)

            Button(action: speak) {
                Image(systemName: "play.fill").frame(width: 16, height: 16)
            }
            .buttonStyle(.glassProminent)
            .help("Speak (⏎)")

            LanguageMenu(model: model, client: client)
        }
    }

    private func speak() {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        client.speak(trimmed)
        text = ""
    }
}

/// The language picker, scaling to any number of languages.
struct LanguageMenu: View {
    let model: EngineModel
    let client: EngineClient

    var body: some View {
        Menu(model.language.uppercased()) {
            ForEach(model.languages) { lang in
                Button(lang.name) { client.setLanguage(lang.code) }
            }
        }
        .menuStyle(.button)
        .buttonStyle(.glass)
        .fixedSize()
    }
}

/// Row 2: the Devices and Recent menus.
struct ControlsRow: View {
    let model: EngineModel
    let client: EngineClient

    var body: some View {
        HStack(spacing: 8) {
            DeviceMenu(model: model, client: client).frame(maxWidth: .infinity)
            RecentMenu(model: model, client: client).frame(maxWidth: .infinity)
        }
    }
}

/// Multi-select output-device picker.
struct DeviceMenu: View {
    let model: EngineModel
    let client: EngineClient

    var body: some View {
        Menu {
            ForEach(model.devices, id: \.self) { device in
                Button { toggle(device) } label: {
                    if isSelected(device) {
                        Label(device, systemImage: "checkmark")
                    } else {
                        Text(device)
                    }
                }
            }
        } label: {
            Label("Devices", systemImage: "speaker.wave.2")
        }
        .buttonStyle(.glass)
    }

    private func isSelected(_ device: String) -> Bool {
        let d = device.lowercased()
        // One-directional: a selector pattern (e.g. "BlackHole") matches the full
        // device name ("BlackHole 2ch"). A symmetric match would let "AirPods" and
        // "AirPods Pro" cross-select, and an empty selector match every device.
        return model.selectedDevices.contains { sel in
            let s = sel.lowercased()
            return !s.isEmpty && d.contains(s)
        }
    }

    private func toggle(_ device: String) {
        var on = model.devices.filter { isSelected($0) }
        if on.contains(device) {
            on.removeAll { $0 == device }
        } else {
            on.append(device)
        }
        client.setDevices(on)
    }
}

/// Recent-utterances menu; each entry re-fires.
struct RecentMenu: View {
    let model: EngineModel
    let client: EngineClient

    var body: some View {
        Menu {
            if model.recent.isEmpty {
                Text("nothing yet")
            } else {
                ForEach(model.recent, id: \.self) { line in
                    Button(line) { client.replay(line) }
                }
            }
        } label: {
            Label("Recent", systemImage: "clock")
        }
        .buttonStyle(.glass)
    }
}

/// Row 3: the active engine, the live status dot, and the prerequisite banner.
struct StatusRow: View {
    let model: EngineModel

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 6) {
                Text(model.engine.uppercased())
                    .font(.system(size: 10, design: .monospaced))
                    .foregroundStyle(.secondary)
                Spacer()
                Circle().fill(statusColor).frame(width: 7, height: 7)
                Text(model.status)
                    .font(.system(size: 10, design: .monospaced))
                    .foregroundStyle(.secondary)
            }

            if !model.banner.isEmpty {
                Text(model.banner)
                    .font(.system(size: 11))
                    .foregroundStyle(model.bannerKind == "error" ? .red : .orange)
                    .lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private var statusColor: Color {
        switch model.status {
        case "synthesizing": return .yellow
        case "playing": return .green
        default: return .secondary
        }
    }
}
