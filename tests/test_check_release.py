"""The last check before an upload, which cannot be taken back."""

import runpy
from pathlib import Path

import pytest

check = runpy.run_path(str(Path(__file__).parents[1] / "scripts" / "check_release.py"))["check"]


@pytest.mark.parametrize("tag, version, notarized", [
    ("v0.1.0a1", "0.1.0a1", False),  # test versions may have an ad hoc signature
    ("v0.1.0rc1", "0.1.0rc1", False),
    ("v0.1.0", "0.1.0", True),
])
def test_good_releases(tag, version, notarized):
    check(tag, version, notarized)


@pytest.mark.parametrize("tag, version, notarized, message", [
    ("v0.1.0", "0.1.0", False, "notarized"),
    ("v0.1.0.post1", "0.1.0.post1", False, "notarized"),
    ("v0.1.1", "0.1.0", True, "does not match"),
    ("0.1.0a1", "0.1.0a1", False, "does not match"),
])
def test_bad_releases(tag, version, notarized, message):
    with pytest.raises(ValueError, match=message):
        check(tag, version, notarized)
