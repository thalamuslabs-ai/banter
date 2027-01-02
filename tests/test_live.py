import re
from dataclasses import replace
from itertools import chain, repeat

import numpy as np
import pytest

from banter.helper import HelperError
from banter.live import converse
from fakes import FakeBackend, FakeHelper, FakeKeys, TimedHelper


def talk(helper, on_step=None, **options):
    """Run a conversation and return its result, the frames and the notices."""
    backend = FakeBackend(on_step)
    frames, notices = [], []
    result = converse(
        backend.session(None, "", 0), backend, helper, lambda *frame: frames.append(frame), notices.append, **options
    )
    return result, frames, notices


def test_each_mic_frame_gives_one_reply_frame():
    helper = FakeHelper(blocks=3)
    result, frames, _ = talk(helper)
    lead_in, first, *replies = helper.played
    np.testing.assert_array_equal(lead_in, np.zeros(3))  # 80 ms, rounded to samples
    np.testing.assert_array_equal(first, np.full(4, 0.5))
    np.testing.assert_array_equal(np.stack(replies), [[0] * 4, [1] * 4, [2] * 4])
    assert [frame.text for _, frame, _ in frames] == ["hi", " 1", " 2", " 3"]
    assert [list(user) for user, _, _ in frames] == [[], [0] * 4, [1] * 4, [2] * 4]
    assert result.timings.report()["frames"] == 3  # frame 0 includes the prompt and is left out


def test_mic_blocks_need_not_match_the_frame_size():
    helper = FakeHelper(blocks=4, block_size=3)  # 12 samples: 3 frames
    _, frames, _ = talk(helper)
    assert [list(user) for user, _, _ in frames[1:]] == [[0, 0, 0, 1], [1, 1, 2, 2], [2, 3, 3, 3]]


def test_helper_starts_after_the_prompt_and_stops():
    helper = FakeHelper()
    backend = FakeBackend()
    session = backend.session(None, "", 0)
    start = session.start
    session.start = lambda: helper.log.append("prompt") or start()
    converse(session, backend, helper, lambda *_: None, lambda _: None)
    assert helper.log == ["prompt", "start", "stop"]


def test_old_mic_audio_is_dropped_after_a_stall():
    helper = FakeHelper(blocks=40, status=lambda i: (0.0, 0.0 if i == 0 else 3500.0))
    stalls = iter([35])
    result, frames, notices = talk(helper, on_step=lambda: helper.arrive(next(stalls, 0)))
    # Block 0 was used, then 35 arrived at once: only the newest, block 35, is used.
    assert [user[0] for user, _, _ in frames[1:]] == [0, 35, 36, 37, 38, 39]
    assert result.dropped_mic_ms == 3400
    assert len(notices) == 1 and "3.4 s" in notices[0]  # and no second notice about the late reply


def test_short_backlog_is_kept():
    helper = FakeHelper(blocks=11)
    stalls = iter([10])
    result, frames, notices = talk(helper, on_step=lambda: helper.arrive(next(stalls, 0)))
    assert len(frames) == 12 and result.dropped_mic_ms == 0 and notices == []


def test_late_reply_is_reported():
    # Frames are 100 ms. Replies are late at frames 5, 50 and 120.
    def status(i):
        return 90.0 + (i >= 5) * 30, (i >= 5) * 30.0 + (i >= 50) * 7 + (i >= 120) * 5

    result, _, notices = talk(FakeHelper(blocks=130, status=status))
    assert result.underrun_ms == 42 and result.early_underrun_ms == 30 and result.delay_ms == 120
    assert len(notices) == 2  # the one at frame 50 comes less than 10 s after the first
    assert "30 ms late" in notices[0] and "120 ms" in notices[0]
    assert "7 ms late" in notices[1]


def test_long_queue_is_shortened_in_silence():
    helper = FakeHelper(blocks=2, status=lambda i: (500.0, 0.0))
    talk(helper)
    assert len(helper.played) == 3  # block 0 is silent and dropped, block 1 is loud and kept


def test_stops_at_the_time_limit():
    helper = FakeHelper(blocks=100)
    result, frames, _ = talk(helper, max_seconds=1)
    assert result.stopped_by == "limit" and len(frames) == 11 and helper.log[-1] == "stop"


def test_ctrl_c_ends_normally():
    result, _, _ = talk(FakeHelper(blocks=2))
    assert result.stopped_by == "user"


