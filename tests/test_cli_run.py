import json
import signal

import numpy as np
import pytest
import soundfile as sf

from banter import cli
from banter.audio import load_voice
from banter.backends.haru import HaruBackend
from banter.helper import HelperError
from fakes import FakeHelper
from test_cli_infer import REPORT_KEYS, backend, tone  # noqa: F401 (fixture)

RUN_REPORT_KEYS = (REPORT_KEYS - {"realtime"}) | {
    "underrun_ms", "early_underrun_ms", "delay_ms", "dropped_mic_ms", "stopped_by",
}


@pytest.fixture
def helper(monkeypatch):
    fake = FakeHelper(blocks=3, sample_rate=24_000)
    monkeypatch.setattr(cli, "AudioHelper", lambda: fake)
    return fake


@pytest.fixture
def folder(tmp_path, monkeypatch):
    sf.write(tmp_path / "voice.wav", tone(4), 24_000)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(*options):
    return cli.main(["run", "--voice", "voice.wav", *map(str, options)])


def test_ctrl_c_saves_recording_and_report(folder, backend, helper, capsys):
    assert run("--record", "talk.wav", "--report", "talk.json", "--seed", 7, "--bits", 8) == 0
    audio, rate = sf.read("talk.wav")
    assert rate == 24_000
    # You on the left, Haru on the right, as they sounded: Haru's frame 0 plays while you say yours.
    np.testing.assert_allclose(audio[:, 0], np.clip(np.repeat([0, 1, 2], 4), 0, 1), atol=1e-3)
    np.testing.assert_allclose(audio[:, 1], np.repeat([0.5, 0, 1], 4), atol=1e-3)
    report = json.loads((folder / "talk.json").read_text())
    assert set(report) == RUN_REPORT_KEYS
    assert (report["frames"], report["seed"], report["bits"], report["stopped_by"]) == (3, 7, 8, "user")
    assert report["text"] == "hi 1 2 3"
    assert helper.log == ["check", "start", "stop"]


def test_uses_the_built_in_voice_without_a_clip(folder, backend, helper):
    assert cli.main(["run"]) == 0
    np.testing.assert_array_equal(backend.requests[0][0], load_voice(cli.BUILT_IN_VOICE))


def test_ctrl_z_ends_the_conversation(folder, backend, helper, monkeypatch):
    """Pausing would leave the microphone on, since the helper runs in its own process group."""
    before = signal.signal(signal.SIGTSTP, signal.SIG_IGN)  # so a broken banter cannot pause the tests
    read = helper.read

    def press_ctrl_z(*args, **options):
        if helper.position == 1:
            signal.raise_signal(signal.SIGTSTP)
        return read(*args, **options)

    monkeypatch.setattr(helper, "read", press_ctrl_z)
    try:
        assert run("--report", "talk.json") == 0
        assert signal.getsignal(signal.SIGTSTP) == signal.SIG_IGN  # as it was, once the microphone is off
    finally:
        signal.signal(signal.SIGTSTP, before)
    report = json.loads((folder / "talk.json").read_text())
    assert (report["frames"], report["stopped_by"]) == (1, "user")
    assert helper.log == ["check", "start", "stop"]


def test_permission_is_checked_before_loading(folder, backend, helper, capsys):
    helper.refuse = HelperError("microphone access is off")
    assert run() == 1
    assert backend.loads == [] and capsys.readouterr().err == "banter: microphone access is off\n"


def test_nothing_is_saved_without_record(folder, backend, helper):
    assert run() == 0
    assert [path.name for path in folder.iterdir()] == ["voice.wav"]


def test_seed_is_chosen_and_shown_when_not_given(folder, backend, helper, capsys):
    assert run("--report", "a.json") == 0 and run("--report", "b.json") == 0
    seeds = [json.loads((folder / name).read_text())["seed"] for name in ("a.json", "b.json")]
    assert seeds == [request[2] for request in backend.requests] and seeds[0] != seeds[1]
    output = capsys.readouterr().out
    assert all(f"seed {seed}" in output for seed in seeds)


@pytest.mark.parametrize("gigabytes, bits", [(16, 8), (24, 8), (32, 16), (64, 16)])
def test_precision_follows_memory(folder, backend, helper, monkeypatch, capsys, gigabytes, bits):
    monkeypatch.setattr(cli, "_memory_gb", lambda: gigabytes)
    assert run() == 0
    assert backend.loads == [(None, bits)] and f"{bits}-bit" in capsys.readouterr().out


def test_precision_can_be_forced(folder, backend, helper, monkeypatch):
    monkeypatch.setattr(cli, "_memory_gb", lambda: 64)
    assert run("--bits", 8) == 0
    assert backend.loads == [(None, 8)]


def test_time_limit(folder, backend, helper):
    helper.blocks = 10**6
    assert run("--minutes", 0.0001, "--report", "r.json") == 0  # 6 ms: 36 frames of 4 samples
    report = json.loads((folder / "r.json").read_text())
    assert (report["stopped_by"], report["frames"]) == ("limit", 36)


@pytest.mark.parametrize("minutes", ["0", "-1", "nan", "inf", "x"])
def test_bad_time_limit_is_a_usage_error(folder, backend, helper, capsys, minutes):
    with pytest.raises(SystemExit) as stop:
        run(f"--minutes={minutes}")
    assert stop.value.code == 2 and "--minutes" in capsys.readouterr().err


@pytest.mark.parametrize(
    "options, message",
    [
        (["--record", "talk.mp3"], ".wav"),
        (["--record", "voice.wav"], "overwrite"),
        (["--record", "missing/talk.wav"], "no such folder"),
        (["--report", "talk.wav", "--record", "talk.wav"], "overwrite"),
    ],
)
def test_bad_outputs_fail_before_the_microphone(folder, backend, helper, capsys, options, message):
    assert run(*options) == 1
    assert helper.log == [] and backend.loads == [] and message in capsys.readouterr().err


def test_helper_crash_is_one_line_and_keeps_the_recording(folder, backend, helper, capsys):
    def crash():
        raise HelperError("the audio helper stopped unexpectedly (exit code 3)")

    read = helper.read
    helper.read = lambda timeout=5.0: read() if helper.position < 2 else crash()
    assert run("--record", "talk.wav") == 1
    assert capsys.readouterr().err == "banter: the audio helper stopped unexpectedly (exit code 3)\n"
    assert len(sf.read("talk.wav")[0]) == 8
