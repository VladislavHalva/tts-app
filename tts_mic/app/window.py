"""Always-on-top window hosting the Liquid Glass UI in a WKWebView.

The window is a floating NSPanel whose content is a WKWebView rendering
`ui/index.html`. JS and Python talk over a bridge:

- JS -> Python: the page posts ``{action, ...}`` messages to a WKScriptMessage
  handler, which drives the controller (speak, language, devices, replay).
- Python -> JS: controller callbacks call ``window.ttsmic.*`` via
  ``evaluateJavaScript`` on the main thread.

This is thin glue over :class:`TtsController`; the testable logic lives there.
"""

from __future__ import annotations

import json
from pathlib import Path

import AppKit
import WebKit
import objc
from Foundation import NSMakeRect, NSObject, NSURL

from tts_mic import audio

UI_DIR = Path(__file__).resolve().parent / "ui"
INDEX_HTML = UI_DIR / "index.html"

# Display names for language codes shown in the picker.
LANGUAGE_NAMES = {
    "en": "English", "cs": "Czech", "de": "German",
    "es": "Spanish", "fr": "French", "pl": "Polish",
}

_STYLE = (
    AppKit.NSWindowStyleMaskTitled
    | AppKit.NSWindowStyleMaskClosable
    | AppKit.NSWindowStyleMaskFullSizeContentView
    | AppKit.NSWindowStyleMaskUtilityWindow
)


def main_thread_dispatch(fn):
    """Run `fn` on the main thread (AppKit/WebKit calls must be on main)."""
    AppKit.NSOperationQueue.mainQueue().addOperationWithBlock_(fn)


class SpeakWindow(NSObject):
    """Floating panel + WKWebView, bridged to the controller."""

    def initWithController_(self, controller):
        self = objc.super(SpeakWindow, self).init()
        if self is None:
            return None
        self.controller = controller
        self.webview = None
        controller.set_callbacks(
            on_status=self._on_status,
            on_error=self._on_error,
            on_history=self._on_history,
            dispatch=main_thread_dispatch,
        )
        self._build()
        return self

    # ----- construction -----

    @objc.python_method
    def _build(self):
        panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 380, 462), _STYLE, AppKit.NSBackingStoreBuffered, False
        )
        panel.setTitle_("tts·mic")
        panel.setTitlebarAppearsTransparent_(True)
        panel.setTitleVisibility_(AppKit.NSWindowTitleHidden)
        panel.setMovableByWindowBackground_(True)
        panel.setLevel_(AppKit.NSFloatingWindowLevel)
        panel.setHidesOnDeactivate_(False)
        panel.setBackgroundColor_(
            AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.027, 0.039, 0.063, 1.0)
        )
        panel.center()
        self.panel = panel

        config = WebKit.WKWebViewConfiguration.alloc().init()
        config.userContentController().addScriptMessageHandler_name_(self, "bridge")
        webview = WebKit.WKWebView.alloc().initWithFrame_configuration_(
            panel.contentView().bounds(), config
        )
        webview.setAutoresizingMask_(
            AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable
        )
        try:  # let the page's own dark backdrop show instead of a white flash
            webview.setValue_forKey_(False, "drawsBackground")
        except Exception:  # noqa: BLE001 - cosmetic only
            pass
        self.webview = webview
        panel.contentView().addSubview_(webview)

        webview.loadFileURL_allowingReadAccessToURL_(
            NSURL.fileURLWithPath_(str(INDEX_HTML)),
            NSURL.fileURLWithPath_(str(UI_DIR)),
        )

    # ----- visibility -----

    @objc.python_method
    def show(self):
        self.panel.setLevel_(AppKit.NSFloatingWindowLevel)
        self.panel.makeKeyAndOrderFront_(None)

    @objc.python_method
    def hide(self):
        self.panel.orderOut_(None)

    # ----- JS -> Python (WKScriptMessageHandler) -----

    def userContentController_didReceiveScriptMessage_(self, controller, message):
        body = message.body()
        action = body.get("action") if hasattr(body, "get") else None
        if action == "ready":
            self._push_initial()
        elif action in ("speak", "replay"):
            self.controller.speak_async(body.get("text", ""))
        elif action == "setLanguage":
            self.controller.set_language(body.get("code", "en"))
        elif action == "setDevices":
            self.controller.set_devices(list(body.get("names") or []))

    # ----- Python -> JS -----

    @objc.python_method
    def _call_js(self, fn, *args):
        if self.webview is None:
            return
        payload = ", ".join(json.dumps(a) for a in args)
        self.webview.evaluateJavaScript_completionHandler_(
            f"window.ttsmic && window.ttsmic.{fn}({payload});", None
        )

    @objc.python_method
    def _push_initial(self):
        c = self.controller
        self._call_js("setEngine", c.engine.name)
        langs = [
            {"code": code, "name": LANGUAGE_NAMES.get(code, code.upper())}
            for code in c.config.piper_voices.keys()
        ]
        self._call_js("setLanguages", langs, c.language)
        names = [info["name"] for _index, info in audio.list_output_devices()]
        self._call_js("setDevices", names, list(c.devices))
        self._call_js("setRecent", list(c.history))
        self._push_prereqs()

    @objc.python_method
    def _push_prereqs(self):
        result = self.controller.check()
        if result.ok:
            self._call_js("setBanner", "")
        else:
            self._call_js("setBanner", "\n".join(result.messages), "warn")

    # ----- controller callbacks (marshaled to main thread via dispatch) -----

    @objc.python_method
    def _on_status(self, status):
        self._call_js("setStatus", status)

    @objc.python_method
    def _on_error(self, message):
        self._call_js("setBanner", message, "error")

    @objc.python_method
    def _on_history(self, history):
        self._call_js("setRecent", list(history))
