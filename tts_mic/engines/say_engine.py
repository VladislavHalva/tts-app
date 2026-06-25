"""macOS ``say`` fallback backend.

``say`` can only play to the default device, so this backend captures speech to
a temporary little-endian int16 WAV, reads it back into an :class:`AudioClip`,
and lets the shared playback path route it to BlackHole.
"""

from __future__ import annotations

import os
import subprocess
import tempfile

import numpy as np
import soundfile as sf

from tts_mic.audio import AudioClip
from tts_mic.config import Config
from tts_mic.engines.base import TTSEngine, UnsupportedLanguageError


class SayEngine(TTSEngine):
    name = "say"

    def __init__(self, config: Config, sample_rate: int = 22050, runner=subprocess.run):
        self._config = config
        self._sample_rate = sample_rate
        self._runner = runner

    def synthesize(self, text: str, language: str) -> AudioClip:
        try:
            voice = self._config.say_voices[language]
        except KeyError as exc:
            raise UnsupportedLanguageError(
                f"No `say` voice configured for language {language!r}"
            ) from exc

        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            self._run_say(voice, text, path)
            samples, rate = sf.read(path, dtype="int16")
            return AudioClip(np.asarray(samples, dtype=np.int16), int(rate))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def _run_say(self, voice: str, text: str, path: str) -> None:
        cmd = [
            "say",
            "-v", voice,
            "-o", path,
            f"--data-format=LEI16@{self._sample_rate}",
            text,
        ]
        try:
            self._runner(cmd, check=True, capture_output=True)
        except FileNotFoundError as exc:
            raise RuntimeError(
                "`say` is unavailable — the macOS fallback engine needs macOS."
            ) from exc
