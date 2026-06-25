"""Pluggable TTS engines."""

from tts_mic.engines.base import TTSEngine, UnsupportedLanguageError

__all__ = ["TTSEngine", "UnsupportedLanguageError"]
