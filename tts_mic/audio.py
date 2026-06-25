"""Audio currency and device-addressed playback.

Every engine produces an :class:`AudioClip`; :func:`play` routes it to a named
or indexed output device (e.g. BlackHole) via PortAudio **without** changing the
macOS system default output device.
"""

from __future__ import annotations

import threading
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


def _device_channels(device: int) -> int:
    """Output channel count for a device, defaulting to mono on lookup failure."""
    try:
        return max(1, int(sd.query_devices(device)["max_output_channels"]))
    except Exception:  # noqa: BLE001 - fall back to mono if the query fails
        return 1


def _to_channels(samples: np.ndarray, channels: int) -> np.ndarray:
    """Shape mono samples into (frames, channels), duplicating across channels."""
    mono = samples.reshape(-1, 1)
    if channels <= 1:
        return mono
    return np.repeat(mono, channels, axis=1)


def _play_one(clip: AudioClip, device: int) -> None:
    channels = _device_channels(device)
    data = _to_channels(clip.samples, channels)
    with sd.OutputStream(
        samplerate=clip.sample_rate,
        device=device,
        channels=channels,
        dtype="int16",
    ) as stream:
        stream.write(data)


def device_name(index: int) -> str:
    """Return the canonical name of a device by index."""
    return sd.query_devices(index)["name"]


def play(clip: AudioClip, devices: int | str | list[int | str]) -> None:
    """Play a clip to one or more output devices simultaneously.

    `devices` may be a single device (index or name) or a list of them — e.g.
    BlackHole plus your headphones. Each device gets its own stream on its own
    thread so playback is concurrent. The macOS default output device is never
    modified; routing is per-stream via `device=`.
    """
    targets = devices if isinstance(devices, (list, tuple)) else [devices]
    resolved = [resolve_device(d) if isinstance(d, str) else d for d in targets]
    if not resolved:
        raise ValueError("No output device specified")

    if len(resolved) == 1:
        _play_one(clip, resolved[0])
        return

    errors: list[tuple[int, Exception]] = []

    def run(device: int) -> None:
        try:
            _play_one(clip, device)
        except Exception as exc:  # noqa: BLE001 - report per-device, don't lose it
            errors.append((device, exc))

    threads = [
        threading.Thread(target=run, args=(device,), daemon=True)
        for device in resolved
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    if errors:
        detail = "; ".join(f"device {device}: {exc}" for device, exc in errors)
        raise RuntimeError(f"Playback failed on {len(errors)} device(s) — {detail}")
