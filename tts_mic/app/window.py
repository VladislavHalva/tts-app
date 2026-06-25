"""Always-on-top floating window (NSPanel) with native AppKit controls.

This is thin glue over :class:`TtsController`: every action calls the controller
and every controller callback (marshaled onto the main thread) updates a label
or list. The testable logic lives in the controller; this file is verified by
launching the app.

Covers U3 (input + language + status), U4 (device picker), U5 (recent list),
U6 (prerequisite + error banner).
"""

from __future__ import annotations

import AppKit
import objc
from Foundation import NSMakeRect, NSObject

from tts_mic import audio

LANGUAGES = [("EN", "en"), ("CS", "cs")]

# NSWindowStyleMask bits for a titled, closable, utility panel.
_STYLE = (
    AppKit.NSWindowStyleMaskTitled
    | AppKit.NSWindowStyleMaskClosable
    | AppKit.NSWindowStyleMaskUtilityWindow
)


def main_thread_dispatch(fn):
    """Run `fn` on the main thread (AppKit UI mutations must be on main)."""
    AppKit.NSOperationQueue.mainQueue().addOperationWithBlock_(fn)


class SpeakWindow(NSObject):
    """Owns the floating panel and bridges it to the controller."""

    def initWithController_(self, controller):
        self = objc.super(SpeakWindow, self).init()
        if self is None:
            return None
        self.controller = controller
        controller.set_callbacks(
            on_status=self.onStatus_,
            on_error=self.onError_,
            on_history=self.onHistory_,
            dispatch=main_thread_dispatch,
        )
        self._build()
        self._refresh_devices()
        self._refresh_recent()
        self._refresh_prereqs()
        return self

    # ----- construction -----

    @objc.python_method
    def _build(self):
        panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 340, 240),
            _STYLE,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        panel.setTitle_("tts-mic")
        panel.setLevel_(AppKit.NSFloatingWindowLevel)  # always on top
        panel.setHidesOnDeactivate_(False)
        panel.setBecomesKeyOnlyIfNeeded_(True)
        panel.center()
        self.panel = panel
        content = panel.contentView()

        # Text input (Enter triggers speak).
        self.input = AppKit.NSTextField.alloc().initWithFrame_(
            NSMakeRect(16, 196, 308, 24)
        )
        self.input.setPlaceholderString_("Type a line, press Enter to speak")
        self.input.setTarget_(self)
        self.input.setAction_("speak:")
        content.addSubview_(self.input)

        # Speak button.
        speak = AppKit.NSButton.alloc().initWithFrame_(NSMakeRect(232, 160, 92, 28))
        speak.setTitle_("Speak")
        speak.setBezelStyle_(AppKit.NSBezelStyleRounded)
        speak.setTarget_(self)
        speak.setAction_("speak:")
        content.addSubview_(speak)

        # Language toggle.
        self.lang = AppKit.NSSegmentedControl.alloc().initWithFrame_(
            NSMakeRect(16, 160, 120, 28)
        )
        self.lang.setSegmentCount_(len(LANGUAGES))
        for i, (label, code) in enumerate(LANGUAGES):
            self.lang.setLabel_forSegment_(label, i)
            if code == self.controller.language:
                self.lang.setSelectedSegment_(i)
        self.lang.setTarget_(self)
        self.lang.setAction_("changeLang:")
        content.addSubview_(self.lang)

        # Devices pull-down (checkable, multi-select).
        self.devices = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(
            NSMakeRect(16, 120, 150, 26), True
        )
        content.addSubview_(self.devices)

        # Recent pull-down (click an item to re-speak).
        self.recent = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(
            NSMakeRect(174, 120, 150, 26), True
        )
        content.addSubview_(self.recent)

        # Status label.
        self.status = self._label(NSMakeRect(16, 88, 308, 20), "idle")
        content.addSubview_(self.status)

        # Prerequisite / error banner (multi-line).
        self.banner = self._label(NSMakeRect(16, 12, 308, 68), "")
        self.banner.setTextColor_(AppKit.NSColor.systemRedColor())
        cell = self.banner.cell()
        cell.setWraps_(True)
        content.addSubview_(self.banner)

    @objc.python_method
    def _label(self, frame, text):
        label = AppKit.NSTextField.alloc().initWithFrame_(frame)
        label.setStringValue_(text)
        label.setBezeled_(False)
        label.setDrawsBackground_(False)
        label.setEditable_(False)
        label.setSelectable_(False)
        return label

    # ----- visibility -----

    def show(self):
        self.panel.setLevel_(AppKit.NSFloatingWindowLevel)  # re-assert on show
        self.panel.makeKeyAndOrderFront_(None)

    def hide(self):
        self.panel.orderOut_(None)

    # ----- actions (AppKit selectors) -----

    @objc.python_method
    def _speak_text(self, text):
        if text.strip():
            self.controller.speak_async(text)

    def speak_(self, sender):
        self._speak_text(self.input.stringValue())
        self.input.setStringValue_("")

    def changeLang_(self, sender):
        code = LANGUAGES[sender.selectedSegment()][1]
        self.controller.set_language(code)

    def toggleDevice_(self, sender):
        sender.setState_(
            AppKit.NSControlStateValueOff
            if sender.state() == AppKit.NSControlStateValueOn
            else AppKit.NSControlStateValueOn
        )
        selected = [
            item.title()
            for item in self.devices.itemArray()
            if item.state() == AppKit.NSControlStateValueOn
        ]
        if selected:
            self.controller.set_devices(selected)
        self._refresh_devices_title()

    def replay_(self, sender):
        item = self.recent.selectedItem()
        if item is not None and item.title():
            self.controller.speak_async(item.title())

    # ----- controller callbacks (already on main thread via dispatch) -----

    def onStatus_(self, status):
        self.status.setStringValue_(status)

    def onError_(self, message):
        self.banner.setTextColor_(AppKit.NSColor.systemRedColor())
        self.banner.setStringValue_(f"⚠️ {message}")

    def onHistory_(self, history):
        self._set_recent(list(history))

    # ----- refresh helpers -----

    @objc.python_method
    def _refresh_devices(self):
        self.devices.removeAllItems()
        self.devices.addItemWithTitle_("Devices")  # pulldown title row
        selected = {d.lower() for d in self.controller.devices}
        for _index, info in audio.list_output_devices():
            name = info["name"]
            self.devices.addItemWithTitle_(name)
            item = self.devices.lastItem()
            item.setTarget_(self)
            item.setAction_("toggleDevice:")
            on = any(s in name.lower() or name.lower() in s for s in selected)
            item.setState_(
                AppKit.NSControlStateValueOn if on else AppKit.NSControlStateValueOff
            )
        self._refresh_devices_title()

    @objc.python_method
    def _refresh_devices_title(self):
        chosen = ", ".join(self.controller.devices) or "none"
        self.devices.itemAtIndex_(0).setTitle_(f"Devices: {chosen}")

    @objc.python_method
    def _set_recent(self, history):
        self.recent.removeAllItems()
        self.recent.addItemWithTitle_("Recent")
        for line in history:
            self.recent.addItemWithTitle_(line)
            item = self.recent.lastItem()
            item.setTarget_(self)
            item.setAction_("replay:")

    @objc.python_method
    def _refresh_recent(self):
        self._set_recent(self.controller.history)

    @objc.python_method
    def _refresh_prereqs(self):
        result = self.controller.check()
        if result.ok:
            self.banner.setStringValue_("")
            return
        self.banner.setTextColor_(AppKit.NSColor.systemOrangeColor())
        self.banner.setStringValue_("\n".join(result.messages))
