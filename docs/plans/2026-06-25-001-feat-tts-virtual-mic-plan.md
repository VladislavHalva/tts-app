# feat: TTS Virtual Microphone — terminal TTS into BlackHole

**Origin:** `docs/brainstorms/2026-06-25-tts-virtual-mic-requirements.md`
**Plan type:** feat · **Depth:** Standard

---

## Summary

Build a macOS terminal tool that turns typed lines into audible English/Czech
speech and plays each utterance into the BlackHole virtual input device, so a
browser selecting BlackHole as its microphone hears synthesized speech. A
pluggable engine layer ships two backends — Piper (local neural, default) and
macOS `say` (fallback) — both producing a uniform PCM clip that a single
device-addressed playback path routes to BlackHole without changing the system
default output.

---

## Problem Frame

The user is building a voicebot web-app and needs to drive its mic input by
typing instead of speaking aloud, repeatably and silently (see origin). A
browser can only select real CoreAudio input devices, so the tool feeds a
virtual input (BlackHole) rather than being a microphone itself. Quality needs
to be intelligible, not natural — which is why a lightweight local model
(Piper) is sufficient and a custom audio driver is unnecessary.

---

## Key Technical Decisions

- **Language & packaging: Python 3.11+, single installable package with a
  console entry point (`tts-mic`).** Python makes Piper, subprocess `say`, and
  PortAudio device routing trivial to wire together. (see origin: terminal-tool
  decision.)

- **Uniform audio currency: an `AudioClip` of int16 PCM + sample rate.** Every
  engine returns the same shape; one playback path consumes it. This is what
  keeps the engine layer genuinely pluggable and the routing code engine-blind.