def test_helper_failure_is_not_hidden():
    helper = FakeHelper(blocks=2)

    def fail():
        raise HelperError("gone")

    with pytest.raises(HelperError, match="gone"):
        talk(helper, on_step=fail)
    assert helper.log[-1] == "stop"


def test_device_and_power_changes_are_shown():
    def power(low, thermal):
        return {"event": "power", "low_power": low, "thermal": thermal}

    changes = iter(
        [
            {"event": "ready", "input": "Mic", "output": "Speakers"},
            power(False, "fair"),
            power(True, "fair"),
            power(True, "serious"),
            {"event": "route_changed", "input": "AirPods", "output": "AirPods"},
        ]
    )
    helper = FakeHelper(blocks=8)
    _, _, notices = talk(helper, on_step=lambda: helper.new_events.extend([e] if (e := next(changes, None)) else []))
    assert len(notices) == 3
    assert "Low Power Mode" in notices[0] and "hot" in notices[1] and "AirPods" in notices[2]


def talk_with_times(step_times, seconds):
    """Talk on a simulated clock, where the next step takes ``next(step_times)`` ms."""
    helper = TimedHelper()
    result, frames, notices = talk(helper, on_step=lambda: helper.pass_time(next(step_times)), max_seconds=seconds)
    shown = [delay for _, _, delay in frames[1:]]
    return result, shown, helper.delays[2:], notices  # without the lead-in and frame 0


def test_a_stall_of_a_few_seconds_leaves_no_long_delay():
    steps = chain([50] * 10, [2500], repeat(50))
    result, _, delays, notices = talk_with_times(steps, seconds=20)
    assert delays[-1] < 500
    assert result.dropped_mic_ms > 2000
    assert len(notices) == 1 and "skipped" in notices[0]


def test_shown_delay_includes_unheard_mic_audio():
    # 125 ms of work for each 100 ms of audio.
    result, shown, delays, _ = talk_with_times(repeat(125), seconds=20)
    assert max(delays) > 500
    # With nothing queued, the reply also waits for its own 125 ms of work, which is not known yet.
    np.testing.assert_allclose(shown, delays, atol=125)
    assert abs(result.delay_ms - delays[-1]) <= 125


def test_late_notice_waits_until_the_backlog_is_answered():
    steps = chain([50] * 10, [900], repeat(50))
    _, _, delays, notices = talk_with_times(steps, seconds=20)
    assert len(notices) == 1
    shown = float(re.search(r"delay is now (\d+) ms", notices[0])[1])
    assert abs(shown - delays[-1]) <= 100


def test_a_mac_that_keeps_falling_behind_gets_advice():
    _, _, _, notices = talk_with_times(repeat(125), seconds=30)
    skipped = [notice for notice in notices if "skipped" in notice]
    assert "--bits 8" not in skipped[0] and "--bits 8" in skipped[1]


def test_r_starts_fresh_without_stopping_the_conversation():
    helper = FakeHelper(blocks=5)
    result, frames, notices = talk(helper, keys=FakeKeys(2))
    assert [frame.text for _, frame, _ in frames] == ["hi", " 1", " 2", "new", " 4", " 5"]
    np.testing.assert_array_equal(helper.played[4], np.full(4, 0.25))  # after the lead-in, frame 0 and two replies
    assert notices == ["started fresh: it no longer knows what you said before"]
    assert result.timings.report()["frames"] == 4  # like frame 0, a fresh start is not a normal frame


def test_a_slow_fresh_start_gives_no_warning():
    helper = FakeHelper(blocks=40)
    keys = FakeKeys(0)
    pressed = keys.pressed
    keys.pressed = lambda key: pressed(key) and (helper.arrive(15) or True)
    result, _, notices = talk(helper, keys=keys)
    assert result.dropped_mic_ms > 0 and len(notices) == 1


@pytest.mark.parametrize("keys, hint", [(FakeKeys(), ": press R to start fresh"), (None, "")])
def test_problems_are_reported_and_never_start_fresh(keys, hint):
    helper, backend, notices = FakeHelper(blocks=3), FakeBackend(), []
    session = backend.session(None, "", 0)
    step = session.step
    session.step = lambda user: replace(step(user), notice="it is stuck")
    converse(session, backend, helper, lambda *_: None, notices.append, keys=keys)
    assert notices == [f"it is stuck{hint}"] * 3 and not any(isinstance(step, str) for step in session.steps)
