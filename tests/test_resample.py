import numpy as np
import pytest

from banter.resample import StreamResampler


def sine(hertz, rate, seconds=1.6):
    return np.sin(2 * np.pi * hertz * np.arange(round(rate * seconds)) / rate).astype(np.float32)


@pytest.mark.parametrize("rate_in, rate_out", [(24_000, 16_000), (22_050, 24_000)])
def test_pieces_join_without_clicks(rate_in, rate_out):
    resample, size = StreamResampler(rate_in, rate_out), round(0.08 * rate_in)
    sound = sine(440, rate_in)
    pieces = [resample(sound[i : i + size]) for i in range(0, len(sound), size)]
    assert {len(piece) for piece in pieces} == {round(0.08 * rate_out)}
    joined = np.concatenate(pieces)
    # It must be the same sine, a little later. Leave out the start, where it has no history.
    t = np.arange(len(joined)) / rate_out
    basis = np.stack([np.sin(2 * np.pi * 440 * t), np.cos(2 * np.pi * 440 * t)], 1)[2000:]
    fit, *_ = np.linalg.lstsq(basis, joined[2000:], rcond=None)
    assert np.hypot(*fit) == pytest.approx(1, abs=0.01)
    assert np.abs(basis @ fit - joined[2000:]).max() < 0.01
    delay = -np.arctan2(fit[1], fit[0]) / (2 * np.pi * 440)
    assert 0 <= delay < 0.001


def test_removes_what_the_lower_rate_cannot_hold():
    joined = StreamResampler(24_000, 16_000)(sine(11_000, 24_000))
    assert np.abs(joined[1000:]).max() < 0.02


def test_refuses_pieces_that_do_not_fit():
    with pytest.raises(ValueError, match="multiple of 3"):
        StreamResampler(24_000, 16_000)(np.zeros(100, np.float32))
