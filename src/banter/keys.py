"""Single keys pressed in the terminal during a conversation."""

from __future__ import annotations

import os
import select
import sys


class Keys:
    """While in use, keys arrive at once, without Return, and are not shown. Ctrl-C works as usual.

    Without a terminal, such as with input from a file, no key is ever pressed.
    """

    def __init__(self, stream=None):
        stream = stream or sys.stdin
        self.available = stream.isatty()
        try:
            self._file = stream.fileno()
        except OSError:  # not a real file
            self.available = False

    def __enter__(self) -> Keys:
        if self.available:
            import termios
            import tty

            self._before = termios.tcgetattr(self._file)
            tty.setcbreak(self._file)
        return self

    def __exit__(self, *_) -> None:
        if self.available:
            import termios

            termios.tcsetattr(self._file, termios.TCSAFLUSH, self._before)  # forgets keys nobody has read

    def pressed(self, key: str) -> bool:
        """Whether ``key`` was pressed since the last call. Forgets all other keys."""
        typed = b""
        while self.available and select.select([self._file], [], [], 0)[0]:
            new = os.read(self._file, 1024)
            if not new:  # the terminal is gone
                self.available = False
            typed += new
        return key.lower().encode() in typed.lower()
