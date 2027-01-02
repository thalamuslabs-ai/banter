"""Choosing a model, and asking before it is downloaded."""

import io

import pytest

from banter import cli, models
from banter.models import HARU, MODELS
from test_cli_infer import backend, infer, paths  # noqa: F401 (fixtures)
from test_cli_run import folder, helper, run  # noqa: F401 (fixtures)


@pytest.fixture
def missing(monkeypatch, backend):  # noqa: F811
    monkeypatch.setattr(models, "is_downloaded", lambda model: False)


@pytest.fixture
def answer(monkeypatch):
    def type_in(text, terminal=True):
        stdin = io.StringIO(text)
        stdin.isatty = lambda: terminal
        monkeypatch.setattr("sys.stdin", stdin)

    return type_in


def cache(folder, files):  # noqa: F811
    snapshot = folder / f"models--{HARU.repo.replace('/', '--')}" / "snapshots" / HARU.revision
    snapshot.mkdir(parents=True)
    for file in files:
        (snapshot / file).touch()


@pytest.mark.parametrize("files, expected", [(HARU.files, True), (HARU.files[:-1], False), ((), False)])
def test_downloaded_means_every_file(tmp_path, monkeypatch, files, expected):
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_CACHE", str(tmp_path))
    cache(tmp_path, files)
    assert models.is_downloaded(HARU) is expected


def test_run_takes_a_model_name(folder, backend, helper, capsys):  # noqa: F811
    assert run("haru") == 0
    assert backend.loads and "Haru-4B" in capsys.readouterr().out


def test_unknown_model_names_the_known_ones(folder, backend, helper, capsys):  # noqa: F811
    with pytest.raises(SystemExit) as stop:
        run("parrot")
    assert stop.value.code == 2 and "haru" in capsys.readouterr().err
    assert helper.log == [] and backend.loads == []


def test_infer_takes_a_model_name(paths, backend):  # noqa: F811
    assert infer(paths, "--model", "haru") == 0
    assert backend.loads == [(None, 8)]


def test_infer_still_takes_a_folder_without_asking(paths, backend, missing):  # noqa: F811
    assert infer(paths, "--model", paths) == 0
    assert backend.loads == [(str(paths), 8)]


@pytest.mark.parametrize("text", ["\n", "y\n", "Yes\n"])
def test_downloads_after_a_yes(folder, backend, helper, missing, answer, capsys, text):  # noqa: F811
    answer(text)
    assert run() == 0
    output = capsys.readouterr().out
    assert backend.loads and "10.5 GB" in output and "banter list" in output


@pytest.mark.parametrize("text", ["n\n", "what\n", ""])
def test_does_not_download_otherwise(folder, backend, helper, missing, answer, capsys, text):  # noqa: F811
    answer(text)
    assert run() == 1
    assert backend.loads == [] and "not downloaded" in capsys.readouterr().err


def test_scripts_are_told_about_yes(paths, backend, missing, answer, capsys):  # noqa: F811
    answer("y\n", terminal=False)
    assert infer(paths) == 1
    assert backend.loads == [] and "--yes" in capsys.readouterr().err


def test_yes_skips_the_question(paths, backend, missing, answer):  # noqa: F811
    answer("", terminal=False)
    assert infer(paths, "--yes") == 0
    assert backend.loads == [(None, 8)]


@pytest.mark.parametrize("downloaded, word", [(True, "yes"), (False, "no")])
def test_list(monkeypatch, capsys, downloaded, word):
    monkeypatch.setattr(models, "is_downloaded", lambda model: downloaded)
    assert cli.main(["list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    for model in MODELS.values():
        row = next(line for line in lines if line.startswith(model.name))
        assert model.title in row and f"{model.download_gb:g} GB" in row and f" {word}" in row
        assert any(model.limits in line for line in lines)
    assert sum("(default)" in line for line in lines) == 1
