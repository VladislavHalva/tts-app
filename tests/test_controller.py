"""U1/U4/U5/U7 tests: the GUI-agnostic TtsController."""

import threading

import numpy as np
import pytest

from tts_mic import config as cfg
from tts_mic.app.controller import (
    STATUS_IDLE,
    STATUS_PLAYING,
    STATUS_SYNTHESIZING,
    TtsController,
)
from tts_mic.audio import AudioClip


class FakeEngine:
    name = "piper"

    def __init__(self):
        self.calls = []
        self.fail_next = False

    def synthesize(self, text, language):
        self.calls.append((text, language))
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("boom")
        return AudioClip(np.zeros(2, dtype=np.int16), 22050)


def _controller(tmp_path, **kw):
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    engine = kw.pop("engine", None) or FakeEngine()
    plays = []
    statuses = []
    errors = []
    controller = TtsController(
        config=config,
        engine=engine,
        play=lambda clip, devices: plays.append(list(devices)),
        save=lambda c, p=None: None,
        config_path=tmp_path / "config.json",
        on_status=statuses.append,
        on_error=errors.append,
        **kw,
    )
    return controller, engine, plays, statuses, errors


# --- U1: synchronous speak path (deterministic) ---

def test_speak_now_synthesizes_plays_and_cycles_status(tmp_path):
    c, engine, plays, statuses, _ = _controller(tmp_path)
    c.speak_now("hello")

    assert engine.calls == [("hello", "en")]
    assert plays == [["BlackHole"]]
    assert statuses == [STATUS_SYNTHESIZING, STATUS_PLAYING, STATUS_IDLE]
    assert c.status == STATUS_IDLE


def test_speak_error_emits_and_recovers(tmp_path):
    c, engine, plays, statuses, errors = _controller(tmp_path)
    engine.fail_next = True

    c.speak_now("will fail")
    assert errors and "boom" in errors[0]
    assert plays == []
    assert c.status == STATUS_IDLE  # returned to idle despite failure

    c.speak_now("works now")
    assert plays == [["BlackHole"]]  # controller still usable


# --- U1: async / non-blocking ---

def test_speak_async_is_non_blocking_and_serializes(tmp_path):
    release = threading.Event()
    order = []

    config = cfg.load(tmp_path / "missing.json")
    done = threading.Event()
    count = {"n": 0}

    def blocking_play(clip, devices):
        release.wait(timeout=2)
        order.append("played")

    def on_status(s):
        if s == STATUS_IDLE:
            count["n"] += 1
            if count["n"] == 2:
                done.set()

    c = TtsController(
        config=config, engine=FakeEngine(),
        play=blocking_play, save=lambda *a, **k: None,
        on_status=on_status,
    )

    c.speak_async("one")
    c.speak_async("two")
    # Returned immediately — play is still blocked.
    assert order == []

    release.set()
    assert done.wait(timeout=3), "both utterances should finish"
    assert order == ["played", "played"]
    c.shutdown()


# --- U4: device selection ---

def test_set_devices_routes_and_dedupes(tmp_path):
    c, _, plays, _, _ = _controller(tmp_path)
    c.set_devices(["BlackHole", "BlackHole", "Speakers"])
    assert c.devices == ["BlackHole", "Speakers"]  # de-duped, order kept

    c.speak_now("hi")
    assert plays == [["BlackHole", "Speakers"]]


# --- U5: history ---

def test_history_most_recent_first_capped_and_deduped(tmp_path):
    c, _, _, _, _ = _controller(tmp_path, history_limit=3)
    for line in ["a", "b", "c", "d"]:
        c.speak_now(line)
    assert c.history == ["d", "c", "b"]  # capped at 3, most recent first

    c.speak_now("c")  # repeat moves to top, no duplicate
    assert c.history == ["c", "d", "b"]


# --- U6: prerequisites ---

def test_check_surfaces_doctor_messages(tmp_path):
    c, _, _, _, _ = _controller(tmp_path)
    result = c.check(devices=[{"name": "Speakers", "max_output_channels": 2}])
    # No BlackHole among devices and no voices installed -> messages present.
    assert any("BlackHole" in m for m in result.messages)


# --- U7: persistence ---

def test_set_language_and_devices_persist(tmp_path):
    saved = {}
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    c = TtsController(
        config=config, engine=FakeEngine(),
        play=lambda *a, **k: None,
        save=lambda conf, path=None: saved.update(
            lang=conf.language, devices=list(conf.output_devices)
        ),
        config_path=tmp_path / "config.json",
    )
    c.set_language("cs")
    c.set_devices(["BlackHole", "Speakers"])
    assert saved["lang"] == "cs"
    assert saved["devices"] == ["BlackHole", "Speakers"]


def test_set_callbacks_rewires_handlers(tmp_path):
    c, _, _, _, _ = _controller(tmp_path)
    seen = []
    c.set_callbacks(on_status=seen.append)
    c.speak_now("hi")
    assert STATUS_IDLE in seen  # new handler received status events


def test_persist_failure_is_surfaced_not_raised(tmp_path):
    errors = []
    config = cfg.load(tmp_path / "missing.json")

    def boom_save(conf, path=None):
        raise OSError("disk full")

    c = TtsController(
        config=config, engine=FakeEngine(),
        play=lambda *a, **k: None, save=boom_save,
        on_error=errors.append,
    )
    c.set_language("cs")  # should not raise
    assert any("save" in e for e in errors)
