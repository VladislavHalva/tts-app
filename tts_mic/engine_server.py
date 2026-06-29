"""Headless stdio engine server: the native app's backend.

Wraps :class:`TtsController` in a newline-delimited JSON loop over stdin/stdout,
reusing the bridge vocabulary the GUI already speaks:

- **in** (stdin): ``{"action": "speak"|"replay"|"setLanguage"|"setDevices"|"ready", ...}``
- **out** (stdout): ``{"action": "setStatus"|"setEngine"|"setLanguages"|"setDevices"|"setRecent"|"setBanner", ...}``

The controller's worker thread emits status/error/history events, so stdout
writes are serialized under a lock. Engine behavior (Piper/`say`, routing,
prerequisite checks, config) is reused unchanged.
"""

from __future__ import annotations

import json
import sys
import threading

from tts_mic import audio
from tts_mic.controller import TtsController

# Display names for language codes the picker shows.
LANGUAGE_NAMES = {
    "en": "English", "cs": "Czech", "de": "German",
    "es": "Spanish", "fr": "French", "pl": "Polish",
}


class EngineServer:
    def __init__(self, controller: TtsController | None = None, out=None):
        self._out = out if out is not None else sys.stdout
        self._lock = threading.Lock()
        self.controller = controller or TtsController()
        self.controller.set_callbacks(
            on_status=lambda s: self._emit("setStatus", status=s),
            on_error=lambda m: self._emit("setBanner", text=m, kind="error"),
            on_history=lambda h: self._emit("setRecent", list=list(h)),
        )

    # ----- outbound -----

    def _emit(self, action: str, **fields) -> None:
        line = json.dumps({"action": action, **fields})
        with self._lock:
            self._out.write(line + "\n")
            self._out.flush()

    def _push_initial(self) -> None:
        c = self.controller
        self._emit("setEngine", name=c.engine.name)
        langs = [
            {"code": code, "name": LANGUAGE_NAMES.get(code, code.upper())}
            for code in c.config.piper_voices.keys()
        ]
        self._emit("setLanguages", list=langs, current=c.language)
        self._push_devices()
        self._emit("setRecent", list=list(c.history))
        self._push_prereqs()

    def _push_devices(self) -> None:
        """Echo the available devices + current selection so the UI re-syncs
        after a change or restart (not just on the initial ready handshake)."""
        names = [info["name"] for _index, info in audio.list_output_devices()]
        self._emit("setDevices", list=names, selected=list(self.controller.devices))

    def _push_prereqs(self) -> None:
        result = self.controller.check()
        if result.ok:
            self._emit("setBanner", text="", kind="ok")
        else:
            self._emit("setBanner", text="\n".join(result.messages), kind="warn")

    # ----- inbound -----

    def handle(self, msg: dict) -> None:
        action = msg.get("action")
        if action == "ready":
            self._push_initial()
        elif action in ("speak", "replay"):
            self.controller.speak_async(msg.get("text", ""))
        elif action == "setLanguage":
            self.controller.set_language(msg.get("code", "en"))
        elif action == "setDevices":
            self.controller.set_devices(list(msg.get("names") or []))
            self._push_devices()   # echo the selection so the UI reflects it
            self._push_prereqs()   # re-check: a newly-selected device may be gone

    def run(self, stream=None) -> None:
        stream = stream if stream is not None else sys.stdin
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue  # ignore malformed lines, keep the loop alive
            if isinstance(msg, dict):
                self.handle(msg)


def main() -> None:
    EngineServer().run()


if __name__ == "__main__":
    main()
