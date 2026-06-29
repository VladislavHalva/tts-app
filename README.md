# tts-mic

Type text, hear it spoken into a **virtual microphone** — a macOS tool for
testing a voicebot web-app without talking. You type an utterance and it speaks
into a virtual input device your browser can pick as its mic. Supports **English
and Czech** via a local neural TTS engine ([Piper](https://github.com/rhasspy/piper)),
with macOS `say` as a fallback.

Two front-ends share one engine:
- **Native menu-bar app** — a pinned Liquid Glass bar (see [`macapp/`](macapp/README.md)).
- **Terminal CLI** — scriptable, GUI-free (`tts-mic`).

Quality is tuned for *intelligible test input*, not natural narration.

---

## How it works

```
you type → engine (Piper / say) → AudioClip → BlackHole (virtual mic) → browser → voicebot
```

A browser can only pick real audio input devices, so the tool plays synthesized
speech **into** [BlackHole](https://existential.audio/blackhole/) (a free virtual
audio driver); your browser then selects BlackHole as its microphone. Audio is
routed to BlackHole directly — your normal output and system default are
untouched.

---

## Requirements

- macOS (CoreAudio + the `say` fallback)
- Python 3.11+ and [`uv`](https://docs.astral.sh/uv/)
- [BlackHole](https://existential.audio/blackhole/) virtual audio driver

## Setup

```bash
brew install blackhole-2ch          # the virtual mic
uv sync                              # install the engine
uv run python -m piper.download_voices \
  en_US-lessac-medium cs_CZ-jirka-medium \
  --data-dir ~/.tts-mic/voices       # neural voices (skip → falls back to `say`)
```

Then, in the browser / voicebot site, select **BlackHole 2ch** as the microphone.

If BlackHole doesn't appear after install, restart CoreAudio or reboot (Homebrew
drops the driver in place but can't reload the audio daemon).

---

## The two front-ends

### Native menu-bar app

A pinned Liquid Glass bar with input, send, language, device picker, recent, and
status. See **[`macapp/README.md`](macapp/README.md)** for build/run.

```bash
cd macapp && ./build_app.sh && open dist/TtsMic.app
```

### Terminal CLI

```bash
uv run tts-mic
```

| Command             | Effect                                            |
| ------------------- | ------------------------------------------------- |
| `<text>`            | Speak the text into the selected device(s)        |
| `:lang <code>`      | Switch language (`:lang cs`, `:lang en`)          |
| `:voice <name>`     | Set the voice for the current language            |
| `:devices`          | List available output devices                     |
| `:device <a, b>`    | Route to one or more devices (name or number)     |
| `:check`            | Re-check device and voice prerequisites           |
| `:save`             | Save current language/voice/devices as defaults   |
| `:help` / `:quit`   | Help / exit                                        |

---

## Configuration

Settings persist to `~/.tts-mic/config.json` (written by the app, or by the CLI's
`:save`, or hand-edited). Defaults:

```json
{
  "output_devices": ["BlackHole"],
  "default_engine": "piper",
  "language": "en",
  "voices_dir": "~/.tts-mic/voices",
  "piper_voices": { "en": "en_US-lessac-medium", "cs": "cs_CZ-jirka-medium" },
  "say_voices":   { "en": "Samantha",            "cs": "Zuzana" }
}
```

Output devices match by case-insensitive substring; list more than one to play to
all of them at once.

---

## Tests

```bash
uv run pytest               # engine, routing, config, stdio server
cd macapp && swift test     # the native app's IPC client
```
