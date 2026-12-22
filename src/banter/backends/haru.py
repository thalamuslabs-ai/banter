"""Haru-4B through its authors' MLX package, ``haru-speech-mlx``."""

from __future__ import annotations

import numpy as np

from .base import FrameOut

REPO = "higurashi-ai/Haru-4B"
REVISION = "8d6e83bcd3701a76fc27a764965665da1df7da78"


class HaruSession:
    def __init__(self, session):
        self._session = session

    def start(self) -> FrameOut:
        return _frame_out(self._session.start())

    def step(self, user_audio: np.ndarray) -> FrameOut:
        return _frame_out(self._session.step(user_audio))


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

        return cls(load_model(model or REPO, revision=REVISION, quantize=8 if bits == 8 else None))

    def session(self, voice: np.ndarray, card: str, seed: int | None) -> HaruSession:
        from haru_mlx import DuplexConfig, DuplexSession

        return HaruSession(DuplexSession(self._model, card, voice, DuplexConfig(seed=seed)))


def _frame_out(frame) -> FrameOut:
    return FrameOut(frame.audio, frame.text, frame.seconds * 1000)
