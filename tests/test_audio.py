"""U3 tests: device resolution and device-addressed playback."""

import numpy as np
import pytest

from tts_mic import audio
from tts_mic.audio import AudioClip, DeviceNotFoundError

FAKE_DEVICES = [
    {"name": "MacBook Pro Microphone", "max_output_channels": 0},
    {"name": "MacBook Pro Speakers", "max_output_channels": 2},
    {"name": "BlackHole 2ch", "max_output_channels": 2},
]


def _clip():
    return AudioClip(samples=np.zeros(8, dtype=np.int16), sample_rate=22050)


def test_resolve_device_matches_substring_case_insensitive():
    assert audio.resolve_device("blackhole", devices=FAKE_DEVICES) == 2


def test_resolve_device_skips_input_only_devices():
    # The microphone (index 0) has no output channels and must not match.
    assert audio.resolve_device("Speakers", devices=FAKE_DEVICES) == 1


def test_resolve_device_unknown_raises_with_available_list():
    with pytest.raises(DeviceNotFoundError) as exc:
        audio.resolve_device("Soundflower", devices=FAKE_DEVICES)
    msg = str(exc.value)
    assert "BlackHole 2ch" in msg  # lists available output devices


def test_play_routes_clip_to_device(monkeypatch):
    calls = {}
    monkeypatch.setattr(
        audio.sd, "play",
        lambda samples, rate, device: calls.update(rate=rate, device=device),
    )
    monkeypatch.setattr(audio.sd, "wait", lambda: calls.update(waited=True))

    audio.play(_clip(), device=2)

    assert calls["rate"] == 22050
    assert calls["device"] == 2
    assert calls["waited"] is True


def test_play_does_not_touch_system_default(monkeypatch):
    # AE2: routing must leave sounddevice.default.device untouched.
    monkeypatch.setattr(audio.sd, "play", lambda *a, **k: None)
    monkeypatch.setattr(audio.sd, "wait", lambda: None)
    before = list(audio.sd.default.device)  # snapshot the live default

    audio.play(_clip(), device=2)

    assert list(audio.sd.default.device) == before
