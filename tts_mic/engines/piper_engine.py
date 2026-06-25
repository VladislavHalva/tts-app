"""Piper local-neural TTS backend (default engine).

Loads a :class:`PiperVoice` per language on first use and streams
``synthesize()`` into a single :class:`AudioClip`.
"""

from __future__ import annotations

import numpy as np
from piper import PiperVoice

from tts_mic.audio import AudioClip
from tts_mic.config import Config
from tts_mic.engines.base import TTSEngine, UnsupportedLanguageError

# Used only for the degenerate empty-text case where Piper yields no chunks.
_FALLBACK_SAMPLE_RATE = 22050


class PiperEngine(TTSEngine):
    name = "piper"

    def __init__(self, config: Config, loader=PiperVoice.load):
        self._config = config
        self._loader = loader
        self._voices: dict[str, object] = {}

    def _voice(self, language: str):
        if language not in self._voices:
            try:
                onnx_path, config_path = self._config.piper_paths(language)
            except KeyError as exc:
                raise UnsupportedLanguageError(
                    f"No Piper voice configured for language {language!r}"
                ) from exc
            self._voices[language] = self._loader(str(onnx_path), str(config_path))
        return self._voices[language]

    def synthesize(self, text: str, language: str) -> AudioClip:
        voice = self._voice(language)
        chunks = list(voice.synthesize(text))
        if not chunks:
            return AudioClip(np.zeros(0, dtype=np.int16), _FALLBACK_SAMPLE_RATE)
        samples = np.concatenate([c.audio_int16_array for c in chunks])
        return AudioClip(samples.astype(np.int16, copy=False), chunks[0].sample_rate)
