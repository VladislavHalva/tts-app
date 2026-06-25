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

| Command             | Effect                                                     |
| ------------------- | ---------------------------------------------------------- |
| `<text>`            | Speak the text into the selected output device(s)          |
| `:lang <code>`      | Switch language (`:lang cs`, `:lang en`)                   |
| `:voice <name>`     | Set the voice for the current language                     |
| `:devices`          | List available output devices (numbered; `*` = selected)   |
| `:device <a, b>`    | Route audio to one or more devices, by name or number      |
| `:check`            | Re-check device and voice prerequisites                    |
| `:save`             | Save current language, voice, and devices as the defaults  |
| `:help`             | Show command help                                          |
| `:quit`             | Exit                                                       |

Up/down arrows recall previously sent lines (history is kept in `~/.tts-mic/`).

### Choosing output devices

By default audio goes only to BlackHole (the virtual mic). You can route it to
any output device — or **several at once** so you hear it yourself while the
voicebot still receives it:

```
[en] > :devices
 * 3: BlackHole 2ch
   5: MacBook Air Speakers
   2: AirPods Pro
   (* = currently selected; pick with `:device <a, b>`)
[en] > :device BlackHole, AirPods Pro
output devices -> BlackHole 2ch, AirPods Pro
```

Selecting BlackHole **plus** your headphones plays to both simultaneously — no
macOS Multi-Output Device setup required. Specify devices by name (substring
match) or by the number shown in `:devices`.

---

## Menu-bar app (no terminal)

Prefer clicking to typing commands? There's a pinned menu-bar app: a 🎙️ status
icon plus a small always-on-top window with a text box, EN/CS toggle, device
picker, recent-utterance list, and status/prerequisite feedback. It reuses the
same engine and settings as the CLI.

Run it during development:

```bash
uv run tts-mic-app
```

Build a double-clickable `.app` (personal, local use — references this venv):

```bash
uv run python setup_app.py py2app -A
open dist/tts-mic.app          # launches; look for the 🎙️ menu-bar icon
```

The build is **alias mode** (`-A`): the app references this checkout's `.venv`,
so it runs on this machine as long as the repo and venv stay in place — which is
exactly the personal-use scope. First launch of an unsigned app may need
right-click → Open (Gatekeeper). A fully self-contained, distributable bundle
(dropping `-A`) is out of scope today — it requires collecting onnxruntime,
PortAudio, and espeak-ng into the bundle.

Settings changed in the app (language, devices) auto-save to the same
`~/.tts-mic/config.json` the CLI uses.

## Configuration

Settings changed in a session (`:lang`, `:voice`, `:device`) last only for that
session until you run **`:save`**, which writes them to `~/.tts-mic/config.json`
as the new defaults. You can also hand-edit that file. Defaults:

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

Output devices are matched by case-insensitive substring, so `"BlackHole"`
matches `"BlackHole 2ch"`. List more than one to play to all of them at once.

---

## Troubleshooting

- **"Virtual mic 'BlackHole' not found"** — BlackHole isn't installed. Run
  `brew install blackhole-2ch` and restart the tool.
- **Falls back to the `say` engine** — Piper voices aren't in your voices
  directory. Run the `download_voices` command above.
- **The voicebot hears nothing** — confirm the browser/site mic is set to
  BlackHole, the site has mic permission, and `:check` reports BlackHole
  present.
- **You hear nothing yourself** — by default audio goes only to the virtual
  mic. To monitor it too, add your speakers/headphones alongside BlackHole:
  `:device BlackHole, MacBook Air Speakers` (see *Choosing output devices*).

---

## Running the tests

```bash
uv run pytest
```
