import SwiftUI

/// The compact Liquid Glass bar. Authentic glass per the swiftui-expert skill:
/// one `GlassEffectContainer` so the glass surfaces sample consistently (glass
/// cannot sample other glass), `.glassEffect` applied after layout, a single
/// `.glassProminent` action (send), and `.glass` menus. Thin glue over
/// `EngineClient`.
struct BarView: View {
    @Bindable var model: EngineModel
    let client: EngineClient
    @State private var text = ""

    var body: some View {
        GlassEffectContainer(spacing: 8) {
            VStack(alignment: .leading, spacing: 8) {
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

                    Menu(model.language.uppercased()) {
                        ForEach(model.languages) { lang in
                            Button(lang.name) { client.setLanguage(lang.code) }
                        }
                    }
                    .menuStyle(.button)
                    .buttonStyle(.glass)
                    .fixedSize()
                }

                HStack(spacing: 8) {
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
                    .frame(maxWidth: .infinity)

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
                    .frame(maxWidth: .infinity)
                }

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
            .padding(14)
            .frame(width: 460)
            .glassEffect(.regular, in: .rect(cornerRadius: 24))
        }
        // A small margin only so the glass's soft edge/shadow isn't clipped by
        // the window bounds — not enough to show a second window outline.
        .padding(6)
    }

    private var statusColor: Color {
        switch model.status {
        case "synthesizing": return .yellow
        case "playing": return .green
        default: return .secondary
        }
    }

    private func speak() {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        client.speak(trimmed)
        text = ""
    }

    private func isSelected(_ device: String) -> Bool {
        let d = device.lowercased()
        return model.selectedDevices.contains { sel in
            let s = sel.lowercased()
            return d.contains(s) || s.contains(d)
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

#Preview {
    let client = EngineClient()
    client.model.engine = "piper"
    client.model.languages = [
        Language(code: "en", name: "English"),
        Language(code: "cs", name: "Czech"),
    ]
    client.model.devices = ["BlackHole 2ch", "MacBook Air Speakers", "AirPods Pro"]
    client.model.selectedDevices = ["BlackHole"]
    client.model.recent = ["Hello, can you hear me?", "Dobrý den"]
    return BarView(model: client.model, client: client)
        .frame(width: 520, height: 220)
}
