#!/bin/sh
# Packs a wheel with the exact dependencies we tested, for the Homebrew formula.
# Usage: scripts/homebrew_bundle.sh WHEEL OUTPUT_FOLDER
set -eu
wheel=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
mkdir -p "$2"
out=$(cd "$2" && pwd)
cd "$(dirname "$0")/.."
version=$(basename "$wheel" | cut -d- -f2)
name=banter-$version-homebrew
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/$name"
cp "$wheel" "$work/$name/"
uv export --quiet --locked --no-dev --no-emit-project --format requirements-txt --output-file "$work/$name/requirements.txt"
tar -czf "$out/$name.tar.gz" -C "$work" "$name"
echo "ok: $out/$name.tar.gz"
