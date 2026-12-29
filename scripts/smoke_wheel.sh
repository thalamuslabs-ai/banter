#!/bin/sh
# Installs a wheel the way a user does, in a temporary place, and checks that it can start.
# Usage: scripts/smoke_wheel.sh WHEEL [PYTHON]
set -eu
wheel=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
python=${2:-3.12}
checks=$(cd "$(dirname "$0")/.." && pwd)/tests/test_dependencies.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export UV_TOOL_DIR="$work/tools" UV_TOOL_BIN_DIR="$work/bin"
cd /  # so nothing is picked up from the code folder

# Like a user's install, this ignores uv.lock and takes the newest dependencies allowed.
uv tool install --quiet --no-config --python "$python" "$wheel"
"$work/bin/banter" --version
installed="$work/tools/banter-voice"
# haru_mlx loads most of its dependencies late, so name what it uses and run our dependency tests.
"$installed/bin/python" - "$checks" <<'PYTHON'
import runpy
import sys

import haru_mlx, mlx.core, soundfile
from huggingface_hub import hf_hub_download, snapshot_download
from scipy.signal import resample_poly

tests = [test for name, test in runpy.run_path(sys.argv[1]).items() if name.startswith("test_")]
assert tests, "no dependency tests found"
for test in tests:
    test()
PYTHON
helper=$(find "$installed" -path '*/banter/bin/banter-audio')
test -x "$helper"
codesign --verify --strict "$helper"
echo "ok: $(basename "$wheel") on Python $python"
