#!/usr/bin/env bash
# Generate the Xcode project, build + sign the app with xcodebuild, and stage it
# at dist/TtsMic.app (the location the engine launcher resolves from).
# For SwiftUI Previews / debugging, open TtsMic.xcodeproj in Xcode (run
# `xcodegen generate` first). Tests run via `swift test`.
set -euo pipefail
cd "$(dirname "$0")"

CONFIG="${1:-Release}"
APP="dist/TtsMic.app"

echo "==> xcodegen generate"
xcodegen generate

echo "==> xcodebuild ($CONFIG)"
xcodebuild -project TtsMic.xcodeproj -scheme TtsMic -configuration "$CONFIG" \
    -derivedDataPath .build-xcode build | tail -3

echo "==> stage $APP"
rm -rf "$APP"
mkdir -p dist
cp -R ".build-xcode/Build/Products/$CONFIG/TtsMic.app" "$APP"

echo "==> built $APP"
