import SwiftUI

/// The compact Liquid Glass bar. Authentic glass per the swiftui-expert skill:
/// one `GlassEffectContainer` so the glass surfaces sample consistently (glass
/// cannot sample other glass), `.glassEffect` after layout, a single
/// `.glassProminent` action and `.glass` menus. Composed from row subviews
/// (see BarRows.swift); thin glue over `EngineClient`.
struct BarView: View {
    let model: EngineModel
    let client: EngineClient
    @State private var text = ""

    var body: some View {
        GlassEffectContainer(spacing: 8) {
            VStack(alignment: .leading, spacing: 8) {
                InputRow(model: model, client: client, text: $text)
                ControlsRow(model: model, client: client)
                StatusRow(model: model)
            }
            .padding(14)
            .frame(width: 460)
            .glassEffect(.regular, in: .rect(cornerRadius: 24))
        }
        // Generous transparent margin so the glass's soft shadow fades out fully
        // inside the (invisible) window instead of being clipped at its
        // rectangular edge.
        .padding(28)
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
