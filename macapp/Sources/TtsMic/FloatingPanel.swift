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
            styleMask: [.nonactivatingPanel, .borderless],
            backing: .buffered,
            defer: false
        )
        isFloatingPanel = true
        level = .floating
        becomesKeyOnlyIfNeeded = true
        isMovableByWindowBackground = true
        isOpaque = false
        backgroundColor = .clear
        // No window shadow — it intensifies when the panel is key and reads as a
        // hard outline. The glass provides its own depth.
        hasShadow = false
        hidesOnDeactivate = false
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        // Transparent host: SwiftUI's .glassEffect owns the look and refracts
        // the desktop (authentic Liquid Glass; flattens when unfocused — an
        // accepted trade-off).
        let hosting = NSHostingView(rootView: content())
        hosting.layer?.backgroundColor = .clear
        contentView = hosting
        setContentSize(hosting.fittingSize)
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
            panel = FloatingPanel {
                BarView(model: EngineClient.shared.model, client: EngineClient.shared)
            }
        }
        panel?.makeKeyAndOrderFront(nil)
    }

    func hide() {
        panel?.orderOut(nil)
    }
}
