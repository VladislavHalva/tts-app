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
        let hosting = NSHostingView(rootView: content())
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
