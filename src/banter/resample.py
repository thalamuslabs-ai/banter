"""Changing the sample rate of sound that arrives in pieces, without clicks where the pieces meet."""

from __future__ import annotations

from math import gcd

import numpy as np

HALF_WIDTH = 10  # of the filter, in samples of the lower rate. Delays the sound by the same amount: under 1 ms


class StreamResampler:
    """Every piece must hold a whole number of output samples, such as 80 ms at 22,050 Hz to 24,000 Hz."""

    def __init__(self, rate_in: int, rate_out: int):
        from scipy.signal import firwin

        divisor = gcd(rate_in, rate_out)
        self._up, self._down = rate_out // divisor, rate_in // divisor
        widest = max(self._up, self._down)
        self._filter = (firwin(2 * HALF_WIDTH * widest + 1, 1 / widest, window=("kaiser", 5.0)) * self._up).astype(np.float32)
        reach = -(-len(self._filter) // self._up)  # input samples that one output sample depends on
        self._kept = np.zeros(-(-reach // self._down) * self._down, np.float32)

    def __call__(self, audio: np.ndarray) -> np.ndarray:
        from scipy.signal import upfirdn

        if len(audio) % self._down:
            raise ValueError(f"got {len(audio)} samples, which is not a multiple of {self._down}")
        joined = np.concatenate([self._kept, audio.astype(np.float32)])
        start, count = len(self._kept) * self._up // self._down, len(audio) * self._up // self._down
        self._kept = joined[len(joined) - len(self._kept) :]
        return upfirdn(self._filter, joined, self._up, self._down)[start : start + count].astype(np.float32)
