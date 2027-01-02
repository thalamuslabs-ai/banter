import subprocess
import sys
from importlib import metadata

import pytest

from banter import cli

SCRIPT = """
import sys
import banter.cli
try:
    banter.cli.main(sys.argv[1:])
except SystemExit as stop:
    assert stop.code == 0
assert "mlx" not in sys.modules and "mlx.core" not in sys.modules
"""


@pytest.mark.parametrize("command", [[], ["run"], ["infer"], ["list"]])
def test_help_does_not_import_mlx(command):
    result = subprocess.run([sys.executable, "-c", SCRIPT, *command, "--help"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "usage: banter" in result.stdout


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out == f"banter {metadata.version('banter-voice')}\n"
