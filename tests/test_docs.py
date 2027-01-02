"""The documentation must cover what the code does. Runs without the model packages."""

import dataclasses
import inspect
import json
import re
from importlib import resources
from pathlib import Path

import pytest

from banter import cli
from banter.live import LiveResult
from banter.memory import MemoryMeter
from banter.models import HARU
from banter.timing import FrameTimings

DOCS = Path(__file__).resolve().parent.parent / "docs"
COMMANDS = next(action.choices for action in cli.build_parser()._actions if isinstance(action.choices, dict))


def read(page):
    return (DOCS / page).read_text(encoding="utf-8")


def test_every_command_has_a_section():
    assert re.findall(r"^## `banter (\w+)`", read("cli.mdx"), re.M) == list(COMMANDS)


@pytest.mark.parametrize("command", COMMANDS)
def test_options_match(command):
    section = re.search(rf"^## `banter {command}`.*?(?=^## )", read("cli.mdx"), re.M | re.S).group()
    options = {name for action in COMMANDS[command]._actions for name in action.option_strings if name.startswith("--")}
    assert set(re.findall(r"--[a-z][a-z-]*", section)) == options - {"--help"}


def test_report_fields_match(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.metadata, "version", lambda name: "1")
    path = tmp_path / "report.json"
    cli._write_report(path, HARU, None, 8, 1, "", {})
    fields = set(json.loads(path.read_text())) | set(FrameTimings(1).report()) | {"realtime"}
    fields |= {field.name for field in dataclasses.fields(LiveResult)} - {"timings"}
    fields |= set(re.findall(r'"(\w+)":', inspect.getsource(MemoryMeter.report)))
    cells = re.findall(r"^\| (`.*?) \|", read("reports.mdx"), re.M)
    assert set(re.findall(r"`(\w+)`", " ".join(cells))) == fields


def test_default_character_matches():
    card = (resources.files("banter") / "assets" / "card_en.txt").read_text(encoding="utf-8").strip()
    assert card in read("voices-and-characters.mdx")
