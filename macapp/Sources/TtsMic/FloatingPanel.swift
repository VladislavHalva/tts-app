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
            styleMask: [.nonactivatingPanel, .borderless, .fullSizeContentView],
            backing: .buffered,
            defer: false
        )
        isFloatingPanel = true
        level = .floating
        becomesKeyOnlyIfNeeded = true
        isMovableByWindowBackground = true
        isOpaque = false
        backgroundColor = .clear
        hasShadow = true
        hidesOnDeactivate = false
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        // Dark glass so SwiftUI primary text renders light on the vibrancy.
        appearance = NSAppearance(named: .darkAqua)

        let hosting = NSHostingView(rootView: content())
        let size = hosting.fittingSize

        // Behind-window vibrancy with state .active refracts the desktop and
        // stays glassy even when the bar isn't the focused window — the
        // persistent fix for SwiftUI .glassEffect going flat when unfocused.
        let glass = NSVisualEffectView(frame: NSRect(origin: .zero, size: size))
        glass.material = .hudWindow
        glass.blendingMode = .behindWindow
        glass.state = .active
        glass.wantsLayer = true
        glass.layer?.cornerRadius = 26
        glass.layer?.masksToBounds = true

        hosting.frame = glass.bounds
        hosting.autoresizingMask = [.width, .height]
        glass.addSubview(hosting)

        contentView = glass
        setContentSize(size)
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
