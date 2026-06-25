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
    missing_devices: list[str]
    missing_voices: list[str]
    messages: list[str]

    @property
    def ok(self) -> bool:
        return not self.missing_devices and not self.missing_voices


def _voice_present(config: Config, language: str) -> bool:
    onnx_path, config_path = config.piper_paths(language)
    return onnx_path.exists() and config_path.exists()


def piper_voices_available(config: Config) -> bool:
    return all(_voice_present(config, lang) for lang in config.piper_voices)


def check(config: Config, devices=None) -> CheckResult:
    """Report on output device presence and Piper voice availability."""
    messages: list[str] = []

    missing_devices: list[str] = []
    for name in config.output_devices:
        try:
            resolve_device(name, devices)
        except DeviceNotFoundError:
            missing_devices.append(name)

    for name in missing_devices:
        if "blackhole" in name.lower():
            messages.append(
                f"Virtual mic {name!r} not found — install BlackHole: {BLACKHOLE_INSTALL}"
            )
        else:
            messages.append(
                f"Output device {name!r} not found (run `:devices` to list options)."
            )

    missing = [lang for lang in config.piper_voices if not _voice_present(config, lang)]
    if missing:
        messages.append(
            f"Missing Piper voice(s) for: {', '.join(missing)}. Download into "
            f"{config.voices_dir} with `python -m piper.download_voices <NAME>` "
            f"(the `say` fallback is used until then)."
        )

    return CheckResult(missing_devices, missing, messages)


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
