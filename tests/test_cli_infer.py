import json

import numpy as np
import pytest
import soundfile as sf

from banter import cli
from banter.backends.haru import HaruBackend
from fakes import FakeBackend

REPORT_KEYS = {
    "frames", "budget_ms", "p50", "p95", "p99", "max_ms", "miss_rate",
    "model", "bits", "chip", "realtime", "load_peak_bytes", "steady_bytes", "run_peak_bytes",
    "working_set_limit_bytes", "text",
}


def tone(seconds: float) -> np.ndarray:
    return (0.3 * np.sin(2 * np.pi * 220 * np.arange(int(seconds * 24_000)) / 24_000)).astype(np.float32)


@pytest.fixture
def backend(monkeypatch):
    fake = FakeBackend()
    fake.sample_rate, fake.loads = 24_000, []

    def load(model=None, bits=8):
        fake.loads.append((model, bits))
        return fake

    monkeypatch.setattr(HaruBackend, "load", load)
    return fake


@pytest.fixture
def paths(tmp_path):
    sf.write(tmp_path / "in.wav", tone(0.0005), 24_000)  # 12 samples: 3 fake frames
    sf.write(tmp_path / "voice.wav", tone(4), 24_000)
    return tmp_path


def infer(paths, *extra, output="out.wav"):
    return cli.main(
        ["infer", str(paths / "in.wav"), str(paths / output), "--voice", str(paths / "voice.wav"), *map(str, extra)]
    )


def test_writes_reply_and_report(paths, backend):
    assert infer(paths, "--report", paths / "r.json", "--seed", 7) == 0
    audio, rate = sf.read(paths / "out.wav")
    assert audio.shape == (12,) and rate == 24_000
    report = json.loads((paths / "r.json").read_text())
    assert set(report) == REPORT_KEYS
    assert (report["frames"], report["bits"], report["realtime"], report["text"]) == (2, 8, False, "hi 1 2")
    assert report["working_set_limit_bytes"] > 0 and report["chip"].startswith("Apple")
    assert backend.loads == [(None, 8)]
    voice, card, seed = backend.requests[0]
    assert len(voice) == 4 * 24_000 and "[Your Persona]" in card and seed == 7


def test_stereo_puts_user_left_and_model_right(paths, backend):
    assert infer(paths, "--stereo") == 0
    audio, _ = sf.read(paths / "out.wav")
    np.testing.assert_allclose(audio[:, 0], tone(0.0005), atol=1e-3)
    np.testing.assert_allclose(audio[:4, 1], 0.5, atol=1e-3)


def test_card_file_and_16_bits(paths, backend):
    (paths / "card.txt").write_text("You are Sam.\n")
    assert infer(paths, "--card", paths / "card.txt", "--bits", 16) == 0
    assert backend.loads == [(None, 16)] and backend.requests[0][1] == "You are Sam."


@pytest.mark.parametrize(
    "output, extra",
    [("missing/out.wav", []), ("out.mp4", []), ("out.wav", ["--report", "/nope/r.json"]), ("out.wav", ["--card", "/nope"])],
)
def test_bad_paths_fail_before_loading(paths, backend, capsys, output, extra):
    assert infer(paths, *extra, output=output) == 1
    assert backend.loads == []
    assert capsys.readouterr().err.startswith("banter: ")


def test_bad_audio_fails_before_loading(paths, backend, capsys):
    sf.write(paths / "voice.wav", tone(1), 24_000)
    assert infer(paths) == 1
    assert backend.loads == [] and "3 seconds" in capsys.readouterr().err


def load_errors():
    from huggingface_hub.errors import LocalEntryNotFoundError

    return [
        OSError("disk full\nsecond line"),
        LocalEntryNotFoundError("cannot reach the Hub"),
        RuntimeError("[load_safetensors] Invalid json header"),  # a truncated file
        ValueError("checkpoint does not match the model:\n  missing"),
    ]


@pytest.mark.parametrize("error", load_errors(), ids=lambda e: type(e).__name__)
def test_load_failure_is_one_line(paths, monkeypatch, capsys, error):
    def load(model=None, bits=8):
        raise error

    monkeypatch.setattr(HaruBackend, "load", load)
    assert infer(paths) == 1
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and str(error).splitlines()[0] in err


def test_voice_is_required(paths, backend, capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["infer", str(paths / "in.wav"), str(paths / "out.wav")])
    assert stop.value.code == 2 and "required: --voice" in capsys.readouterr().err
