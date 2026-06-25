"""Audio currency and device-addressed playback.

Every engine produces an :class:`AudioClip`; :func:`play` routes it to a named
or indexed output device (e.g. BlackHole) via PortAudio **without** changing the
macOS system default output device.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import sounddevice as sd


@dataclass
class AudioClip:
    """Raw mono PCM audio: int16 samples plus their sample rate in Hz."""

    samples: np.ndarray  # dtype int16
    sample_rate: int


class DeviceNotFoundError(RuntimeError):
    """Raised when no output device matches the requested name."""


def list_output_devices(devices=None) -> list[tuple[int, dict]]:
    """Return (index, device_info) pairs for devices that can play audio."""
    devices = sd.query_devices() if devices is None else devices
    return [
        (index, info)
        for index, info in enumerate(devices)
        if info.get("max_output_channels", 0) > 0
    ]


def resolve_device(name: str, devices=None) -> int:
    """Resolve an output device by case-insensitive substring match.

    Raises :class:`DeviceNotFoundError` (listing available output devices) when
    nothing matches.
    """
    outputs = list_output_devices(devices)
    needle = name.lower()
    for index, info in outputs:
        if needle in info["name"].lower():
            return index
    available = ", ".join(info["name"] for _, info in outputs) or "(none)"
    raise DeviceNotFoundError(
        f"No output device matching {name!r}. Available output devices: {available}"
    )


def play(clip: AudioClip, device: int | str, *, blocking: bool = True) -> None:
    """Play a clip to a specific output device.

    `device` may be a device index or a name to resolve. The macOS default
    output device is never modified — routing is per-call via `device=`.
    """
    target = resolve_device(device) if isinstance(device, str) else device
    sd.play(clip.samples, clip.sample_rate, device=target)
    if blocking:
        sd.wait()
