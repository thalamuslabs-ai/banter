"""Runs on the real weights: ``uv run pytest -m weights``."""

import gc

import numpy as np
import pytest

from banter.backends.haru import HaruBackend
from banter.models import HARU

pytestmark = pytest.mark.weights
CARD = "You are Haru."


def voice() -> np.ndarray:
    t = np.arange(4 * 24_000) / 24_000
    return (0.2 * np.sin(2 * np.pi * 180 * t) * (1 + np.sin(2 * np.pi * 3 * t))).astype(np.float32)


@pytest.mark.parametrize("bits", [8, 16])
def test_matches_haru_directly(bits):
    import mlx.core as mx
    from haru_mlx import DuplexConfig, DuplexSession, load_model

    user = 0.1 * np.random.default_rng(0).standard_normal((10, 3200)).astype(np.float32)

    def conversation(session):
        return [session.start(), *(session.step(frame) for frame in user)]

    ours = HaruBackend.load(bits=bits)
    assert (ours.sample_rate, ours.frame_samples, ours.budget_ms) == (24_000, 3200, 133)
    session = ours.session(voice(), CARD, 0)
    got = conversation(session)
    fresh = [session.restart(), *(session.step(frame) for frame in user)]
    del ours, session  # never hold two copies of the model
    gc.collect()
    mx.clear_cache()

    model = load_model(HARU.repo, revision=HARU.revision, quantize=8 if bits == 8 else None)
    for seed, mine in [(0, got), (1, fresh)]:  # a fresh start makes other random choices
        want = conversation(DuplexSession(model, CARD, voice(), DuplexConfig(seed=seed)))
        assert [f.text for f in mine] == [f.text for f in want]
        assert all(np.array_equal(a.audio, b.audio) for a, b in zip(mine, want, strict=True))
    assert all(f.ms > 0 for f in got)
