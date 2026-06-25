# tts-mic

Type text, hear it spoken into a **virtual microphone** — a macOS terminal tool
for testing a voicebot web-app without talking. You type an utterance, press
Enter, and it speaks that line into a virtual input device that your browser can
select as its microphone. Supports **English and Czech** via a local neural TTS
engine ([Piper](https://github.com/rhasspy/piper)), with macOS `say` as a
zero-download fallback.

Quality is tuned for *intelligible test input*, not natural narration.

---

## How it works

```
you type → engine (Piper / say) → AudioClip → BlackHole (virtual mic) → browser → voicebot
```

A browser can only pick from real audio input devices, so the tool plays
synthesized speech **into** [BlackHole](https://existential.audio/blackhole/) (a
free virtual audio driver). Your browser then selects BlackHole as its
microphone. The tool routes audio to BlackHole directly — your normal speakers
and system default output are never changed.

---

## Requirements

- macOS (uses CoreAudio + the `say` fallback)
- Python 3.11+
- [BlackHole](https://existential.audio/blackhole/) virtual audio driver
- [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`

---

## Setup

### 1. Install BlackHole

```bash
brew install blackhole-2ch
```

### 2. Install the app

```bash
git clone <this-repo> tts-app && cd tts-app
uv sync                 # creates .venv and installs everything
# or, with pip:  pip install .
```

### 3. Download Piper voices

Defaults are `en_US-lessac-medium` (English) and `cs_CZ-jirka-medium` (Czech),
downloaded into `~/.tts-mic/voices`:

```bash
uv run python -m piper.download_voices \
  en_US-lessac-medium cs_CZ-jirka-medium \
  --data-dir ~/.tts-mic/voices
```

Run `uv run python -m piper.download_voices` with no arguments to list every
available voice. If you skip this step, the tool falls back to the macOS `say`
engine automatically.

### 4. Tell your browser to use BlackHole

In **System Settings → Sound → Input**, or in the website's own microphone
picker, select **BlackHole 2ch** as the microphone (and grant the site mic
permission). The tool feeds the device; it cannot choose the mic for the site.

---

## Usage

```bash
uv run tts-mic
```

Then type lines to speak them:

```
tts-mic ready (piper engine). Type text to speak it; :help for commands.
[en] > Hello, can you hear me?
[en] > :lang cs
language -> cs
[cs] > Dobrý den, slyšíte mě?
[cs] > :quit
```

### Commands

| Command          | Effect                                            |
| ---------------- | ------------------------------------------------- |
| `<text>`         | Speak the text into the virtual mic               |
| `:lang <code>`   | Switch language (`:lang cs`, `:lang en`)          |
| `:voice <name>`  | Set the voice for the current language            |
| `:device <name>` | Route audio to a different output device          |
| `:check`         | Re-check BlackHole and voice prerequisites        |
| `:help`          | Show command help                                 |
| `:quit`          | Exit                                              |

Up/down arrows recall previously sent lines (history is kept in `~/.tts-mic/`).

---

## Configuration

Optional config file at `~/.tts-mic/config.json` (created when you save
settings). Defaults:

```json
{
  "output_device": "BlackHole",
  "default_engine": "piper",
  "language": "en",
  "voices_dir": "~/.tts-mic/voices",
  "piper_voices": { "en": "en_US-lessac-medium", "cs": "cs_CZ-jirka-medium" },
  "say_voices":   { "en": "Samantha",            "cs": "Zuzana" }
}
```

The output device is matched by case-insensitive substring, so `"BlackHole"`
matches `"BlackHole 2ch"`.

---

## Troubleshooting

- **"Virtual mic 'BlackHole' not found"** — BlackHole isn't installed. Run
  `brew install blackhole-2ch` and restart the tool.
- **Falls back to the `say` engine** — Piper voices aren't in your voices
  directory. Run the `download_voices` command above.
- **The voicebot hears nothing** — confirm the browser/site mic is set to
  BlackHole, the site has mic permission, and `:check` reports BlackHole
  present.
- **You hear nothing yourself** — that's expected: v1 sends audio only to the
  virtual mic, not your speakers. To monitor it too, create a **Multi-Output
  Device** in *Audio MIDI Setup* combining BlackHole + your speakers and route
  to that.

---

## Running the tests

```bash
uv run pytest
```
