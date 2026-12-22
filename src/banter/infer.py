"""Play a recording of the user to a model and collect what it answers."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .backends.base import Backend, FrameOut, Session
from .timing import FrameTimings


@dataclass(frozen=True)
class InferResult:
    reply: np.ndarray  # as long as the user's audio, padded to whole frames
    frames: list[FrameOut]
    timings: FrameTimings  # without frame 0, which includes the prompt


def run(
    session: Session,
    backend: Backend,
    user: np.ndarray,
    realtime: bool,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
) -> InferResult:
    """Feed ``user`` frame by frame, as in a live conversation.

    ``realtime`` hands over each frame only once it would have been spoken.
    """
    size = backend.frame_samples
    count = max(1, -(-len(user) // size))
    user = np.pad(user, (0, count * size - len(user)))
    timings = FrameTimings(backend.budget_ms)

    frames = [session.start()]
    started = clock()
    # Model frame t is computed from the user's frames before t, so the last user frame needs no step.
    for k in range(count - 1):
        if realtime:
            wait = started + (k + 1) * size / backend.sample_rate - clock()
            if wait > 0:
                sleep(wait)
        frame = session.step(user[k * size : (k + 1) * size])
        timings.record(frame.ms)
        frames.append(frame)
    return InferResult(np.concatenate([frame.audio for frame in frames]), frames, timings)
