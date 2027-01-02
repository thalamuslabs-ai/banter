"""Haru-4B through its authors' MLX package, ``haru-speech-mlx``."""

from __future__ import annotations

import numpy as np

from ..models import HARU
from .base import FrameOut


class HaruSession:
    """``fresh`` returns a new conversation with the given number, counting from 0."""

    def __init__(self, fresh):
        self._fresh, self._number = fresh, 0
        self._session = fresh(0)

    def start(self) -> FrameOut:
        return _frame_out(self._session.start())

    def step(self, user_audio: np.ndarray) -> FrameOut:
        return _frame_out(self._session.step(user_audio))

    def restart(self) -> FrameOut:
        self._number += 1
        self._session = self._fresh(self._number)
        return self.start()


class HaruBackend:
    budget_ms = 133.0

    def __init__(self, model):
        self._model = model
        self.sample_rate = model.config.sample_rate
        self.frame_samples = model.config.frame_samples

    @classmethod
    def load(cls, model: str | None = None, bits: int = 8) -> HaruBackend:
        """Load from a local directory, or the pinned revision on Hugging Face.

        ``bits`` is 8, or 16 for the published bfloat16 weights.
        """
        if bits not in (8, 16):
            raise ValueError("bits must be 8 or 16")
        from haru_mlx import load_model

        return cls(load_model(model or HARU.repo, revision=HARU.revision, quantize=8 if bits == 8 else None))

    def session(self, voice: np.ndarray, card: str, seed: int | None) -> HaruSession:
        from haru_mlx import DuplexConfig, DuplexSession

        def fresh(number: int) -> DuplexSession:
            # The same seed would make the same choices again, and some conversations sound better than others.
            own_seed = seed if seed is None else (seed + number) % 2**32
            return DuplexSession(self._model, card, voice, DuplexConfig(seed=own_seed))

        return HaruSession(fresh)


def _frame_out(frame) -> FrameOut:
    return FrameOut(frame.audio, frame.text, frame.seconds * 1000)
