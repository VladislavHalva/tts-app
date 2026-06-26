import AppKit
import SwiftUI

@main
struct TtsMicApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate

    var body: some Scene {
        MenuBarExtra("tts·mic", systemImage: "waveform") {
            Button("Show window") { PanelController.shared.show() }
            Button("Hide window") { PanelController.shared.hide() }
            Divider()
            Button("Quit") { NSApplication.shared.terminate(nil) }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        // Menu-bar app: no Dock icon, never the active/main app.
        NSApp.setActivationPolicy(.accessory)
        PanelController.shared.show()
    }
}
