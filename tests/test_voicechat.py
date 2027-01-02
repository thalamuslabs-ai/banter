"""When VoiceChat starts fresh. Its real weights are tested in test_voicechat_weights.py."""

import numpy as np
import pytest

from banter import cli, models
from banter.backends.voicechat import LIMIT_NOTICE, LOOP_NOTICE, MUTE_NOTICE, NOISE_NOTICE, STUCK_NOTICE, VoiceChatBackend, VoiceChatSession, Watch
from banter.models import VOICECHAT
from fakes import FakeBackend
from test_cli_infer import infer, paths  # noqa: F401 (fixture)
from test_cli_run import folder, helper, run  # noqa: F401 (fixtures)

QUIET, TALK, NOISE = (np.full(1920, level, np.float32) for level in (0.0, 0.05, 0.4))


def watch(*parts):
    """Play (seconds, user, reply, text) parts. Returns the first notice and when it came."""
    guard, now = Watch(), 0.0
    for seconds, user, reply, text in parts:
        for _ in range(round(seconds / 0.08)):
            now += 0.08
            if notice := guard.update(user, reply, text):
                return notice, now
    return None, now


TURN = [(2, TALK, QUIET, ""), (3, QUIET, TALK, "word"), (3, QUIET, TALK, ""), (2, QUIET, QUIET, "")]  # 10 s


def test_a_short_conversation_is_left_alone():
    assert watch(*TURN * 9)[0] is None


def test_starts_fresh_in_a_quiet_moment_near_two_minutes():
    notice, when = watch(*TURN * 20)
    assert notice == LIMIT_NOTICE and 100 <= when <= 110


def test_does_not_wait_forever_for_a_quiet_moment():
    notice, when = watch((300, QUIET, TALK, "word"))
    assert notice == LIMIT_NOTICE and when == pytest.approx(150, abs=0.2)


def test_does_not_start_fresh_between_question_and_answer():
    notice, when = watch(*TURN * 9, (9.9, QUIET, TALK, "word"), (1, TALK, QUIET, ""), (3, QUIET, QUIET, ""), (3, QUIET, TALK, "word"))
    assert notice is None and when > 105


def test_notices_when_no_answer_comes():
    notice, when = watch((2, TALK, QUIET, ""), (20, QUIET, QUIET, ""))
    assert notice == STUCK_NOTICE and when == pytest.approx(7, abs=0.2)


def test_waits_for_a_slow_answer():
    assert watch((2, TALK, QUIET, ""), (4, QUIET, QUIET, ""), (3, QUIET, TALK, "word"), (20, QUIET, QUIET, ""))[0] is None


def test_silence_and_a_cough_need_no_answer():
    assert watch((20, QUIET, QUIET, ""), (0.3, TALK, QUIET, ""), (20, QUIET, QUIET, ""))[0] is None


def test_lets_you_tell_a_long_story_but_not_forever():
    assert watch((40, TALK, QUIET, ""))[0] is None
    assert watch((60, TALK, QUIET, ""))[0] == STUCK_NOTICE


def test_stops_loud_noise_at_once_and_quiet_noise_soon():
    notice, when = watch((5, QUIET, QUIET, ""), (5, QUIET, NOISE, ""))
    assert notice == NOISE_NOTICE and when == pytest.approx(5.24, abs=0.1)
    notice, when = watch((1, QUIET, TALK, "word"), (20, QUIET, TALK, ""))
    assert notice == NOISE_NOTICE and when == pytest.approx(11, abs=0.2)


def test_stops_a_loop_the_third_time():
    guard = Watch()
    words = "I am just being a little silly, but seriously, they are a great source of protein.".split()
    notices = [guard.update(QUIET, TALK, f" {word}") for _ in range(3) for word in words]
    assert LOOP_NOTICE not in notices[: 2 * len(words)] and LOOP_NOTICE in notices


