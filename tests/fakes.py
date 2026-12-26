"""A backend with 4-sample, 100 ms frames that echoes the user."""

import numpy as np

from banter.backends.base import FrameOut
from banter.helper import MicBlock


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


class FakeHelper:
    """A microphone that delivers one 4-sample block per read, then a Ctrl-C.

    Block ``i`` holds the value ``i``. ``arrive`` makes blocks wait, as after a stall.
    """

    def __init__(self, blocks=5, block_size=4, sample_rate=40, status=lambda i: (0.0, 0.0), refuse=None):
        self.blocks, self.block_size, self.sample_rate = blocks, block_size, sample_rate
        self.status, self.refuse = status, refuse
        self.position = self.waiting = 0
        self.played, self.log, self.new_events = [], [], []

    def check(self):
        self.log.append("check")
        if self.refuse:
            raise self.refuse

    def __enter__(self):
        self.log.append("start")
        return self

    def __exit__(self, *_):
        self.log.append("stop")

    def arrive(self, blocks):
        self.waiting += blocks

    def pending_ms(self):
        return self.waiting * 1000 * self.block_size / self.sample_rate

    def read(self, timeout=5.0):
        if self.position == self.blocks:
            raise KeyboardInterrupt
        self.waiting = max(0, self.waiting - 1)
        i, self.position = self.position, self.position + 1
        return MicBlock(np.full(self.block_size, i, np.float32), *self.status(i))

    def play(self, audio):
        self.played.append(audio)

    def events(self):
        events, self.new_events = self.new_events, []
        return events
