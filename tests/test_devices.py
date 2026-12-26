"""The real audio helper with this Mac's microphone and speakers. Plays nothing and saves nothing.

``--no-voice-processing`` is not tested: only scripts/echo_check.py uses it, and it sometimes fails to start.
"""

import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

import banter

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
