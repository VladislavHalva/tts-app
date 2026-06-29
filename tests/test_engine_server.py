"""U2/U7/U9 tests: the stdio JSON engine server."""

import json
import time

from tests.fakes import FakeEngine
from tts_mic import config as cfg
from tts_mic.controller import TtsController
from tts_mic.engine_server import EngineServer


class Capture:
    def __init__(self):
        self.buf = []

    def write(self, s):
        self.buf.append(s)

    def flush(self):
        pass

    def events(self):
        text = "".join(self.buf)
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def actions(self):
        return [e["action"] for e in self.events()]


def _server(tmp_path):
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    engine = FakeEngine()
    plays = []
    controller = TtsController(
        config=config, engine=engine,
        play=lambda clip, devices: plays.append(list(devices)),
        save=lambda *a, **k: None,
    )
    out = Capture()
    return EngineServer(controller=controller, out=out), engine, plays, out


def _wait_for(pred, timeout=2.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pred():
            return True
        time.sleep(0.01)
    return False


def test_ready_pushes_initial_state(tmp_path):
    server, _, _, out = _server(tmp_path)
    server.handle({"action": "ready"})

    actions = out.actions()
    for expected in ("setEngine", "setLanguages", "setDevices", "setRecent", "setBanner"):
        assert expected in actions


def test_speak_emits_status_cycle(tmp_path):
    server, engine, plays, out = _server(tmp_path)
    server.handle({"action": "speak", "text": "hi"})

    assert _wait_for(lambda: any(
        e["action"] == "setStatus" and e["status"] == "idle" for e in out.events()
    ))
    statuses = [e["status"] for e in out.events() if e["action"] == "setStatus"]
    assert statuses == ["synthesizing", "playing", "idle"]  # AE3
    assert engine.calls == [("hi", "en")]
    assert plays == [["BlackHole"]]
    assert any(e["action"] == "setRecent" for e in out.events())


def test_set_devices_and_language_route(tmp_path):
    server, engine, plays, out = _server(tmp_path)
    server.handle({"action": "setDevices", "names": ["BlackHole", "Speakers"]})
    server.handle({"action": "setLanguage", "code": "cs"})
    server.handle({"action": "speak", "text": "ahoj"})

    assert _wait_for(lambda: plays)
    assert plays[-1] == ["BlackHole", "Speakers"]
    assert engine.calls[-1] == ("ahoj", "cs")


def test_synthesis_error_emits_error_banner(tmp_path):
    server, engine, _, out = _server(tmp_path)
    engine.fail_next = True
    server.handle({"action": "speak", "text": "will fail"})

    assert _wait_for(lambda: any(
        e["action"] == "setBanner" and e.get("kind") == "error" for e in out.events()
    ))
    # Controller stays usable: a follow-up speak works.
    server.handle({"action": "speak", "text": "works"})
    assert _wait_for(lambda: engine.calls[-1] == ("works", "en"))


def test_set_devices_rechecks_prerequisites(tmp_path):
    server, _, _, out = _server(tmp_path)
    server.handle({"action": "setDevices", "names": ["ZZZ Nonexistent Device"]})

    # Covers AE2: the re-check emits a banner flagging the missing device.
    banners = [e for e in out.events() if e["action"] == "setBanner"]
    assert banners, "setDevices should trigger a prerequisite re-check"
    assert "ZZZ Nonexistent Device" in banners[-1]["text"]


def test_ready_emits_persisted_settings(tmp_path):
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    config.language = "cs"
    config.output_devices = ["BlackHole 2ch"]
    controller = TtsController(
        config=config, engine=FakeEngine(),
        play=lambda *a, **k: None, save=lambda *a, **k: None,
    )
    out = Capture()
    EngineServer(controller=controller, out=out).handle({"action": "ready"})

    events = {e["action"]: e for e in out.events()}
    assert events["setLanguages"]["current"] == "cs"
    assert events["setDevices"]["selected"] == ["BlackHole 2ch"]


def test_set_commands_persist_via_config(tmp_path):
    config_path = tmp_path / "config.json"
    config = cfg.load(tmp_path / "missing.json")
    config.voices_dir = tmp_path / "voices"
    controller = TtsController(
        config=config, engine=FakeEngine(),
        play=lambda *a, **k: None, config_path=config_path,
    )
    server = EngineServer(controller=controller, out=Capture())
    server.handle({"action": "setLanguage", "code": "cs"})
    server.handle({"action": "setDevices", "names": ["BlackHole", "Speakers"]})

    loaded = cfg.load(config_path)  # a fresh load sees the persisted settings
    assert loaded.language == "cs"
    assert loaded.output_devices == ["BlackHole", "Speakers"]


def test_set_devices_echoes_selection(tmp_path):
    server, _, _, out = _server(tmp_path)
    server.handle({"action": "setDevices", "names": ["BlackHole", "Speakers"]})

    # The UI re-syncs from this echo (so a toggle/restart reflects the selection).
    devices = [e for e in out.events() if e["action"] == "setDevices"]
    assert devices, "setDevices should echo the selection back"
    assert devices[-1]["selected"] == ["BlackHole", "Speakers"]


def test_prereq_ok_clears_banner_with_ok_kind(tmp_path):
    server, _, _, out = _server(tmp_path)
    server.controller.check = lambda *a, **k: type("R", (), {"ok": True, "messages": []})()
    server._push_prereqs()

    banner = [e for e in out.events() if e["action"] == "setBanner"][-1]
    assert banner["text"] == ""
    assert banner["kind"] == "ok"  # clear event is self-describing, not stale "warn"


def test_run_skips_malformed_lines(tmp_path):
    server, _, _, out = _server(tmp_path)
    server.run(stream=iter(["not json\n", "\n", '{"action":"ready"}\n']))
    assert "setEngine" in out.actions()  # the valid line was still processed
