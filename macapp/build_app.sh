#!/usr/bin/env bash
# Build the SwiftUI app with SPM and assemble a runnable, ad-hoc-signed .app
# bundle (no Xcode). Personal/local use only — not for distribution.
set -euo pipefail
cd "$(dirname "$0")"

CONFIG="${1:-release}"
APP="dist/TtsMic.app"

echo "==> swift build ($CONFIG)"
swift build -c "$CONFIG"

BIN="$(swift build -c "$CONFIG" --show-bin-path)/TtsMic"

echo "==> assembling $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/TtsMic"
cp "Resources/Info.plist" "$APP/Contents/Info.plist"

echo "==> ad-hoc codesign"
codesign --force --deep --sign - "$APP"

echo "==> built $APP"
