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

    def restart(self):
        self.steps.append("restart")
        return FrameOut(np.full(4, 0.25, np.float32), "new", 900.0)


class FakeKeys:
    """Presses R before the given frames, counting from 0."""

    available = True

    def __init__(self, *frames):
        self.frames, self.asked = frames, -1

    def pressed(self, key):
        assert key == "R"
        self.asked += 1
        return self.asked in self.frames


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

    def queued_ms(self):
        return self.status(max(0, self.position + self.waiting - 1))[0]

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


class TimedHelper:
    """A microphone and speakers on a simulated clock. The user talks all the time, in 25 ms blocks.

    ``pass_time`` is what the model or another app uses up. ``delays`` holds, for each reply, the real time
    from the end of the user's frame to the start of the reply.
    """

    BLOCK_MS = 25  # one sample at 40 Hz

    def __init__(self):
        self.now = self.queued = self.underrun = 0  # ms
        self.waiting, self.heard_until, self.newest_queued = [], 0, 0
        self.delays = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def pass_time(self, ms):
        for _ in range(ms // self.BLOCK_MS):
            self.now += self.BLOCK_MS
            played = min(self.queued, self.BLOCK_MS)
            self.queued -= played
            self.underrun += self.BLOCK_MS - played
            self.waiting.append((self.now, self.queued, self.underrun))
            self.newest_queued = self.queued

    def pending_ms(self):
        return len(self.waiting) * self.BLOCK_MS

    def queued_ms(self):
        return self.newest_queued

    def read(self, timeout=5.0):
        if not self.waiting:
            self.pass_time(self.BLOCK_MS)
        self.heard_until, queued, underrun = self.waiting.pop(0)
        return MicBlock(np.ones(1, np.float32), queued, underrun)

    def play(self, audio):
        self.delays.append(self.now + self.queued - self.heard_until)
        self.queued += len(audio) * self.BLOCK_MS

    def events(self):
        return []
