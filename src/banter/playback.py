"""How much of the model's reply to keep queued before the speakers."""

from __future__ import annotations

import numpy as np

from .audio import QUIET


class PlaybackBuffer:
    """Starts with a short delay that hides slow frames, and shortens it when it has grown too long.

    A late reply adds to the delay by itself, because the reply plays after the gap.
    """

    def __init__(self, sample_rate: int, start_ms: float = 80, max_ms: float = 400):
        self._lead_in = round(start_ms * sample_rate / 1000)
        self._block = max(1, sample_rate // 50)  # 20 ms
        self._max_ms = max_ms

    def lead_in(self) -> np.ndarray:
        """Silence to play before the first reply."""
        return np.zeros(self._lead_in, np.float32)

    def trim(self, audio: np.ndarray, delay_ms: float) -> np.ndarray:
        """``audio`` without its silent parts if the delay is too long. Speech is never cut."""
        if delay_ms <= self._max_ms:
            return audio
        blocks = [audio[i : i + self._block] for i in range(0, len(audio), self._block)]
        return np.concatenate([audio[:0], *(b for b in blocks if np.sqrt(np.mean(b**2)) > QUIET)])
