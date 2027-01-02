"""The terminal view of a conversation: the model's words, and a status line below them."""

from __future__ import annotations

import shutil
from typing import TextIO

from .timing import FrameTimings

ERASE = "\r\x1b[K"
UP = "\x1b[1A\r"


class Meter:
    """In a terminal the cursor rests on the row of words being written, with the status on the next row.

    Elsewhere, such as in a file, only words and notices are written.
    """

    def __init__(self, budget_ms: float, stream: TextIO, buttons: str = ""):
        self._timings = FrameTimings(budget_ms)
        self._stream = stream
        self._buttons = buttons  # which keys do what, shown after the status
        self._terminal = stream.isatty()
        self._words = ""
        self._status = ""

    def update(self, ms: float, queued_ms: float, text: str) -> None:
        self._timings.record(ms)
        if not self._terminal:
            self._words += text
            self._write(text)
            return
        p50, p99 = self._timings.percentile(0.5), self._timings.percentile(0.99)
        self._status = (
            f"{ms:.0f} ms  p50 {p50:.0f}  p99 {p99:.0f}  budget {self._timings.budget_ms:.0f}  delay {queued_ms:.0f} ms"
            f"{self._buttons}"
        )
        width = shutil.get_terminal_size().columns - 1
        first, *rest = (self._words + text).split("\n")
        self._words = first
        for line in rest:
            self._wrap(width)
            self._finish_row()
            self._words = line
        self._wrap(width)
        self._write(f"{ERASE}{self._words}\n\x1b[K{self._status[:width]}{UP}")

    def notice(self, message: str) -> None:
        if self._words:
            self._finish_row()
        self._words = f"[{message}]"
        self._finish_row(new=not self._terminal)

    def close(self) -> None:
        """Leave the cursor on an empty row, without the status."""
        if self._words:
            self._finish_row()
        elif self._terminal:
            self._write(f"{ERASE}\n{ERASE}{UP}")

    def _wrap(self, width: int) -> None:
        while len(self._words) > width:
            cut = self._words.rfind(" ", 1, width + 1)
            rest = self._words[cut:].lstrip() if cut > 0 else self._words[width:]
            self._words = self._words[: cut if cut > 0 else width]
            self._finish_row()
            self._words = rest

    def _finish_row(self, new: bool = False) -> None:
        """Keep the current words on their row and move to the next one, which replaces the status."""
        if self._terminal:
            self._write(f"{ERASE}{self._words.strip()}\n\x1b[K")
        else:
            self._write(f"{self._words}\n" if new else "\n")
        self._words = ""

    def _write(self, text: str) -> None:
        self._stream.write(text)
        self._stream.flush()
