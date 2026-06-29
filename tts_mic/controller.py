"""TtsController: GUI-agnostic engine orchestration and session state.

The controller owns everything the UI renders — active engine, language,
selected devices, recent history, status — and runs synthesis + playback off a
worker thread so the UI never blocks. Views inject callbacks (status, error,
history) and a `dispatch` that marshals them onto the UI thread; by default
callbacks fire inline, which keeps the controller fully unit-testable.
"""

from __future__ import annotations

import queue
import threading

from tts_mic import audio
from tts_mic import config as cfg
from tts_mic import doctor

STATUS_IDLE = "idle"
STATUS_SYNTHESIZING = "synthesizing"
STATUS_PLAYING = "playing"

_SHUTDOWN = object()


class TtsController:
    def __init__(
        self,
        *,
        config=None,
        engine=None,
        play=audio.play,
        save=cfg.save,
        config_path=None,
        history_limit: int = 20,
        on_status=None,
        on_error=None,
        on_history=None,
        dispatch=None,
    ):
        self.config = config or cfg.load()
        self.engine = engine or doctor.select_engine(self.config)
        self._play = play
        self._save = save
        self._config_path = config_path
        self._history_limit = history_limit
        self._on_status = on_status or (lambda _s: None)
        self._on_error = on_error or (lambda _m: None)
        self._on_history = on_history or (lambda _h: None)
        # Marshals callbacks onto the UI thread; identity (inline) by default.
        self._dispatch = dispatch or (lambda fn: fn())

        self.language = self.config.language
        self.devices = list(self.config.output_devices)
        self.status = STATUS_IDLE
        self.history: list[str] = []

        self._queue: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None

    # ----- public API -----

    def speak_async(self, text: str) -> None:
        """Queue an utterance; returns immediately (never blocks the UI)."""
        text = text.strip()
        if not text:
            return
        self._ensure_worker()
        self._queue.put(text)

    def speak_now(self, text: str) -> None:
        """Synthesize and play synchronously (used by the worker and tests)."""
        text = text.strip()
        if text:
            self._do_speak(text)

    def set_language(self, code: str) -> None:
        self.language = code
        self._persist()

    def set_devices(self, names) -> None:
        self.devices = list(dict.fromkeys(names))  # de-dupe, preserve order
        self._persist()

    def set_callbacks(self, *, on_status=None, on_error=None, on_history=None, dispatch=None):
        """Wire UI callbacks after construction (views are built post-controller)."""
        if on_status is not None:
            self._on_status = on_status
        if on_error is not None:
            self._on_error = on_error
        if on_history is not None:
            self._on_history = on_history
        if dispatch is not None:
            self._dispatch = dispatch

    def check(self, devices=None):
        """Run the prerequisite check (BlackHole + voices)."""
        return doctor.check(self.config, devices)

    def shutdown(self) -> None:
        if self._worker is not None:
            self._queue.put(_SHUTDOWN)

    # ----- internals -----

    def _ensure_worker(self) -> None:
        if self._worker is None:
            self._worker = threading.Thread(target=self._loop, daemon=True)
            self._worker.start()

    def _loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is _SHUTDOWN:
                break
            self._do_speak(item)

    def _do_speak(self, text: str) -> None:
        try:
            self._set_status(STATUS_SYNTHESIZING)
            clip = self.engine.synthesize(text, self.language)
            self._set_status(STATUS_PLAYING)
            self._play(clip, self.devices)
            self._add_history(text)
        except Exception as exc:  # noqa: BLE001 - surface, never crash the UI
            self._emit_error(str(exc))
        finally:
            self._set_status(STATUS_IDLE)

    def _set_status(self, status: str) -> None:
        self.status = status
        self._dispatch(lambda: self._on_status(status))

    def _emit_error(self, message: str) -> None:
        self._dispatch(lambda: self._on_error(message))

    def _add_history(self, text: str) -> None:
        if text in self.history:
            self.history.remove(text)
        self.history.insert(0, text)
        del self.history[self._history_limit:]
        snapshot = list(self.history)
        self._dispatch(lambda: self._on_history(snapshot))

    def _persist(self) -> None:
        self.config.language = self.language
        self.config.output_devices = list(self.devices)
        try:
            self._save(self.config, self._config_path)
        except OSError as exc:
            self._emit_error(f"could not save settings: {exc}")
