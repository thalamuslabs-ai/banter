import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from banter import helper as helper_module
from banter.helper import AudioHelper, HelperError

FAKE = [sys.executable, str(Path(__file__).parent / "fake_helper.py")]


def wait_until(condition, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


def test_reads_blocks_with_counts():
    with AudioHelper(FAKE) as helper:
        block = helper.read()
    assert (block.queued_ms, block.underrun_ms) == (100.0, 10.0)
    assert block.audio.dtype == np.float32
    np.testing.assert_array_equal(block.audio, np.full(480, 0.25, np.float32))


def test_play_sends_float32():
    audio = np.linspace(-1, 1, 960)  # float64 on purpose
    with AudioHelper(FAKE) as helper:
        helper.read()
        helper.play(audio)
        heard = np.concatenate([helper.read().audio, helper.read().audio])
    np.testing.assert_array_equal(heard, audio.astype(np.float32))


def test_pending_counts_unread_microphone_audio():
    with AudioHelper(FAKE) as helper:
        assert helper.pending_ms() == 20
        helper.play(np.zeros(4800, np.float32))
        wait_until(lambda: helper.pending_ms() == 220)
        helper.read()
        assert helper.pending_ms() == 200


def test_events_are_returned_once_and_other_lines_ignored():
    with AudioHelper(FAKE) as helper:
        found = []
        wait_until(lambda: found.extend(helper.events()) or found)
        assert [event["event"] for event in found] == ["ready"]
        assert helper.events() == []


def test_leaving_stops_the_process():
    with AudioHelper(FAKE) as helper:
        found = []
        wait_until(lambda: found.extend(helper.events()) or found)
        os.kill(found[0]["pid"], 0)  # alive
    with pytest.raises(ProcessLookupError):
        os.kill(found[0]["pid"], 0)


def test_check_accepts_a_working_microphone():
    AudioHelper(FAKE).check()


def test_denied_microphone_names_the_settings_page():
    with pytest.raises(HelperError, match="System Settings > Privacy & Security > Microphone"):
        AudioHelper([*FAKE, "--deny"]).check()


def test_missing_binary_says_how_to_build(monkeypatch, tmp_path):
    monkeypatch.setattr(helper_module, "BINARY", tmp_path / "banter-audio")
    with pytest.raises(HelperError, match="native/build.sh"):
        AudioHelper().check()


def test_failure_to_start_is_explained():
    with pytest.raises(HelperError, match="no luck"):
        with AudioHelper([*FAKE, "--broken"]):
            pass


def test_crash_raises_instead_of_hanging():
    with AudioHelper([*FAKE, "--crash"]) as helper:
        helper.read()  # sent before the crash
        started = time.monotonic()
        with pytest.raises(HelperError, match="stopped unexpectedly"):
            helper.read()
        assert time.monotonic() - started < 1
        with pytest.raises(HelperError, match="stopped unexpectedly"):
            for _ in range(100):
                helper.play(np.zeros(480, np.float32))


def test_silent_helper_times_out():
    with AudioHelper(FAKE) as helper:
        helper.read()
        with pytest.raises(HelperError, match="no audio"):
            helper.read(timeout=0.1)


def test_queued_ms_is_from_the_newest_block():
    with AudioHelper(FAKE) as helper:
        assert helper.queued_ms() == 100
        helper.play(np.zeros(480, np.float32))
        wait_until(lambda: helper.pending_ms() == 40)
        assert helper.queued_ms() == 0
