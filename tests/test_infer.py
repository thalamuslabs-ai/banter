import numpy as np
import pytest

from banter.infer import run
from fakes import FakeBackend


def go(samples, realtime=False, backend=None, **clock):
    backend = backend or FakeBackend()
    session = backend.session(None, "", 0)
    user = np.arange(1, samples + 1, dtype=np.float32)
    return session, run(session, backend, user, realtime, **clock)


def test_reply_has_one_frame_per_user_frame():
    session, result = go(12)
    assert [list(s) for s in session.steps] == [[1, 2, 3, 4], [5, 6, 7, 8]]
    assert list(result.reply) == [0.5] * 4 + [1, 2, 3, 4, 5, 6, 7, 8]
    assert "".join(f.text for f in result.frames) == "hi 1 2"


def test_short_input_is_padded():
    session, result = go(1)
    assert len(result.reply) == 4 and session.steps == []


def test_partial_last_frame_is_padded():
    _, result = go(9)
    assert len(result.reply) == 12


def test_first_frame_is_not_timed():
    _, result = go(12)
    assert result.timings.report()["frames"] == 2
    assert result.timings.report()["max_ms"] == 20.0


def test_realtime_waits_for_each_frame():
    now = [50.0]
    stepped = []
    backend = FakeBackend(on_step=lambda: stepped.append(now[0]))

    def sleep(seconds):
        assert seconds > 0
        now[0] += seconds

    go(16, realtime=True, backend=backend, clock=lambda: now[0], sleep=sleep)
    assert stepped == pytest.approx([50.1, 50.2, 50.3])


def test_realtime_does_not_wait_when_late():
    now = [0.0]

    def slow_step():
        now[0] += 5

    backend = FakeBackend(on_step=slow_step)
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    go(12, realtime=True, backend=backend, clock=lambda: now[0], sleep=sleep)
    assert sleeps == pytest.approx([0.1])
