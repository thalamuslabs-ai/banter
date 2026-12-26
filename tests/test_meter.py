import io

from banter.meter import Meter


class Terminal(io.StringIO):
    def isatty(self):
        return True


def screen(output):
    """What a terminal shows after printing ``output``, for the few codes the meter uses."""
    rows, row, column, i = [""], 0, 0, 0
    while i < len(output):
        if output.startswith("\x1b[K", i):
            rows[row] = rows[row][:column]
            i += 3
        elif output.startswith("\x1b[1A", i):
            row -= 1
            i += 4
        else:
            char = output[i]
            i += 1
            if char == "\r":
                column = 0
            elif char == "\n":
                row, column = row + 1, 0
                if row == len(rows):
                    rows.append("")
            else:
                rows[row] = rows[row][:column].ljust(column) + char + rows[row][column + 1 :]
                column += 1
    return rows


def test_meter_is_quiet_when_not_a_terminal():
    stream = io.StringIO()
    meter = Meter(133, stream)
    meter.update(50, 80, "Hello")
    meter.update(50, 80, " there")
    meter.notice("Low Power Mode is on")
    meter.update(50, 80, "Yes")
    meter.close()
    assert stream.getvalue() == "Hello there\n[Low Power Mode is on]\nYes\n"


def test_status_stays_below_the_words():
    stream = Terminal()
    meter = Meter(133, stream)
    for ms, text in [(40, "Hello"), (60, ""), (50, " there")]:
        meter.update(ms, 85, text)
    words, status = screen(stream.getvalue())
    assert words == "Hello there"
    for part in ("50 ms", "p50 50", "p99 60", "budget 133", "delay 85 ms"):
        assert part in status


def test_notice_goes_between_words():
    stream = Terminal()
    meter = Meter(133, stream)
    meter.update(40, 85, "One")
    meter.notice("Careful")
    meter.update(40, 85, " two")
    meter.close()
    assert [row for row in screen(stream.getvalue()) if row] == ["One", "[Careful]", "two"]


def test_long_text_wraps_at_words(monkeypatch):
    monkeypatch.setenv("COLUMNS", "12")
    stream = Terminal()
    meter = Meter(133, stream)
    for word in ["alpha", " beta", " gamma", " delta"]:
        meter.update(40, 85, word)
    meter.close()
    rows = [row for row in screen(stream.getvalue()) if row]
    assert rows == ["alpha beta", "gamma delta"] and all(len(row) < 12 for row in rows)
