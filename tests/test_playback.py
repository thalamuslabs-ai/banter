import numpy as np

from banter.playback import PlaybackBuffer

RATE = 24_000


def block(level):
    """20 ms at a constant level."""
    return np.full(480, level, np.float32)


def test_lead_in_is_silence_of_the_starting_delay():
    silence = PlaybackBuffer(RATE, start_ms=80).lead_in()
    assert silence.dtype == np.float32
    np.testing.assert_array_equal(silence, np.zeros(1920))


def test_trim_keeps_audio_below_the_limit():
    audio = np.zeros(3200, np.float32)
    np.testing.assert_array_equal(PlaybackBuffer(RATE).trim(audio, queued_ms=399), audio)


def test_trim_drops_only_silence():
    # -45 dBFS is 0.0056
    audio = np.concatenate([block(0.1), block(0.005), block(0.2), block(0.0), block(0.006)])
    trimmed = PlaybackBuffer(RATE).trim(audio, queued_ms=500)
    np.testing.assert_array_equal(trimmed, np.concatenate([block(0.1), block(0.2), block(0.006)]))


def test_trim_handles_a_frame_that_is_not_whole_blocks():
    audio = np.concatenate([block(0.0), np.full(320, 0.1, np.float32)])
    np.testing.assert_array_equal(PlaybackBuffer(RATE).trim(audio, queued_ms=500), audio[480:])
    assert len(PlaybackBuffer(RATE).trim(np.zeros(3200, np.float32), queued_ms=500)) == 0
