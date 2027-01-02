"""VoiceChat with its real weights (13.9 GB), from the Hugging Face cache only."""

import subprocess

import numpy as np
import pytest

from banter.audio import load_user_audio
from banter.backends.voicechat import VoiceChatBackend
from banter.cli import _read_card
from banter.infer import run
from banter.models import VOICECHAT

pytestmark = pytest.mark.weights


def test_answers_offline_and_the_same_after_a_fresh_start(tmp_path, monkeypatch):
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_OFFLINE", True)
    subprocess.run(["say", "-o", tmp_path / "q.aiff", "What is the capital of France? [[slnc 4000]]"], check=True)
    user = np.pad(load_user_audio(tmp_path / "q.aiff"), (0, 5 * 24_000))
    backend = VoiceChatBackend.load()
    session = backend.session(None, _read_card(None, VOICECHAT), 1)
    first = run(session, backend, user, realtime=False)
    session._begin()  # what a fresh start does
    second = run(session, backend, user, realtime=False)
    texts = ["".join(frame.text for frame in result.frames) for result in (first, second)]
    assert "Paris" in texts[0] and texts[1].strip() == texts[0].strip()
    assert np.sqrt(np.mean(first.reply**2)) > 0.001
