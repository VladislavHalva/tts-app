"""U7 tests: REPL session command handling and error resilience."""

import numpy as np
import pytest

from tts_mic import audio
from tts_mic import config as cfg
from tts_mic.audio import AudioClip
from tts_mic.cli import Session, main

# Fake output-device registry used by the :device / :devices tests.
DEVREG = [(0, {"name": "BlackHole 2ch"}), (3, {"name": "MacBook Air Speakers"})]


def _patch_devices(monkeypatch):
    monkeypatch.setattr(audio, "list_output_devices", lambda: DEVREG)

    def resolve(name):
        for index, info in DEVREG:
            if name.lower() in info["name"].lower():
                return index
        raise audio.DeviceNotFoundError(name)

    monkeypatch.setattr(audio, "resolve_device", resolve)
    monkeypatch.setattr(
        audio, "device_name", lambda idx: dict((i, j["name"]) for i, j in DEVREG)[idx]
    )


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


def _session(tmp_path):
    config = cfg.load(tmp_path / "missing.json")
    engine = FakeEngine()
    plays = []
    out = []
    session = Session(config, engine, play=lambda clip, dev: plays.append(dev), out=out.append)
    return session, engine, plays, out


def test_plain_line_synthesizes_and_plays(tmp_path):
    session, engine, plays, _ = _session(tmp_path)
    assert session.handle("hello world") is True
    assert engine.calls == [("hello world", "en")]
    assert plays == [["BlackHole"]]  # plays to the selected device list


def test_synthesis_error_is_caught_and_loop_survives(tmp_path):
    # AE4: a failing utterance prints an error; the next one still works.
    session, engine, plays, out = _session(tmp_path)
    engine.fail_next = True

    assert session.handle("will fail") is True
    assert any("error" in m for m in out)
    assert plays == []  # nothing played on failure

    assert session.handle("now works") is True
    assert engine.calls[-1] == ("now works", "en")
    assert plays == [["BlackHole"]]  # recovered


def test_lang_command_switches_active_language(tmp_path):
    session, engine, _, _ = _session(tmp_path)
    session.handle(":lang cs")
    session.handle("ahoj")
    assert engine.calls[-1] == ("ahoj", "cs")


def test_quit_returns_false_help_returns_true(tmp_path):
    session, _, _, out = _session(tmp_path)
    assert session.handle(":quit") is False
    assert session.handle(":help") is True
    assert any(":lang" in m for m in out)


def test_unknown_command_errors_and_continues(tmp_path):
    session, _, _, out = _session(tmp_path)
    assert session.handle(":bogus") is True
    assert any("unknown command" in m for m in out)


def test_blank_line_is_noop(tmp_path):
    session, engine, plays, _ = _session(tmp_path)
    assert session.handle("   ") is True
    assert engine.calls == []
    assert plays == []


def test_devices_command_lists_outputs(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    session, _, _, out = _session(tmp_path)
    session.handle(":devices")
    listing = "\n".join(out)
    assert "BlackHole 2ch" in listing
    assert "MacBook Air Speakers" in listing


def test_device_command_selects_multiple_by_name(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    session, engine, plays, _ = _session(tmp_path)

    session.handle(":device BlackHole, MacBook Air Speakers")
    assert session.devices == ["BlackHole 2ch", "MacBook Air Speakers"]
    assert session.config.output_devices == ["BlackHole 2ch", "MacBook Air Speakers"]

    session.handle("hello")
    assert plays[-1] == ["BlackHole 2ch", "MacBook Air Speakers"]  # plays to both


def test_device_command_dedupes_repeated_selection(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    session, _, _, _ = _session(tmp_path)
    session.handle(":device BlackHole, blackhole")
    assert session.devices == ["BlackHole 2ch"]  # one entry, not two


def test_device_command_accepts_indices(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    session, _, _, _ = _session(tmp_path)
    session.handle(":device 0, 3")
    assert session.devices == ["BlackHole 2ch", "MacBook Air Speakers"]


def test_device_command_invalid_keeps_selection(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    session, _, _, out = _session(tmp_path)
    session.handle(":device Nonexistent Device")
    assert session.devices == ["BlackHole"]  # unchanged
    assert any("error" in m for m in out)


def test_save_command_persists_session_settings(tmp_path, monkeypatch):
    _patch_devices(monkeypatch)
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    config_path = tmp_path / "config.json"
    out = []
    session = Session(
        config, FakeEngine(),
        play=lambda clip, dev: None, out=out.append, config_path=config_path,
    )

    session.handle(":lang cs")
    session.handle(":device BlackHole")
    session.handle(":save")

    assert any("saved settings" in m for m in out)
    loaded = cfg.load(config_path)
    assert loaded.language == "cs"
    assert loaded.output_devices == ["BlackHole 2ch"]


def test_main_version_exits_zero():
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
