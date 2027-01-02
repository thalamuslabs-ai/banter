"""The wheel that users install. It must bring the audio helper, since they cannot build it."""

import os
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).parents[1]

pytestmark = pytest.mark.native


def build(project, out):
    return subprocess.run(["uv", "build", "--wheel", "--out-dir", out, project], capture_output=True, text=True)


def test_wheel_contains_the_helper_and_the_voice(tmp_path):
    result = build(ROOT, tmp_path)
    assert result.returncode == 0, result.stderr
    [wheel] = tmp_path.glob("*.whl")
    assert wheel.name.startswith("banter_voice-") and wheel.name.endswith("-py3-none-macosx_14_0_arm64.whl")
    info = ZipFile(wheel).getinfo("banter/bin/banter-audio")
    assert info.external_attr >> 16 & 0o111
    assert ZipFile(wheel).getinfo("banter/assets/voice_en.wav").file_size > 0


@pytest.fixture
def project(tmp_path):
    """A copy of what the build needs, with the helper."""
    copy = tmp_path / "project"
    for name in ("src", "native"):
        shutil.copytree(ROOT / name, copy / name)
    for name in ("pyproject.toml", "hatch_build.py", "README.md", ".gitignore"):
        if (ROOT / name).exists():
            shutil.copy(ROOT / name, copy)
    return copy


def test_build_fails_without_the_helper(project, tmp_path):
    shutil.rmtree(project / "src/banter/bin")
    result = build(project, tmp_path / "out")
    assert result.returncode != 0
    assert "run native/build.sh first" in result.stderr


def test_build_fails_with_a_helper_that_cannot_run(project, tmp_path):
    (project / "src/banter/bin/banter-audio").chmod(0o644)
    result = build(project, tmp_path / "out")
    assert result.returncode != 0
    assert "run native/build.sh first" in result.stderr


def test_build_fails_with_a_helper_older_than_its_source(project, tmp_path):
    built = (project / "src/banter/bin/banter-audio").stat().st_mtime
    os.utime(project / "native/banter-audio/main.swift", (built + 1, built + 1))
    result = build(project, tmp_path / "out")
    assert result.returncode != 0
    assert "older than its source: run native/build.sh again" in result.stderr
