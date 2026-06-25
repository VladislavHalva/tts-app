"""U4 tests: engine interface + Piper backend (PiperVoice stubbed)."""

from dataclasses import dataclass

import numpy as np
import pytest

from tts_mic import config as cfg
from tts_mic.engines.base import UnsupportedLanguageError
from tts_mic.engines.piper_engine import PiperEngine


@dataclass
class FakeChunk:
    audio_int16_array: np.ndarray
    sample_rate: int


class FakeVoice:
    def __init__(self, rate=22050):
        self.rate = rate

    def synthesize(self, text):
        if not text:
            return
        # Two chunks, to prove concatenation.
        yield FakeChunk(np.array([1, 2, 3], dtype=np.int16), self.rate)
        yield FakeChunk(np.array([4, 5], dtype=np.int16), self.rate)


def _config(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    c.voices_dir = tmp_path / "voices"
    return c


def test_synthesize_concatenates_chunks_and_keeps_rate(tmp_path):
    engine = PiperEngine(_config(tmp_path), loader=lambda *a: FakeVoice(rate=16000))
    clip = engine.synthesize("hello", "en")

    assert clip.sample_rate == 16000
    assert clip.samples.dtype == np.int16
    assert clip.samples.tolist() == [1, 2, 3, 4, 5]  # both chunks, in order


def test_synthesize_selects_language_specific_voice(tmp_path):
    loaded_paths = []

    def loader(onnx, config_path):
        loaded_paths.append(onnx)
        return FakeVoice()

    config = _config(tmp_path)
    engine = PiperEngine(config, loader=loader)
    engine.synthesize("ahoj", "cs")

    # AE1: the Czech voice was loaded, not the English one.
    assert config.piper_voices["cs"] in loaded_paths[0]
    assert config.piper_voices["en"] not in loaded_paths[0]


def test_unknown_language_raises(tmp_path):
    engine = PiperEngine(_config(tmp_path), loader=lambda *a: FakeVoice())
    with pytest.raises(UnsupportedLanguageError):
        engine.synthesize("hallo", "de")


def test_empty_text_returns_empty_clip(tmp_path):
    engine = PiperEngine(_config(tmp_path), loader=lambda *a: FakeVoice())
    clip = engine.synthesize("", "en")
    assert clip.samples.size == 0


def test_voice_loaded_once_and_cached(tmp_path):
    loads = []
    engine = PiperEngine(
        _config(tmp_path),
        loader=lambda *a: loads.append(1) or FakeVoice(),
    )
    engine.synthesize("one", "en")
    engine.synthesize("two", "en")
    assert len(loads) == 1  # cached after first use
