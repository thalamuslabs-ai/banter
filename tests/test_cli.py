import subprocess
import sys

SCRIPT = """
import sys
import banter.cli
try:
    banter.cli.main(["--help"])
except SystemExit as stop:
    assert stop.code == 0
assert "mlx" not in sys.modules and "mlx.core" not in sys.modules
"""


def test_help_does_not_import_mlx():
    result = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "usage: banter" in result.stdout
