import numpy as np
import pytest
import soundfile as sf

from banter.audio import AudioError, load_user_audio, load_voice


def tone(seconds: float, rate: int = 24_000) -> np.ndarray:
    return (0.3 * np.sin(2 * np.pi * 220 * np.arange(int(seconds * rate)) / rate)).astype(np.float32)


def write(path, audio, rate=24_000):
    sf.write(path, audio, rate)
    return path


def test_stereo_48k_is_converted(tmp_path):
    right_only = np.stack([np.zeros(48_000, np.float32), tone(1, 48_000)], axis=1)
    audio = load_user_audio(write(tmp_path / "a.wav", right_only, 48_000))
    assert audio.shape == (24_000,) and audio.dtype == np.float32
    assert np.abs(audio).max() > 0.1


def test_empty_recording_is_an_error(tmp_path):
    with pytest.raises(AudioError, match="empty"):
        load_user_audio(write(tmp_path / "a.wav", np.zeros(0, np.float32)))


def test_m4a_error_gives_the_fix(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")  # no ffmpeg, as on a fresh Mac
    path = tmp_path / "my clip.m4a"
    path.write_bytes(b"not a format soundfile reads")
    with pytest.raises(AudioError) as error:
        load_user_audio(path)
    assert "afconvert -f WAVE -d LEI16@24000 -c 1" in str(error.value)
    assert f"'{path}'" in str(error.value)  # quoted, so it can be pasted


def test_missing_file_is_an_error(tmp_path):
    with pytest.raises(AudioError, match="nope.wav"):
        load_user_audio(tmp_path / "nope.wav")


def test_silent_voice_is_an_error(tmp_path):
    with pytest.raises(AudioError, match="3 seconds"):
        load_voice(write(tmp_path / "v.wav", np.zeros(5 * 24_000, np.float32)))


def test_short_voice_is_an_error(tmp_path):
    with pytest.raises(AudioError, match="3 seconds"):
        load_voice(write(tmp_path / "v.wav", tone(1)))


def test_long_voice_keeps_the_end(tmp_path):
    clip = tone(200)
    voice = load_voice(write(tmp_path / "v.wav", clip))
    assert len(voice) == 180 * 24_000
    np.testing.assert_allclose(voice[-1000:], clip[-1000:], atol=1e-3)


def test_unreadable_file_is_an_error(tmp_path):
    path = write(tmp_path / "a.wav", tone(1))
    path.chmod(0)
    with pytest.raises(AudioError, match="Permission denied") as error:
        load_user_audio(path)
    assert "afconvert" not in str(error.value)


def test_quiet_voice_error_says_so(tmp_path):
    with pytest.raises(AudioError, match=r"0\.0 seconds.*too quiet"):
        load_voice(write(tmp_path / "v.wav", 0.001 * tone(10)))


def test_silence_inside_a_voice_clip_does_not_count(tmp_path):
    clip = np.concatenate([tone(1), np.zeros(5 * 24_000, np.float32), tone(1)])
    with pytest.raises(AudioError, match=r"2\.0 seconds"):
        load_voice(write(tmp_path / "v.wav", clip))
