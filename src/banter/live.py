"""A live conversation: microphone in, model, speakers out."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .backends.base import Backend, FrameOut, Session
from .helper import AudioHelper
from .keys import Keys
from .playback import PlaybackBuffer
from .timing import FrameTimings

STALL_MS = 1000  # with more unheard microphone audio than this, skip to the present
FALLING_BEHIND_MS = 60_000  # skipping again within this time means the Mac cannot keep up
EARLY_MS = 5000  # gaps are expected while the delay settles
RESTART_KEY = "R"
NOTICE_MS = 10_000  # report late replies at most this often


@dataclass
class LiveResult:
    timings: FrameTimings  # without frame 0, which includes the prompt
    underrun_ms: float = 0  # silence played because a reply was late
    early_underrun_ms: float = 0  # the part of it in the first 5 seconds
    dropped_mic_ms: float = 0  # microphone audio the model never heard
    delay_ms: float = 0  # from the end of your last frame to the start of its reply
    stopped_by: str = "user"  # or "limit"


def converse(
    session: Session,
    backend: Backend,
    helper: AudioHelper,
    on_frame: Callable[[np.ndarray, FrameOut, float], None],
    on_notice: Callable[[str], None],
    max_seconds: float = 3600,
    keys: Keys | None = None,
) -> LiveResult:
    """Talk until Ctrl-C or the time limit. Starts and stops ``helper``.

    ``on_frame`` gets the model's frame 0 with no user audio, then each user frame with the reply to it
    and the delay in ms. With ``keys``, the user can start fresh, and only the user does that.
    """
    keys = keys if keys and keys.available else None
    result = LiveResult(FrameTimings(backend.budget_ms))
    try:
        first = session.start()  # runs the prompt, so before the microphone opens
        with helper:
            _loop(session, backend, helper, on_frame, on_notice, max_seconds, keys, first, result)
    except KeyboardInterrupt:
        result.stopped_by = "user"
    return result


def _loop(session, backend, helper, on_frame, on_notice, max_seconds, keys, first, result) -> None:
    size, rate = backend.frame_samples, backend.sample_rate
    frame_ms = 1000 * size / rate
    limit = round(max_seconds * rate)
    playback = PlaybackBuffer(rate)
    status = _Status()
    heard = np.zeros(0, np.float32)  # microphone audio that does not fill a frame yet
    received = 0  # samples, including dropped ones
    reported_underrun = 0.0
    next_late_notice = 0.0
    last_skip = -math.inf
    restarted = False  # in the previous frame

    helper.play(playback.lead_in())
    helper.play(first.audio)
    on_frame(heard, first, 0.0)
    while received < limit:
        dropped = 0
        if helper.pending_ms() > STALL_MS:
            dropped, heard = len(heard), heard[:0]
            while helper.pending_ms() > frame_ms:
                dropped += len(helper.read().audio)
            result.dropped_mic_ms += 1000 * dropped / rate
        while len(heard) < size:
            mic = helper.read()
            heard = np.concatenate([heard, mic.audio])
        user, heard = heard[:size], heard[size:]
        received += dropped + size
        now = 1000 * received / rate

        # The reply to this frame plays after the audio that is queued now. Unheard audio has already used up time.
        backlog = helper.pending_ms()
        delay = backlog + helper.queued_ms()
        result.underrun_ms, result.delay_ms = mic.underrun_ms, delay
        if now <= EARLY_MS:
            result.early_underrun_ms = mic.underrun_ms
        late = mic.underrun_ms - reported_underrun
        # During a backlog the numbers still change with every frame, so wait until it is answered.
        report_late = late > 0 and now >= next_late_notice and backlog <= frame_ms
        if restarted:  # running the prompt can take a moment, which is no reason to warn
            reported_underrun, next_late_notice, report_late = mic.underrun_ms, now + NOTICE_MS, False
        elif dropped:
            advice = ""
            if now - last_skip < FALLING_BEHIND_MS:
                fresh = f"press {RESTART_KEY} to start fresh, " if keys else ""  # long conversations get slower
                advice = f". This Mac cannot keep up: {fresh}close other apps, or use --bits 8 if you are on 16-bit"
            last_skip = now
            on_notice(f"the Mac was busy: skipped {dropped / rate:.1f} s of what you said{advice}")
        elif report_late:
            on_notice(f"a reply came {late:.0f} ms late; the delay is now {delay:.0f} ms")
        if dropped or report_late:
            reported_underrun, next_late_notice = mic.underrun_ms, now + NOTICE_MS
        for event in helper.events():
            if message := status.message(event):
                on_notice(message)

        restarted = keys is not None and keys.pressed(RESTART_KEY)
        if restarted:
            frame = session.restart()
            on_notice("started fresh: it no longer knows what you said before")
        else:
            frame = session.step(user)
            result.timings.record(frame.ms)
        reply = playback.trim(frame.audio, delay)
        if len(reply):
            helper.play(reply)
        on_frame(user, frame, delay)
        if frame.notice:
            on_notice(frame.notice + (f": press {RESTART_KEY} to start fresh" if keys else ""))
    result.stopped_by = "limit"


class _Status:
    """Turns helper events into messages, each only when something gets worse or changes."""

    def __init__(self):
        self._low_power = self._hot = False

    def message(self, event: dict) -> str | None:
        if event["event"] == "route_changed":
            return f"now using {event['input']} (microphone) and {event['output']} (speakers)"
        if event["event"] != "power":
            return None
        low_power, hot = event["low_power"], event["thermal"] in ("serious", "critical")
        warn_power, warn_heat = low_power and not self._low_power, hot and not self._hot
        self._low_power, self._hot = low_power, hot
        messages = []
        if warn_power:
            messages.append("Low Power Mode is on, which can make replies late")
        if warn_heat:
            messages.append("the Mac is hot, which can make replies late")
        return "; ".join(messages) or None
