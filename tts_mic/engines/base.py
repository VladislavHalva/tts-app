"""The engine interface every backend implements."""

from __future__ import annotations

from abc import ABC, abstractmethod

from tts_mic.audio import AudioClip


class UnsupportedLanguageError(RuntimeError):
    """Raised when an engine has no voice configured for a language."""


class TTSEngine(ABC):
    """Turns text in a given language into a playable :class:`AudioClip`."""

    name: str = "engine"

    @abstractmethod
    def synthesize(self, text: str, language: str) -> AudioClip:
        """Synthesize `text` in `language` to an int16 PCM clip."""
