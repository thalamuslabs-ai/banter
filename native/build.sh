#!/bin/sh
# Builds the audio helper. Needs the Command Line Tools (xcode-select --install), not Xcode.
set -eu
cd "$(dirname "$0")/banter-audio"
out=../../src/banter/bin
mkdir -p "$out"
swiftc -O -swift-version 5 -target arm64-apple-macos14.0 ./*.swift \
    -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker Info.plist \
    -o "$out/banter-audio"
codesign --force --sign - "$out/banter-audio"
