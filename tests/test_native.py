"""The real audio helper without audio devices: what it plays comes back as the microphone."""

import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

import banter
from banter.helper import AudioHelper

ROOT = Path(__file__).parents[1]
HELPER = Path(banter.__file__).parent / "bin" / "banter-audio"
BLOCK = np.dtype([("queued", "<u4"), ("underrun", "<u4"), ("audio", "<f4", 480)])

pytestmark = pytest.mark.native


@pytest.fixture
def helper():
    process = subprocess.Popen(
        [HELPER, "--loopback"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    yield process
    process.kill()
    process.communicate()


def read_blocks(process, count):
    data = process.stdout.read(count * BLOCK.itemsize)
    assert len(data) == count * BLOCK.itemsize
    return np.frombuffer(data, BLOCK)


def play(process, audio):
    process.stdin.write(audio.astype("<f4").tobytes())
    process.stdin.flush()


def test_loopback_returns_what_was_played(helper):
    tone = 0.5 * np.sin(2 * np.pi * 440 * np.arange(24_000) / 24_000 + 0.1).astype(np.float32)
    play(helper, tone)
    heard = read_blocks(helper, 60)["audio"].reshape(-1)
    start = np.flatnonzero(heard)[0]
    np.testing.assert_array_equal(heard[start : start + len(tone)], tone)


def test_queue_and_underrun_counts(helper):
    assert read_blocks(helper, 5)["underrun"][-1] == 0  # nothing was played yet, so nothing is late
    play(helper, np.full(4800, 0.5, np.float32))
    blocks = read_blocks(helper, 30)
    assert blocks["queued"].max() > 0
    assert blocks["queued"][-1] == 0
    silent = int((blocks["audio"][np.flatnonzero(blocks["audio"][:, 0])[0] :] == 0).sum())
    assert blocks["underrun"][-1] == silent > 0


def test_exits_when_stdin_closes(helper):
    helper.stdin.close()
    started = time.monotonic()
    assert helper.wait(timeout=5) == 0
    assert time.monotonic() - started < 1
    helper.stdin = None


def test_python_side_drives_the_real_helper():
    tone = 0.5 * np.sin(2 * np.pi * 440 * np.arange(4800) / 24_000 + 0.1).astype(np.float32)
    with AudioHelper([str(HELPER), "--loopback"]) as audio_helper:
        audio_helper.play(tone)
        heard = np.concatenate([audio_helper.read().audio for _ in range(40)])
    start = np.flatnonzero(heard)[0]
    np.testing.assert_array_equal(heard[start : start + len(tone)], tone)


def test_restart_after_a_device_change(tmp_path):
    """Starting again must wait until the notification is handled, and be retried while a device settles."""
    sources = [ROOT / "native/banter-audio/Restarter.swift", ROOT / "tests/native/restarter_test.swift"]
    program = tmp_path / "restarter"
    subprocess.run(["swiftc", "-swift-version", "5", "-parse-as-library", *sources, "-o", program], check=True)
    result = subprocess.run([program], capture_output=True, text=True, timeout=30, check=True)
    assert result.stdout.splitlines() == [
        "later: returned attempt done",
        "once: attempt done",
        "retries: attempt attempt attempt ok",
        "gives-up: attempt failed",
        "again: attempt done attempt done",
    ]
