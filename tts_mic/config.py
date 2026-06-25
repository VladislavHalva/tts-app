"""Configuration: default output device, per-language voices, voices directory.

Persisted as JSON (stdlib read + write, nested-dict friendly). Defaults are used
when no config file is present; a partial file overrides only the keys it sets.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path.home() / ".tts-mic"
DEFAULT_CONFIG_PATH = APP_DIR / "config.json"
DEFAULT_VOICES_DIR = APP_DIR / "voices"

# Default Piper voice model names (resolved to <voices_dir>/<name>.onnx + .json).
DEFAULT_PIPER_VOICES = {
    "en": "en_US-lessac-medium",
    "cs": "cs_CZ-jirka-medium",
}

# Default macOS `say` voices per language.
DEFAULT_SAY_VOICES = {
    "en": "Samantha",
    "cs": "Zuzana",
}


@dataclass
class Config:
    """Effective runtime configuration."""

    output_devices: list[str] = field(default_factory=lambda: ["BlackHole"])
    default_engine: str = "piper"
    language: str = "en"
    voices_dir: Path = field(default_factory=lambda: DEFAULT_VOICES_DIR)
    piper_voices: dict[str, str] = field(
        default_factory=lambda: dict(DEFAULT_PIPER_VOICES)
    )
    say_voices: dict[str, str] = field(
        default_factory=lambda: dict(DEFAULT_SAY_VOICES)
    )

    @property
    def output_device(self) -> str:
        """Primary output device (first selected); "" if none."""
        return self.output_devices[0] if self.output_devices else ""

    def piper_paths(self, language: str) -> tuple[Path, Path]:
        """Return (onnx_path, config_path) for a language's Piper voice.

        Raises KeyError if the language has no configured voice.
        """
        name = self.piper_voices[language]
        base = self.voices_dir / name
        return Path(f"{base}.onnx"), Path(f"{base}.onnx.json")


def load(path: Path | None = None) -> Config:
    """Load config, merging any file contents over the defaults."""
    path = path or DEFAULT_CONFIG_PATH
    config = Config()
    if not path.exists():
        return config

    data = json.loads(path.read_text())
    if isinstance(data.get("output_devices"), list):
        config.output_devices = [str(d) for d in data["output_devices"]]
    elif "output_device" in data:  # back-compat with single-device configs
        config.output_devices = [str(data["output_device"])]
    if "default_engine" in data:
        config.default_engine = data["default_engine"]
    if "language" in data:
        config.language = data["language"]
    if "voices_dir" in data:
        config.voices_dir = Path(data["voices_dir"]).expanduser()
    # Nested voice maps merge over defaults so setting one language keeps others.
    if isinstance(data.get("piper_voices"), dict):
        config.piper_voices.update(data["piper_voices"])
    if isinstance(data.get("say_voices"), dict):
        config.say_voices.update(data["say_voices"])
    return config


def save(config: Config, path: Path | None = None) -> Path:
    """Persist config as JSON, ensuring the parent and voices dirs exist."""
    path = path or DEFAULT_CONFIG_PATH
    config.voices_dir = config.voices_dir.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    config.voices_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "output_devices": config.output_devices,
        "default_engine": config.default_engine,
        "language": config.language,
        "voices_dir": str(config.voices_dir),
        "piper_voices": config.piper_voices,
        "say_voices": config.say_voices,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return path
