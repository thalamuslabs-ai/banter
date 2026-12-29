"""The real audio helper with this Mac's microphone and speakers. Plays nothing and saves nothing.

One test changes the microphone's sample rate for a few seconds, then puts it back.

``--no-voice-processing`` is not tested: only scripts/echo_check.py uses it, and it sometimes fails to start.
"""

import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

import banter
from banter.helper import AudioHelper

HELPER = Path(banter.__file__).parent / "bin" / "banter-audio"
BLOCK = np.dtype([("queued", "<u4"), ("underrun", "<u4"), ("audio", "<f4", 480)])

pytestmark = pytest.mark.devices


def test_microphone_streams_in_real_time():
    process = subprocess.Popen([HELPER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        process.stdout.read(50 * BLOCK.itemsize)  # let the devices settle
        started = time.monotonic()
        data = process.stdout.read(100 * BLOCK.itemsize)  # 2 s
        seconds = time.monotonic() - started
    finally:
        process.kill()
        _, messages = process.communicate()
    assert len(data) == 100 * BLOCK.itemsize, messages.decode()
    assert 1.8 < seconds < 2.2
    assert np.any(np.frombuffer(data, BLOCK)["audio"])


def test_microphone_carries_on_after_a_device_change(tmp_path):
    """Another sample rate stops the engine, as connecting headphones does."""
    program = tmp_path / "sample_rate"
    subprocess.run(["swiftc", Path(__file__).parent / "native/sample_rate.swift", "-o", program], check=True)

    def sample_rate(*new):
        return subprocess.run([program, *new], capture_output=True, text=True, check=True).stdout.strip()

    original = sample_rate()
    try:
        with AudioHelper() as helper:
            for rate in ("44100" if original == "48000.0" else "48000", original):
                sample_rate(rate)
                changed = False
                for _ in range(150):  # 3 s of audio
                    helper.read()
                    changed = changed or any(event["event"] == "route_changed" for event in helper.events())
                assert changed
    finally:
        sample_rate(original)
    assert sample_rate() == original
