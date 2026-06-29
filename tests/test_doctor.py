"""U6 tests: prerequisite checks and engine selection."""

from tts_mic import config as cfg
from tts_mic import doctor
from tts_mic.engines.piper_engine import PiperEngine
from tts_mic.engines.say_engine import SayEngine

WITH_BLACKHOLE = [{"name": "BlackHole 2ch", "max_output_channels": 2}]
WITHOUT_BLACKHOLE = [{"name": "MacBook Pro Speakers", "max_output_channels": 2}]


def _config(tmp_path):
    c = cfg.load(tmp_path / "missing.json")
    c.voices_dir = tmp_path / "voices"
    c.voices_dir.mkdir(parents=True, exist_ok=True)
    return c


def _install_voices(config):
    for lang in config.piper_voices:
        onnx_path, config_path = config.piper_paths(lang)
        onnx_path.write_bytes(b"fake-model")
        config_path.write_text("{}")


def test_all_present_reports_ok_and_selects_piper(tmp_path):
    config = _config(tmp_path)
    _install_voices(config)

    result = doctor.check(config, devices=WITH_BLACKHOLE)
    assert result.ok
    assert isinstance(doctor.select_engine(config), PiperEngine)


def test_missing_voices_falls_back_to_say_with_instruction(tmp_path):
    config = _config(tmp_path)  # no voice files installed
    notes = []

    result = doctor.check(config, devices=WITH_BLACKHOLE)
    engine = doctor.select_engine(config, notify=notes.append)

    # AE3: fall back to say, and the report tells the user how to get voices.
    assert isinstance(engine, SayEngine)
    assert any("download_voices" in m for m in result.messages)
    assert any("say" in n for n in notes)


def test_missing_blackhole_is_flagged_not_raised(tmp_path):
    config = _config(tmp_path)
    _install_voices(config)

    result = doctor.check(config, devices=WITHOUT_BLACKHOLE)
    assert "BlackHole" in result.missing_devices
    assert any(doctor.BLACKHOLE_INSTALL in m for m in result.messages)


def test_check_consults_device_list_for_blackhole(tmp_path):
    config = _config(tmp_path)
    _install_voices(config)

    assert doctor.check(config, devices=WITH_BLACKHOLE).missing_devices == []
    assert doctor.check(config, devices=WITHOUT_BLACKHOLE).missing_devices == ["BlackHole"]


def test_missing_non_blackhole_device_gives_generic_hint(tmp_path):
    config = _config(tmp_path)
    _install_voices(config)
    config.output_devices = ["Sennheiser Headphones"]

    result = doctor.check(config, devices=WITH_BLACKHOLE)
    assert result.missing_devices == ["Sennheiser Headphones"]
    assert any("not found" in m and "Sennheiser" in m for m in result.messages)  # generic, not brew hint
