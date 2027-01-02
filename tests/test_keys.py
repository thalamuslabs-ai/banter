import io
import os
import pty
import termios
import time

import pytest

from banter.keys import Keys


@pytest.fixture
def terminal():
    """Our end of a terminal, and the program's end."""
    ours, theirs = pty.openpty()
    with open(theirs) as stream:
        yield ours, stream
    os.close(ours)


def press(keys, terminal, typed, key="R"):
    os.write(terminal, typed)
    for _ in range(100):  # until it arrives
        if keys.pressed(key):
            return True
        time.sleep(0.002)
    return False


def test_a_key_counts_once_and_without_return(terminal):
    ours, stream = terminal
    with Keys(stream) as keys:
        assert not keys.pressed("R")
        assert press(keys, ours, b"r") and not keys.pressed("R")
        assert press(keys, ours, b"xR")
        assert not press(keys, ours, b"x")


def test_the_terminal_is_as_before(terminal):
    _, stream = terminal
    before = termios.tcgetattr(stream)
    with pytest.raises(KeyboardInterrupt):
        with Keys(stream):
            during = termios.tcgetattr(stream)[3]
            assert not during & termios.ECHO and during & termios.ISIG  # Ctrl-C still works
            raise KeyboardInterrupt
    assert termios.tcgetattr(stream) == before


def test_without_a_terminal_no_key_is_pressed():
    with Keys(io.StringIO("r")) as keys:
        assert not keys.available and not keys.pressed("R")
