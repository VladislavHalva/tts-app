"""Prerequisite checks and engine selection.

Detects whether BlackHole and the configured Piper voices are present, and
chooses a working engine — Piper when its voices exist, otherwise the macOS
``say`` fallback — with actionable guidance for anything missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from tts_mic.audio import DeviceNotFoundError, resolve_device
from tts_mic.config import Config
from tts_mic.engines.base import TTSEngine
from tts_mic.engines.piper_engine import PiperEngine
from tts_mic.engines.say_engine import SayEngine

BLACKHOLE_INSTALL = "brew install blackhole-2ch"


@dataclass
class CheckResult:
    blackhole_present: bool
    missing_voices: list[str]
    messages: list[str]

    @property
    def ok(self) -> bool:
        return self.blackhole_present and not self.missing_voices


def _voice_present(config: Config, language: str) -> bool:
    onnx_path, config_path = config.piper_paths(language)
    return onnx_path.exists() and config_path.exists()


def piper_voices_available(config: Config) -> bool:
    return all(_voice_present(config, lang) for lang in config.piper_voices)


def check(config: Config, devices=None) -> CheckResult:
    """Report on BlackHole presence and Piper voice availability."""
    messages: list[str] = []

    try:
        resolve_device(config.output_device, devices)
        blackhole_present = True
    except DeviceNotFoundError:
        blackhole_present = False
        messages.append(
            f"Virtual mic {config.output_device!r} not found — "
            f"install BlackHole: {BLACKHOLE_INSTALL}"
        )

    missing = [lang for lang in config.piper_voices if not _voice_present(config, lang)]
    if missing:
        messages.append(
            f"Missing Piper voice(s) for: {', '.join(missing)}. Download into "
            f"{config.voices_dir} with `python -m piper.download_voices <NAME>` "
            f"(the `say` fallback is used until then)."
        )

    return CheckResult(blackhole_present, missing, messages)


def select_engine(config: Config, notify=None) -> TTSEngine:
    """Pick Piper when its voices exist, else fall back to `say`."""
    notify = notify or (lambda _message: None)

    if config.default_engine == "say":
        return SayEngine(config)

    if piper_voices_available(config):
        return PiperEngine(config)

    notify(
        "Piper voices not found — falling back to the macOS `say` engine. "
        "Run `python -m piper.download_voices <NAME>` for higher quality."
    )
    return SayEngine(config)