def test_may_end_every_reply_the_same_way():
    guard = Watch()
    for topic in ("cats", "dogs", "trains", "boats", "tea"):
        for word in f"I like {topic}. How can I help you today?".split():
            assert guard.update(QUIET, TALK, f" {word}") is None


def test_notices_words_without_sound():
    notice, when = watch((2, TALK, QUIET, ""), (1, QUIET, QUIET, "word"), (10, QUIET, QUIET, ""))
    assert notice == MUTE_NOTICE and when == pytest.approx(5, abs=0.2)


def test_dots_are_not_an_answer():
    notice, when = watch((2, TALK, QUIET, ""), (20, QUIET, QUIET, "."))
    assert notice == STUCK_NOTICE and when == pytest.approx(7, abs=0.2)


def test_session_goes_on_with_a_new_conversation():
    script, started = iter([("Hi", 0.05)] + [("", 0.4)] * 3 + [("Hello", 0.05)]), []

    def fresh():
        started.append(1)

        def stream(user):
            assert user.shape == (1280,)
            text, level = next(script)
            return np.full(1764, level, np.float32), text

        return stream

    session = VoiceChatSession(fresh)
    assert len(session.start().audio) == 1920
    frames = [session.step(QUIET) for _ in range(5)]
    assert [frame.notice for frame in frames] == ["", "", "", NOISE_NOTICE, ""]
    assert not frames[3].audio.any()  # the noise is not played
    assert all(frame.audio.shape == (1920,) and frame.audio.dtype == np.float32 for frame in frames)
    assert len(started) == 2 and "".join(frame.text for frame in frames) == "Hi Hello"


def test_turns_are_separated_by_a_space():
    texts = ["Yes", ".", *[""] * 6, "No", "pe", " way"]
    session = VoiceChatSession(lambda: lambda user, script=iter(texts): (np.zeros(1764, np.float32), next(script)))
    assert "".join(session.step(QUIET).text for _ in texts) == "Yes. Nope way"


@pytest.fixture
def chat(monkeypatch):
    fake = FakeBackend()
    fake.sample_rate, fake.loads = 24_000, []
    monkeypatch.setattr(VoiceChatBackend, "load", lambda model=None, bits=8: fake.loads.append((model, bits)) or fake)
    monkeypatch.setattr(models, "is_downloaded", lambda model: True)
    monkeypatch.setattr(cli, "_memory_gb", lambda: 64)
    return fake


def test_run(chat, helper, capsys):  # noqa: F811
    assert cli.main(["run", "voicechat"]) == 0
    output = capsys.readouterr().out
    assert chat.loads == [(None, 8)] and "8-bit" in output and VOICECHAT.note in output
    voice, card, _ = chat.requests[0]
    assert voice is None and card.startswith("You are an AI voice assistant") and card.isascii()


def test_notices_reach_the_user(chat, helper, monkeypatch, paths, capsys):  # noqa: F811
    session = VoiceChatSession(lambda: lambda user: (np.full(1764, 0.4, np.float32), ""))
    helper.blocks, helper.block_size, chat.frame_samples = 4, 1920, 1920
    chat.session = lambda *_: session
    assert cli.main(["run", "voicechat"]) == 0
    assert NOISE_NOTICE in capsys.readouterr().out


@pytest.mark.parametrize(
    "options, message",
    [(["--voice", "voice.wav"], "one voice of its own"), (["--bits", 16], "only 8"), (["--card", "card.txt"], "ASCII")],
)
def test_options_it_lacks_fail_before_the_microphone(folder, chat, helper, capsys, options, message):  # noqa: F811
    (folder / "card.txt").write_text("You are Zoë.")
    assert cli.main(["run", "voicechat", *map(str, options)]) == 1
    assert message in capsys.readouterr().err and helper.log == [] and chat.loads == []


def test_warns_on_a_small_mac(chat, helper, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(cli, "_memory_gb", lambda: 16)
    assert cli.main(["run", "voicechat"]) == 0
    assert "32 GB" in capsys.readouterr().out
