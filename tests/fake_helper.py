"""Speaks the audio helper's protocol without audio.

Sends one block with known numbers, then returns whatever it is told to play as the microphone.
"""

import json
import os
import struct
import sys


def event(name, **fields):
    print(json.dumps({"event": name, **fields}), file=sys.stderr, flush=True)


def block(queued, underrun, audio):
    sys.stdout.buffer.write(struct.pack("<II", queued, underrun) + audio)
    sys.stdout.buffer.flush()


if "--deny" in sys.argv:
    event("error", code="mic_denied", message="microphone access is off")
    sys.exit(1)
if "--broken" in sys.argv:
    event("error", code="engine", message="no luck")
    sys.exit(1)
print("a line from macOS that is not JSON", file=sys.stderr)
event("ready", input="Mic", output="Speakers", pid=os.getpid())
if "--check" in sys.argv:
    sys.exit(0)
block(2400, 240, struct.pack("<480f", *([0.25] * 480)))
if "--crash" in sys.argv:
    sys.exit(3)
while len(audio := sys.stdin.buffer.read(480 * 4)) == 480 * 4:
    block(0, 240, audio)
