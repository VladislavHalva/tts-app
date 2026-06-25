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


class FakeStream:
    def __init__(self, opened, **kwargs):
        self._opened = opened
        self._kwargs = kwargs

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, data):
        self._opened.append(
            {**self._kwargs, "frames": data.shape[0], "channels": data.shape[1]}
        )


def _stub_streams(monkeypatch, channels=2):
    opened = []
    monkeypatch.setattr(
        audio.sd, "query_devices",
        lambda dev: {"max_output_channels": channels, "name": f"Dev{dev}"},
    )
    monkeypatch.setattr(
        audio.sd, "OutputStream", lambda **kw: FakeStream(opened, **kw)
    )
    return opened


def test_play_single_device_opens_one_stream(monkeypatch):
    opened = _stub_streams(monkeypatch, channels=2)
    audio.play(_clip(), devices=2)

    assert len(opened) == 1
    assert opened[0]["device"] == 2
    assert opened[0]["samplerate"] == 22050
    assert opened[0]["channels"] == 2  # mono duplicated to the device's channels


def test_play_multiple_devices_opens_a_stream_each(monkeypatch):
    opened = _stub_streams(monkeypatch, channels=2)
    audio.play(_clip(), devices=[2, 5])

    assert {o["device"] for o in opened} == {2, 5}  # one stream per device


def test_play_surfaces_per_device_failure(monkeypatch):
    # A device failing mid-batch must raise, not fail silently.
    def boom(clip, device):
        if device == 5:
            raise RuntimeError("device gone")

    monkeypatch.setattr(audio, "_play_one", boom)
    with pytest.raises(RuntimeError, match="device 5"):
        audio.play(_clip(), devices=[2, 5])


def test_play_does_not_touch_system_default(monkeypatch):
    # AE2: routing must leave sounddevice.default.device untouched.
    _stub_streams(monkeypatch)
    before = list(audio.sd.default.device)

    audio.play(_clip(), devices=2)

    assert list(audio.sd.default.device) == before


def test_to_channels_duplicates_mono_across_channels():
    mono = np.array([1, 2, 3], dtype=np.int16)
    stereo = audio._to_channels(mono, 2)
    assert stereo.shape == (3, 2)
    assert stereo[:, 0].tolist() == stereo[:, 1].tolist() == [1, 2, 3]
