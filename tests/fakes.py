"""A backend with 4-sample, 100 ms frames that echoes the user."""

import numpy as np

from banter.backends.base import FrameOut


class FakeSession:
    def __init__(self, on_step=None):
        self.steps = []
        self.on_step = on_step

    def start(self):
        return FrameOut(np.full(4, 0.5, np.float32), "hi", 900.0)

    def step(self, user_audio):
        assert user_audio.shape == (4,) and user_audio.dtype == np.float32
        self.steps.append(user_audio)
        if self.on_step:
            self.on_step()
        return FrameOut(user_audio.copy(), f" {len(self.steps)}", 10.0 * len(self.steps))


class FakeBackend:
    sample_rate = 40
    frame_samples = 4
    budget_ms = 100.0

    def __init__(self, on_step=None):
        self.on_step = on_step
        self.requests = []

    def session(self, voice, card, seed):
        self.requests.append((voice, card, seed))
        return FakeSession(self.on_step)
