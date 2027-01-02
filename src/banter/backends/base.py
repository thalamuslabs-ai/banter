"""What the runtime needs from a full-duplex model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class FrameOut:
    """One frame of the model's side of the conversation."""

    audio: np.ndarray  # float32, frame_samples long
    text: str
    ms: float  # compute time of this frame
    notice: str = ""  # something the user should know now


class Session(Protocol):
    """One conversation. The model is always one frame ahead of the user."""

    def start(self) -> FrameOut:
        """Run the prompt and return model frame 0."""
        ...

    def step(self, user_audio: np.ndarray) -> FrameOut:
        """Take user frame ``k`` and return model frame ``k + 1``."""
        ...

    def restart(self) -> FrameOut:
        """Forget the conversation and return the first frame of a new one."""
        ...


class Backend(Protocol):
    """A loaded model. Use it only from the thread that loaded it."""

    sample_rate: int
    frame_samples: int
    budget_ms: float

    def session(self, voice: np.ndarray | None, card: str, seed: int | None) -> Session: ...
