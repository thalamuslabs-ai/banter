"""Loading and checking input recordings (mono float32, 24 kHz)."""

from __future__ import annotations

import shlex
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24_000
MIN_VOICE_SECONDS = 3
QUIET = 10 ** (-45 / 20)  # -45 dBFS, the level below which Haru trims silence


class AudioError(ValueError):
    """An input recording that cannot be used, with a message for the user."""


def load_user_audio(path: Path) -> np.ndarray:
    """The user's side of a conversation, resampled and mixed to mono."""
    from haru_mlx.audio import load_audio

    path = Path(path)
    if not path.is_file():
        raise AudioError(f"no such file: {path}")
    try:
        audio = load_audio(path)
    except OSError as error:
        raise AudioError(f"cannot read {path}: {error.strerror or error}") from error
    except ValueError as error:
        converted = path.with_suffix(".24k.wav")
        raise AudioError(
            f"cannot read {path.name}. Convert it first:\n"
            f"  afconvert -f WAVE -d LEI16@24000 -c 1 {shlex.quote(str(path))} {shlex.quote(str(converted))}"
        ) from error
    if not len(audio):
        raise AudioError(f"{path.name} is empty")
    return audio


def load_voice(path: Path) -> np.ndarray:
    """The clip of the voice the model speaks with: silence trimmed, at most the last 180 s."""
    from haru_mlx.audio import prepare_reference

    voice = prepare_reference(load_user_audio(path))
    seconds = _sound_seconds(voice)
    if seconds < MIN_VOICE_SECONDS:
        raise AudioError(
            f"{Path(path).name} needs at least {MIN_VOICE_SECONDS} seconds of speech, found {seconds:.1f} seconds. "
            "The clip may be too short or too quiet."
        )
    return voice


def _sound_seconds(audio: np.ndarray) -> float:
    """Length of the parts louder than ``QUIET``."""
    window = SAMPLE_RATE // 50
    blocks = audio[: len(audio) // window * window].reshape(-1, window)
    return float((np.sqrt(np.mean(blocks**2, axis=1)) > QUIET).sum()) * window / SAMPLE_RATE