- **Playback via `sounddevice` (PortAudio), device-addressed.** `sounddevice`
  enumerates CoreAudio devices (including BlackHole) and plays a buffer to a
  named/index device via the `device=` argument — without mutating the macOS
  default output. This directly satisfies R5/R6 and is why a browser UI was
  rejected upstream (browsers can't target an output device reliably).

- **Piper backend: `piper-tts` ≥1.4.2, `PiperVoice.load()` + streaming
  `synthesize()`.** Streaming yields `AudioChunk` objects (`sample_rate`,
  `sample_width`, int16 audio) that concatenate into an `AudioClip`. Piper
  embeds espeak-ng for phonemization, so no extra system phonemizer is needed.
  Voices are `.onnx` + `.json` pairs fetched from Hugging Face via the
  `piper.download` module.

- **`say` fallback writes to a file, then routes through the same playback
  path.** `say` can only play to the default device, so the backend captures to
  PCM (`say -v <voice> -o <tmp> --data-format=LEI16@<rate>`), reads it back, and
  hands an `AudioClip` to the router — keeping both engines on one routing path.

- **Line editor: `prompt_toolkit` for the REPL.** Provides persistent history
  and arrow-key recall (R8) and clean colon-command parsing, which plain
  `input()` would not.

> External grounding: Piper API/version, macOS wheels, and the
> `synthesize()`/`AudioChunk` shape were verified against PyPI and the rhasspy
> Python-interface docs (see Sources). No local patterns exist — greenfield repo.

---

## High-Level Technical Design

Component and data flow — engines converge on `AudioClip`, one router reaches
BlackHole, the browser reads BlackHole as its mic:

```mermaid
flowchart LR
    user([typed line]) --> repl[REPL / cli.py]
    repl --> engine{active engine}
    engine -->|default| piper[Piper backend]
    engine -->|fallback| say[say backend]
    piper --> clip[AudioClip<br/>int16 PCM + rate]
    say --> clip
    clip --> router[audio.py<br/>device-addressed play]
    router --> bh[(BlackHole 2ch)]
    bh -. browser mic .-> bot[voicebot web-app]
    config[(config + voices)] -.-> engine
    config -.-> router
```

Send-utterance sequence (F1): REPL → active engine `synthesize(text, lang)` →
`AudioClip` → router `play(clip, device=BlackHole)` → control returns to prompt.
Errors at synth or play are caught in the REPL, reported, and the loop survives
(R10).

---

## Output Structure

```
tts-app/
├── pyproject.toml
├── README.md
├── tts_mic/
│   ├── __init__.py
│   ├── __main__.py          # `python -m tts_mic`
│   ├── cli.py               # REPL loop, command parsing (U7)
│   ├── config.py            # config load/save + defaults (U2)
│   ├── audio.py             # AudioClip + device-addressed playback (U3)
│   ├── doctor.py            # prerequisite checks + engine selection (U6)
│   └── engines/
│       ├── __init__.py
│       ├── base.py          # TTSEngine interface + AudioClip (U4)
│       ├── piper_engine.py  # Piper backend (U4)
│       └── say_engine.py    # macOS `say` backend (U5)
└── tests/
    ├── test_audio.py
    ├── test_config.py
    ├── test_piper_engine.py
    ├── test_say_engine.py
    ├── test_doctor.py
    └── test_cli.py
```

The tree is a scope declaration, not a constraint — the implementer may adjust
if a better layout emerges. Per-unit `**Files:**` are authoritative.

---

## Implementation Units

### U1. Project scaffold and dependencies

**Goal:** A pip-installable package with a console entry point and the test
harness in place.
**Requirements:** Enables all (R1–R11).
**Dependencies:** none.
**Files:** `pyproject.toml`, `tts_mic/__init__.py`, `tts_mic/__main__.py`,
`tests/__init__.py`, `tests/test_smoke.py`.
**Approach:** Define the package, console script `tts-mic = tts_mic.cli:main`,
and dependencies: `piper-tts>=1.4.2`, `sounddevice`, `soundfile`, `numpy`,
`prompt_toolkit`. Choose pytest as the test runner. `__main__.py` delegates to
`cli.main`.
**Test scenarios:**
- Happy path: `import tts_mic` succeeds and exposes `__version__`.
- `tts-mic --help` / `python -m tts_mic --help` exits 0 (wiring smoke).
`Test expectation: minimal` — scaffolding; one import/CLI smoke test only.

### U2. Configuration module

**Goal:** Central, overridable config for default output device, per-language
default voices, and the voices directory.
**Requirements:** R4, R6, R9.
**Dependencies:** U1.
**Files:** `tts_mic/config.py`, `tests/test_config.py`.
**Approach:** A dataclass-backed config with defaults (output device name match
`"BlackHole"`; voices dir under a user data path; per-language voice map for
`en` and `cs`; default engine `piper`). Load from a TOML/JSON file if present
and merge over defaults; expose a save for session changes (e.g. device, lang).
**Patterns to follow:** stdlib `tomllib` (3.11+) for reading; no third-party
config framework.
**Test scenarios:**
- Happy path: with no config file, defaults load (device `"BlackHole"`, engine
  `piper`, `en`+`cs` voice keys present).
- A partial config file overrides only its keys; untouched keys keep defaults.
- Voices directory resolves to an absolute path and is created on save if
  absent.
- Round-trip: save then load returns the same effective config.

### U3. Audio output and BlackHole routing

**Goal:** Play an `AudioClip` to a named output device without changing the
system default output.
**Requirements:** R2, R5, R6.
**Dependencies:** U1.
**Files:** `tts_mic/audio.py`, `tests/test_audio.py`.
**Approach:** Define `AudioClip(samples: np.ndarray[int16], sample_rate: int)`.
`resolve_device(name)` searches `sounddevice` output devices for a
case-insensitive substring match, returning the device index (raising a clear
error if none). `play(clip, device)` calls `sounddevice.play(..., device=...)`
and blocks until done — never touching `sounddevice.default.device`.
**Patterns to follow:** `sounddevice.query_devices()` for enumeration; pass
`device=` per call (do not set the global default).
**Test scenarios:**
- Happy path: `play` invokes the backend with the resolved device index and the
  clip's sample rate (backend mocked).
- Edge: `resolve_device("blackhole")` matches `"BlackHole 2ch"`
  case-insensitively and by substring.
- Error: `resolve_device` on a name absent from the device list raises a clear
  "device not found" error listing available output devices.
- Covers AE2. Integration: `play` is called without ever assigning
  `sounddevice.default.device` (assert the default is untouched before/after).

### U4. Engine interface and Piper backend

**Goal:** A pluggable engine interface plus the default local-neural backend.
**Requirements:** R1, R3, R4.
**Dependencies:** U1, U2, U3.
**Files:** `tts_mic/engines/base.py`, `tts_mic/engines/piper_engine.py`,
`tts_mic/engines/__init__.py`, `tests/test_piper_engine.py`.
**Approach:** `base.py` defines `TTSEngine` (ABC/Protocol) with
`synthesize(text: str, language: str) -> AudioClip`. `piper_engine.py` lazily
loads a `PiperVoice` per language from the config voice map, runs streaming
`synthesize()`, concatenates `AudioChunk` int16 audio into one `AudioClip`
carrying the chunk `sample_rate`. Unknown language → clear error.
**Technical design (directional, not spec):**
```
voices: dict[lang, PiperVoice]   # loaded on first use
synthesize(text, lang):
    voice = load_or_get(lang)              # KeyError -> friendly error
    chunks = list(voice.synthesize(text))  # AudioChunk stream
    samples = concat(int16 of each chunk)
    return AudioClip(samples, chunks[0].sample_rate)
```
**Test scenarios:**
- Happy path: with a stubbed `PiperVoice` yielding two `AudioChunk`s,
  `synthesize` returns one int16 `AudioClip` whose sample rate equals the chunk
  rate and whose length equals the summed chunk lengths.
- Covers AE1. `synthesize(text, "cs")` selects the Czech voice entry from the
  config map (assert the `cs` voice path was loaded, not `en`).
- Error: a language with no configured voice raises a clear unsupported-language
  error naming the missing language.
- Edge: empty input string returns an empty (or near-empty) clip without raising.

### U5. macOS `say` fallback backend

**Goal:** A zero-download backend implementing the same interface via `say`.
**Requirements:** R3, R4.
**Dependencies:** U1, U3, U4.
**Files:** `tts_mic/engines/say_engine.py`, `tests/test_say_engine.py`.
**Approach:** Implement `TTSEngine`. Map language→voice (`cs`→`Zuzana`,
`en`→a default English voice). Run `say -v <voice> -o <tmpfile>
--data-format=LEI16@<rate> <text>`, read the PCM/AIFF back with `soundfile`,
return an `AudioClip`. Clean up the temp file.
**Execution note:** verify the exact `--data-format` token and the readable
container against a real `say` invocation early — it's the one
environment-coupled detail.
**Test scenarios:**
- Happy path: given a fixture PCM file as `say` output, the backend returns an
  int16 `AudioClip` at the requested sample rate (subprocess mocked).
- Covers AE1. Language mapping: `synthesize(text, "cs")` invokes `say` with
  `-v Zuzana`.
- Error: when the `say` binary is unavailable, a clear "say unavailable" error
  is raised (not a raw `FileNotFoundError`).
- Edge: the temp file is removed after synthesis, including on the error path.

### U6. Prerequisite check ("doctor") and engine selection

**Goal:** Detect BlackHole and Piper voices on demand and choose a working
engine, with actionable guidance for anything missing.
**Requirements:** R11, R4.
**Dependencies:** U2, U3, U4.
**Files:** `tts_mic/doctor.py`, `tests/test_doctor.py`.
**Approach:** `check()` reports: BlackHole present among output devices (reuse
U3 `resolve_device`); each configured voice file exists. `select_engine()`
returns Piper if its voices are present, else `say`, emitting a one-line note on
fallback. Messages include the exact fix (`brew install blackhole-2ch`, the
voice-download command).
**Test scenarios:**
- Happy path: all prerequisites present → `check` reports OK and `select_engine`
  returns the Piper engine.
- Covers AE3. Piper voices absent → `select_engine` returns the `say` engine and
  the report includes the voice-download instruction.
- BlackHole absent → report flags it with the `brew install blackhole-2ch` fix
  and does not raise.
- Integration: `check` consults the live `sounddevice` device list (mocked) to
  decide BlackHole presence, not a hardcoded assumption.

### U7. Interactive terminal loop

**Goal:** The REPL that ties config, engine, and audio together with history and
in-session commands.
**Requirements:** R1, R7, R8, R9, R10.
**Dependencies:** U2, U3, U4, U5, U6.
**Files:** `tts_mic/cli.py`, `tests/test_cli.py`.
**Approach:** `main()` loads config, runs `doctor.select_engine`, resolves the
device, then runs a `prompt_toolkit` session with persistent history. A plain
line → `engine.synthesize(line, lang)` → `audio.play(clip, device)`. Colon
commands: `:lang <code>`, `:voice <name>`, `:device <name>`, `:check`, `:help`,
`:quit`. Synthesis/playback exceptions are caught per-iteration, printed, and
the loop continues.
**Technical design (directional, not spec):**
```
parse(line):
    if line.startswith(":"): dispatch command
    else: speak(line)
speak(line):
    try: play(engine.synthesize(line, state.lang), device)
    except Exception as e: print_error(e)   # loop survives (R10)
```
**Test scenarios:**
- Happy path: a plain line calls `engine.synthesize` then `audio.play` once with
  the active language (both mocked).
- Covers AE4. A synthesis exception is caught, an error is printed, and the next
  line still triggers `synthesize`/`play` (loop survives).
- `:lang cs` updates session state so the subsequent line synthesizes with `cs`.
- `:quit` exits the loop cleanly; `:help` lists commands without exiting.
- Edge: an unknown `:command` prints an error and continues.

### U8. Documentation and setup guide

**Goal:** A README that gets a new machine from zero to speaking into the bot.
**Requirements:** R11 (supporting).
**Dependencies:** U7.
**Files:** `README.md`.
**Approach:** Cover install (`brew install blackhole-2ch`, `pip install .`,
voice download command), usage and commands, the **browser step** (select
BlackHole as the mic in the OS or the site's device picker), and
troubleshooting (no BlackHole device, no voices → `say` fallback, no audio
reaching the bot). Note v1 is silent to the user and point to a Multi-Output
Device if they want to monitor.
**Test expectation: none** — documentation only.

---

## Scope Boundaries

**In scope:** the eight units above — turn-by-turn typed utterances → audible
EN/CS speech → BlackHole, terminal tool, Piper + `say` engines.

**Non-goals (from origin):** real-time speak-as-you-type / barge-in; scripted
conversation replay; cloud/network engines; self-monitoring playback; any GUI.

### Deferred to Follow-Up Work

- Scripted-conversation runner (sequence of utterances with pauses) — slots onto
  the same engine + router with no interface change.
- A network engine backend (`edge-tts`) for nicer Czech — drop-in behind
  `TTSEngine`.
- Auto-download of Piper voices on first run (v1 prints the command instead).

---

## Risks & Dependencies

- **`say` PCM container/format token** (`--data-format=LEI16@<rate>`, readable
  by `soundfile`) is the one environment-coupled detail — U5 verifies it
  against a real invocation early.
- **BlackHole channel variant** (2ch vs 16ch) affects the name match; default to
  `2ch` and match by substring `"BlackHole"`.
- **External prerequisites** (BlackHole install, Piper voice download, browser
  mic selection) are user actions the tool guides but cannot perform (origin
  assumptions).

---

## Sources & Research

- Piper Python package, version, macOS wheels —
  [piper-tts · PyPI](https://pypi.org/project/piper-tts/)
- `PiperVoice.load()` / streaming `synthesize()` / `AudioChunk` shape /
  `download` module —
  [rhasspy/piper Python Interface](https://deepwiki.com/rhasspy/piper/5-python-interface)
- Czech + English voice availability (MIT) —
  [rhasspy/piper-voices](https://hf.co/rhasspy/piper-voices)
- BlackHole virtual audio driver — [existential.audio/blackhole](https://existential.audio/blackhole/)
