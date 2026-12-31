"""Checks that a tag may be released. Usage: python scripts/check_release.py TAG [--notarized]"""

import re
import sys
import tomllib
from pathlib import Path


def check(tag: str, version: str, notarized: bool) -> None:
    if tag != f"v{version}":
        raise ValueError(f"the tag {tag} does not match the version {version} in pyproject.toml")
    if not notarized and not re.search(r"(a|b|rc|\.dev)\d+$", version):
        raise ValueError(f"{version} is not a test version, so the audio helper must be notarized")


if __name__ == "__main__":
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    try:
        check(sys.argv[1], project["version"], "--notarized" in sys.argv[2:])
    except ValueError as error:
        sys.exit(f"cannot release: {error}")
    print(f"ok to release {project['version']}")
