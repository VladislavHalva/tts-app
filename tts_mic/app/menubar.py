"""Menu-bar shell: a rumps status item that owns the run loop and the window.

rumps owns the single Cocoa main run loop (see the plan's KTD); the floating
window is a native NSPanel created alongside it. This is thin glue — verified by
launching the app.
"""

from __future__ import annotations

import rumps

from tts_mic.app.controller import TtsController
from tts_mic.app.window import SpeakWindow


class TtsMicApp(rumps.App):
    def __init__(self):
        super().__init__("🎙️", quit_button=None)
        self.controller = TtsController()
        self.window = SpeakWindow.alloc().initWithController_(self.controller)
        self.menu = ["Show window", "Hide window", None, "Quit"]
        self.window.show()

    @rumps.clicked("Show window")
    def show_window(self, _sender):
        self.window.show()

    @rumps.clicked("Hide window")
    def hide_window(self, _sender):
        self.window.hide()

    @rumps.clicked("Quit")
    def quit_app(self, _sender):
        self.controller.shutdown()
        rumps.quit_application()


def main():
    TtsMicApp().run()


if __name__ == "__main__":
    main()
