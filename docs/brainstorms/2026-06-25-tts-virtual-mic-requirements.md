---
date: 2026-06-25
topic: tts-virtual-mic
---

# TTS Virtual Microphone — Requirements

## Summary

A macOS terminal tool for testing a voicebot web-app by typing instead of
talking. You type an utterance, press Enter, and the tool speaks that one line
into a virtual microphone the browser can select as its mic input. It handles
English and Czech via a pluggable TTS engine, defaulting to a local neural model
(Piper) with macOS `say` as a zero-setup fallback.

---

## Problem Frame

The user is developing a voicebot web-app and needs to exercise its audio input
repeatedly without speaking aloud in an office. Talking to test is slow, not
repeatable, and impractical in a shared space. The missing capability is a way
to turn typed text into microphone audio the browser hears as if spoken — so
test utterances can be authored, fired, and re-fired silently. Quality only
needs to be clearly audible/intelligible; naturalness is not a goal.

---

## Key Decisions

- **Virtual mic via BlackHole, not a custom driver.** A browser can only pick
  from real CoreAudio input devices, so something must expose a virtual input.
  The tool plays synthesized audio into [BlackHole](https://existential.audio/blackhole/)
  (free, open-source, `brew install blackhole-2ch`); the browser selects
  BlackHole as its microphone. This avoids building/signing a custom CoreAudio
  driver.

- **Terminal tool, not a web UI or native app.** Leanest build, fits the
  turn-by-turn "type a line, speak it" model, and extends naturally to scripted
  runs later. A browser-based UI was rejected because browsers cannot reliably
  target a specific audio *output* device, which the routing step requires.

- **Local neural TTS (Piper) as default engine.** Piper is MIT-licensed, runs
  on CPU faster than real-time, has dedicated Czech (`cs`) and English (`en`)
  voices, and is clearly more natural than `say`. macOS `say` (Czech "Zuzana")
  is the no-download fallback. The engine is pluggable so a network engine
  (e.g. `edge-tts`) or cloud TTS can be added later behind the same interface.

- **Play to BlackHole without changing the system default output.** Routing
  targets the BlackHole device directly (device-addressed playback), so the
  user's normal speakers/headphones output is untouched.

---

## Requirements

### Core TTS and playback

- R1. The tool accepts a line of text and synthesizes it to audio on demand
  (one utterance per submission).
- R2. Synthesized audio is played into a virtual input device (BlackHole) so a
  browser selecting that device as its microphone receives the speech.
- R3. Both English and Czech text are supported and pronounced with a
  language-appropriate voice.
- R4. The TTS engine is pluggable behind a single interface, with at least two
  backends: Piper (local neural, default) and macOS `say` (fallback).

### Virtual-mic routing

- R5. Audio is routed to the BlackHole output device specifically, without
  changing the macOS system default output device.
- R6. The target output device is configurable (selectable by name/index), so
  the user can pick "BlackHole 2ch" or another virtual device.

### Terminal interaction

- R7. The tool runs an interactive loop: type a line, press Enter, it speaks;
  ready for the next line immediately.
- R8. Recently sent utterances are recallable so a line can be re-fired without
  retyping (e.g. command history / arrow-key recall).
- R9. The active language/voice can be switched during a session.
- R10. Synthesis or playback errors are reported clearly and leave the session
  alive (the loop continues).

### Setup and first run

- R11. On first run (or via a check command) the tool detects whether BlackHole
  and the required Piper voices are present, and tells the user how to install
  what's missing rather than failing opaquely.

---

## Key Flows

- F1. **Send an utterance.** **Trigger:** user types a line and presses Enter.
  The active engine synthesizes audio; the tool plays it into the BlackHole
  device; the voicebot (browser mic = BlackHole) receives it. Control returns
  to the prompt for the next line.

- F2. **First-run setup.** **Trigger:** tool launched without prerequisites.
  The tool checks for BlackHole and at least one Czech and one English Piper
  voice; for anything missing it prints the exact install/download step and
  continues in a degraded-but-usable state where possible (e.g. falls back to
  `say` if Piper voices are absent).

- F3. **Switch language/voice.** **Trigger:** user issues a switch command
  (e.g. `:lang cs`). Subsequent utterances use the selected voice until changed
  again.

---

## Acceptance Examples

- AE1. **Covers R3, F1.** Typing a Czech sentence with the language set to
  Czech plays audibly Czech-pronounced speech (Czech voice), not English
  phonetics applied to Czech text.
- AE2. **Covers R5.** While the tool plays into BlackHole, the user's system
  default output device is unchanged (verifiable in Sound settings before and
  after).
- AE3. **Covers R4, F2.** With Piper voices absent, the tool still speaks via
  the `say` fallback and prints how to install Piper voices — it does not crash.
- AE4. **Covers R10.** An engine/playback failure on one utterance prints a
  clear error and returns to the prompt; the next utterance works.

---

## Scope Boundaries

**In scope:** turn-by-turn typed utterances → audible English/Czech speech →
BlackHole virtual mic, as a macOS terminal tool with a pluggable engine.

### Deferred for later

- Real-time "speak as I type" and barge-in / interruption mid-utterance.
- Scripted multi-utterance conversation replay (pre-written sequences with
  pauses) — a natural extension of the same engine layer.
- Cloud / network engines (`edge-tts`, Azure, ElevenLabs) — the interface
  should accommodate them, but no backend beyond Piper + `say` ships now.
- Self-hearing / monitoring the playback (a Multi-Output Device so the user
  also hears what's sent) — assumed silent-to-user is fine for v1.
- Any GUI (web or native).

---

## Dependencies / Assumptions

- **BlackHole** is installed by the user (`brew install blackhole-2ch`). The
  tool guides this but does not install it automatically.
- The **browser must be told to use BlackHole as its microphone** (OS input
  selection or the site's device picker). The tool feeds the device; it cannot
  force a website's mic selection.
- **Piper** (`piper-tts`, ≥1.4.2, macOS wheels) plus at least one Czech and one
  English voice (`.onnx` + `.json`, downloaded from Hugging Face). Resource use
  is light: ~200–350 MB RAM while loaded, CPU only in sub-second bursts per
  utterance, no GPU.
- macOS with `say` available as the fallback engine.
- v1 is silent to the user (audio goes to the bot, not the speakers) — accepted.

---

## Outstanding Questions

### Deferred to Planning

- Exact Piper Czech/English voice choices and quality tiers (low/medium) to
  ship as defaults — pick during implementation by listening.
- Whether the interactive loop uses plain `input()` or a richer line editor
  (e.g. `prompt_toolkit`) for history/editing — a UX-depth call settled in the
  plan.
- BlackHole channel variant default (2ch vs 16ch) and how the device is matched
  by name vs index.
