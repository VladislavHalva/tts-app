import AppKit
import SwiftUI

/// A non-activating, always-on-top panel that hosts a SwiftUI view.
/// `.nonactivatingPanel` + `becomesKeyOnlyIfNeeded` + `.floating` is the
/// established recipe for a bar that stays above other windows without
/// stealing focus from whatever app the user is in.
final class FloatingPanel<Content: View>: NSPanel {
    init(@ViewBuilder content: () -> Content) {
        super.init(
            contentRect: NSRect(x: 0, y: 0, width: 460, height: 120),
            styleMask: [.nonactivatingPanel, .titled, .closable, .fullSizeContentView],
            backing: .buffered,
            defer: false
        )
        isFloatingPanel = true
        level = .floating
        becomesKeyOnlyIfNeeded = true
        titleVisibility = .hidden
        titlebarAppearsTransparent = true
        isMovableByWindowBackground = true
        isOpaque = false
        backgroundColor = .clear
        hidesOnDeactivate = false
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        contentView = NSHostingView(rootView: content())
        center()
    }

    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { false }
}

@MainActor
final class PanelController {
    static let shared = PanelController()
    private var panel: NSPanel?

    func show() {
        if panel == nil {
            panel = FloatingPanel { SpikeView() }
        }
        panel?.makeKeyAndOrderFront(nil)
    }

    func hide() {
        panel?.orderOut(nil)
    }
}

/// Minimal Liquid Glass content for the spike — proves `.glassEffect` renders
/// in the floating panel and lets us observe focused-vs-unfocused behavior.
struct SpikeView: View {
    var body: some View {
        Text("tts·mic — glass spike")
            .font(.system(size: 18, weight: .semibold))
            .foregroundStyle(.white)
            .padding(.horizontal, 28)
            .padding(.vertical, 22)
            .glassEffect(.regular, in: .rect(cornerRadius: 24))
            .padding(16)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
