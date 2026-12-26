"""Does echo cancellation keep the model from hearing itself through the speakers?

Developer tool. Stay quiet while it runs: it plays 20 s of speech twice through the default speakers and
records the microphone, first without voice processing and then with it. Recordings stay in out/echo/.
Without voice processing the helper sometimes fails to start with error -10875, because macOS is still attaching
the microphone. Run the check again if that happens.

    uv run --no-project --python 3.12 --with mlx-whisper --with soundfile --with scipy \
        python scripts/echo_check.py out/synth_v.wav
"""

import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "src/banter/bin/banter-audio"
WHISPER = "mlx-community/whisper-large-v3-mlx"
RATE = 24_000
SECONDS = 20
BLOCK = np.dtype([("queued", "<u4"), ("underrun", "<u4"), ("audio", "<f4", 480)])


def record(speech, seconds, *options):
    """Play ``speech`` and return what the microphone picked up meanwhile."""
    process = subprocess.Popen([HELPER, *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    messages = []
    threading.Thread(target=lambda: messages.extend(process.stderr), daemon=True).start()

    def read(length):
        data = process.stdout.read(int(length * RATE / 480) * BLOCK.itemsize)
        return np.frombuffer(data[: len(data) // BLOCK.itemsize * BLOCK.itemsize], BLOCK)["audio"].reshape(-1)

    read(1)  # let the devices settle
    threading.Thread(target=lambda: process.stdin.write(speech.astype("<f4").tobytes()), daemon=True).start()
    heard = read(seconds)
    process.kill()
    time.sleep(0.5)
    if len(heard) < int(seconds * RATE / 480) * 480:
        sys.exit("the helper stopped early: " + b"".join(messages).decode())
    print("  ", b"".join(messages).decode().strip().replace("\n", "\n   "))
    return heard


def words(audio):
    import mlx_whisper

    audio = np.clip(resample_poly(audio, 2, 3), -1, 1).astype(np.float32)
    text = mlx_whisper.transcribe(audio, path_or_hf_repo=WHISPER, language="en", condition_on_previous_text=False)["text"]
    return text.strip(), re.sub(r"[^a-z0-9' ]", " ", text.lower()).split()


def shared(reference, heard):
    """How many words of ``heard`` are part of a run of three words that is also in ``reference``."""
    runs = {tuple(reference[i : i + 3]) for i in range(len(reference) - 2)}
    hits = {i + k for i in range(len(heard) - 2) if tuple(heard[i : i + 3]) in runs for k in range(3)}
    return len(hits)


def level(audio):
    return 20 * np.log10(np.sqrt(np.mean(audio**2)) + 1e-9)


def main():
    audio, rate = sf.read(sys.argv[1], dtype="float32", always_2d=True)
    assert rate == RATE
    speech = audio[:, -1]
    size = SECONDS * RATE
    start = max(range(0, max(1, len(speech) - size), RATE), key=lambda s: float(np.sum(speech[s : s + size] ** 2)))
    speech = speech[start : start + size]
    speech = speech * 0.5 / np.abs(speech).max()

    runs = {}
    print("Stay quiet for about a minute.\nNothing playing:", flush=True)
    runs["quiet"] = record(np.zeros(0, np.float32), 5)
    print("Playing, voice processing off:", flush=True)
    runs["off"] = record(speech, SECONDS, "--no-voice-processing")
    print("Playing, voice processing on:", flush=True)
    runs["on"] = record(speech, SECONDS)

    folder = ROOT / "out/echo"
    folder.mkdir(parents=True, exist_ok=True)
    text, reference = words(speech)
    print(f"\nPlayed ({len(reference)} words): {text}\n")
    leaked = {}
    for name, heard in runs.items():
        sf.write(folder / f"{name}.wav", heard, RATE)
        text, found = words(heard)
        leaked[name] = shared(reference, found)
        print(f"{name:6s} {level(heard):6.1f} dBFS, {leaked[name]} of the played words recognized. Whisper heard: {text}")
    if leaked["off"] < 10:
        print("\nNOT CONCLUSIVE: the microphone barely heard the speakers even without cancellation. Turn the volume up.")
    else:
        print("\nPASS" if leaked["on"] == 0 else "\nFAIL: some words got through")


if __name__ == "__main__":
    main()
