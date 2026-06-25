"""U5 tests: macOS `say` fallback backend (subprocess stubbed)."""

import os

import numpy as np
import pytest
import soundfile as sf

from tts_mic import config as cfg
from tts_mic.engines.base import UnsupportedLanguageError
from tts_mic.engines.say_engine import SayEngine


def _config(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    c.voices_dir = tmp_path / "voices"
    return c


def _output_path(cmd):
    """Pull the value after `-o` out of a say command list."""
    return cmd[cmd.index("-o") + 1]


def test_synthesize_returns_clip_from_say_output(tmp_path):
    def fake_runner(cmd, check, capture_output):
        sf.write(_output_path(cmd), np.array([10, 20, 30], dtype=np.int16), 22050)

    engine = SayEngine(_config(tmp_path), runner=fake_runner)
    clip = engine.synthesize("hello", "en")

    assert clip.sample_rate == 22050
    assert clip.samples.dtype == np.int16
    assert clip.samples.tolist() == [10, 20, 30]


def test_czech_uses_zuzana_voice(tmp_path):
    seen = {}

    def fake_runner(cmd, check, capture_output):
        seen["voice"] = cmd[cmd.index("-v") + 1]
        sf.write(_output_path(cmd), np.zeros(4, dtype=np.int16), 22050)

    SayEngine(_config(tmp_path), runner=fake_runner).synthesize("ahoj", "cs")
    assert seen["voice"] == "Zuzana"  # AE1


def test_unknown_language_raises(tmp_path):
    engine = SayEngine(_config(tmp_path), runner=lambda *a, **k: None)
    with pytest.raises(UnsupportedLanguageError):
        engine.synthesize("hallo", "de")


def test_missing_say_binary_raises_clear_error(tmp_path):
    def fake_runner(cmd, check, capture_output):
        raise FileNotFoundError("say")

    engine = SayEngine(_config(tmp_path), runner=fake_runner)
    with pytest.raises(RuntimeError, match="say"):
        engine.synthesize("hi", "en")


def test_temp_file_removed_on_success_and_error(tmp_path):
    captured = {}

    def ok_runner(cmd, check, capture_output):
        captured["path"] = _output_path(cmd)
        sf.write(captured["path"], np.zeros(2, dtype=np.int16), 22050)

    SayEngine(_config(tmp_path), runner=ok_runner).synthesize("hi", "en")
    assert not os.path.exists(captured["path"])  # cleaned on success

    def boom_runner(cmd, check, capture_output):
        captured["path"] = _output_path(cmd)
        raise RuntimeError("say failed")

    with pytest.raises(RuntimeError):
        SayEngine(_config(tmp_path), runner=boom_runner).synthesize("hi", "en")
    assert not os.path.exists(captured["path"])  # cleaned on error path too
