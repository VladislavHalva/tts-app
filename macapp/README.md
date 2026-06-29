# tts-mic — native macOS app

A native SwiftUI Liquid Glass menu-bar bar that drives the Python `tts-mic`
engine as a headless helper over stdio. The engine (Piper/`say`, BlackHole
routing, prerequisite checks) is unchanged — this is just the UI.

## Build & run

```bash
./build_app.sh              # xcodegen generate -> xcodebuild -> dist/TtsMic.app
open dist/TtsMic.app        # 🎙 menu-bar icon + a floating glass bar
```

The app launches the engine via this repo's `.venv` (`python -m
tts_mic.engine_server`), so `uv sync` must have been run at the repo root.

## Develop in Xcode (Previews, debugging)

```bash
xcodegen generate          # (re)create TtsMic.xcodeproj from project.yml
open TtsMic.xcodeproj
```

- `BarView.swift` carries a `#Preview` for fast UI iteration in the canvas.
- To **debug the running app** in Xcode, the engine launcher can't infer the
  repo from DerivedData — set `TTSMIC_REPO=<repo path>` in the scheme's Run
  environment so the helper launches.

`project.yml` is the source of truth; `TtsMic.xcodeproj` is generated and
gitignored.

## Tests

```bash
swift test                 # EngineClient framing/encode/decode (XCTest)
```

## Distributable (notarization) — deferred

The app is ad-hoc signed for local use. For a notarized `.app`:

1. In `project.yml`, set `CODE_SIGN_IDENTITY` to your *Developer ID Application*
   certificate and `ENABLE_HARDENED_RUNTIME: YES`, then `xcodegen generate`.
2. `xcodebuild archive` → `xcodebuild -exportArchive`.
3. `xcrun notarytool submit … --wait` then `xcrun stapler staple`.

This needs an Apple Developer account + `notarytool` credentials, so it's gated
on that and not wired up yet.
