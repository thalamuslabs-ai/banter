"""Loading and checking input recordings (mono float32, 24 kHz)."""

from __future__ import annotations

import shlex
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24_000
MIN_VOICE_SECONDS = 3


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
    if len(voice) < MIN_VOICE_SECONDS * SAMPLE_RATE:
        raise AudioError(f"{Path(path).name} needs at least {MIN_VOICE_SECONDS} seconds of speech")
    return voice
