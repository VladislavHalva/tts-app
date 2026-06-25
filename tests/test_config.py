"""U2 tests: config defaults, partial override, voices dir, round-trip."""

import json

from tts_mic import config as cfg


def test_defaults_load_when_no_file(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    assert c.output_devices == ["BlackHole"]
    assert c.output_device == "BlackHole"  # convenience accessor = first
    assert c.default_engine == "piper"
    assert "en" in c.piper_voices
    assert "cs" in c.piper_voices


def test_partial_file_overrides_only_its_keys(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"output_devices": ["BlackHole", "MacBook Air Speakers"]}))

    c = cfg.load(path)
    assert c.output_devices == ["BlackHole", "MacBook Air Speakers"]  # overridden
    assert c.default_engine == "piper"                                # default preserved


def test_legacy_single_device_key_still_loads(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"output_device": "BlackHole 16ch"}))

    c = cfg.load(path)
    assert c.output_devices == ["BlackHole 16ch"]  # back-compat with old configs


def test_partial_voice_map_merges_with_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"piper_voices": {"cs": "cs_CZ-custom-high"}}))

    c = cfg.load(path)
    assert c.piper_voices["cs"] == "cs_CZ-custom-high"  # overridden
    assert "en" in c.piper_voices                        # default kept


def test_voices_dir_resolves_absolute_and_created_on_save(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    c.voices_dir = tmp_path / "voices"
    cfg.save(c, tmp_path / "config.json")

    assert c.voices_dir.is_absolute()
    assert c.voices_dir.is_dir()


def test_round_trip_save_then_load(tmp_path):
    path = tmp_path / "config.json"
    c = cfg.load(tmp_path / "missing.json")
    c.output_devices = ["BlackHole 2ch", "MacBook Air Speakers"]
    c.language = "cs"
    c.voices_dir = tmp_path / "voices"
    cfg.save(c, path)

    loaded = cfg.load(path)
    assert loaded.output_devices == ["BlackHole 2ch", "MacBook Air Speakers"]
    assert loaded.language == "cs"
    assert loaded.voices_dir == c.voices_dir


def test_piper_paths_for_language(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    c.voices_dir = tmp_path / "voices"
    c.piper_voices["en"] = "en_US-lessac-medium"

    onnx, conf = c.piper_paths("en")
    assert onnx.name == "en_US-lessac-medium.onnx"
    assert conf.name == "en_US-lessac-medium.onnx.json"
