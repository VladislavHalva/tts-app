"""Interactive terminal loop: type a line, speak it into the virtual mic.

`Session` holds the REPL logic (command parsing, speak, error handling) and is
fully testable without a terminal. `main()` wraps it in a ``prompt_toolkit``
session for history and line editing.
"""

from __future__ import annotations

import argparse

from tts_mic import __version__
from tts_mic import audio
from tts_mic import config as cfg
from tts_mic import doctor
from tts_mic.config import Config
from tts_mic.engines.base import TTSEngine

HELP_TEXT = """Commands:
  <text>            speak the text into the virtual mic
  :lang <code>      switch language (e.g. :lang cs, :lang en)
  :voice <name>     set the voice for the current language
  :devices          list available output devices
  :device <a,b,..>  route audio to one or more devices (name or number),
                    e.g. :device BlackHole, MacBook Air Speakers
  :check            re-check device and voice prerequisites
  :save             save current language, voice, and devices as defaults
  :help             show this help
  :quit             exit"""


class Session:
    """REPL state and command handling, decoupled from the terminal."""

    def __init__(
        self,
        config: Config,
        engine: TTSEngine,
        *,
        play=audio.play,
        out=print,
        config_path=None,
    ):
        self.config = config
        self.engine = engine
        self.language = config.language
        self.devices = list(config.output_devices)
        self._play = play
        self._out = out
        self._config_path = config_path

    def speak(self, text: str) -> None:
        """Synthesize and play one utterance; errors never kill the loop."""
        try:
            clip = self.engine.synthesize(text, self.language)
            self._play(clip, self.devices)
        except Exception as exc:  # noqa: BLE001 - REPL must survive any failure
            self._out(f"[error] {exc}")

    def handle(self, line: str) -> bool:
        """Process one input line. Returns False only when the user quits."""
        line = line.strip()
        if not line:
            return True
        if line.startswith(":"):
            return self._command(line[1:])
        self.speak(line)
        return True

    def _command(self, body: str) -> bool:
        parts = body.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("quit", "q", "exit"):
            return False
        if cmd in ("help", "?"):
            self._out(HELP_TEXT)
        elif cmd == "lang":
            self._set_language(arg)
        elif cmd == "voice":
            self._set_voice(arg)
        elif cmd == "devices":
            self._list_devices()
        elif cmd == "device":
            self._set_devices(arg)
        elif cmd == "check":
            self._run_check()
        elif cmd == "save":
            self._save_settings()
        else:
            self._out(f"[error] unknown command :{cmd} (try :help)")
        return True

    def _set_language(self, code: str) -> None:
        if not code:
            self._out("[error] usage: :lang <code>")
            return
        self.language = code
        self._out(f"language -> {code}")

    def _set_voice(self, name: str) -> None:
        if not name:
            self._out("[error] usage: :voice <name>")
            return
        if self.engine.name == "say":
            self.config.say_voices[self.language] = name
        else:
            self.config.piper_voices[self.language] = name
        # Rebuild so the new voice (and any resulting engine fallback) takes hold.
        self.engine = doctor.select_engine(self.config, notify=self._out)
        self._out(f"voice for {self.language} -> {name}")

    def _list_devices(self) -> None:
        selected = {str(d).lower() for d in self.devices}
        for index, info in audio.list_output_devices():
            name = info["name"]
            mark = "*" if (str(index) in selected or name.lower() in selected) else " "
            self._out(f" {mark} {index}: {name}")
        self._out("(* = currently selected; pick with `:device <a, b>`)")

    def _resolve_spec(self, spec: str) -> int:
        """Resolve one device spec (index or name) to a device index."""
        spec = spec.strip()
        if spec.isdigit():
            index = int(spec)
            if index in {i for i, _ in audio.list_output_devices()}:
                return index
            raise audio.DeviceNotFoundError(f"No output device with index {index}")
        return audio.resolve_device(spec)

    def _set_devices(self, arg: str) -> None:
        if not arg:
            self._out(f"[error] usage: :device <a, b>  (current: {', '.join(self.devices)})")
            return
        specs = [s.strip() for s in arg.split(",") if s.strip()]
        try:
            names = [audio.device_name(self._resolve_spec(spec)) for spec in specs]
        except audio.DeviceNotFoundError as exc:
            self._out(f"[error] {exc} — selection unchanged")
            return
        resolved_names = list(dict.fromkeys(names))  # de-dupe, preserve order
        self.devices = resolved_names
        self.config.output_devices = resolved_names
        self._out(f"output devices -> {', '.join(resolved_names)}")

    def _run_check(self) -> None:
        result = doctor.check(self.config)
        if result.ok:
            self._out("All prerequisites present.")
        for message in result.messages:
            self._out(message)

    def _save_settings(self) -> None:
        # Fold the live session state into config before persisting it.
        self.config.language = self.language
        self.config.output_devices = list(self.devices)
        try:
            path = cfg.save(self.config, self._config_path)
        except OSError as exc:
            self._out(f"[error] could not save settings: {exc}")
            return
        self._out(f"saved settings to {path}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        prog="tts-mic",
        description="Type text and speak it into a virtual microphone "
        "(BlackHole) for voicebot testing.",
    )
    parser.add_argument("--version", action="version", version=f"tts-mic {__version__}")
    parser.parse_args(argv)

    from prompt_toolkit import PromptSession
    from prompt_toolkit.history import FileHistory

    config = cfg.load()
    engine = doctor.select_engine(config, notify=print)
    for message in doctor.check(config).messages:
        print(message)

    session = Session(config, engine)

    cfg.APP_DIR.mkdir(parents=True, exist_ok=True)
    prompt = PromptSession(history=FileHistory(str(cfg.APP_DIR / "history")))
    print(
        f"tts-mic ready ({engine.name} engine). "
        "Type text to speak it; :help for commands."
    )

    while True:
        try:
            line = prompt.prompt(f"[{session.language}] > ")
        except (EOFError, KeyboardInterrupt):
            break
        if not session.handle(line):
            break
    print("bye")


if __name__ == "__main__":
    main()
