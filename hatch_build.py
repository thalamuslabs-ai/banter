"""Puts the prebuilt audio helper in the wheel. Git ignores it, so hatchling would leave it out."""

import os
import subprocess
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

HELPER = "banter/bin/banter-audio"


class HelperHook(BuildHookInterface):
    def initialize(self, version, build_data):
        if version == "editable":  # `uv sync` must work before the helper is built
            return
        helper = Path(self.root, "src", HELPER)
        if not os.access(helper, os.X_OK):
            raise RuntimeError("the audio helper is missing or cannot run: run native/build.sh first")
        sources = [path for path in Path(self.root, "native").rglob("*") if path.is_file()]
        if any(path.stat().st_mtime > helper.stat().st_mtime for path in sources):
            raise RuntimeError("the audio helper is older than its source: run native/build.sh again")
        subprocess.run(["codesign", "--verify", "--strict", helper], check=True)
        build_data["force_include"][str(helper)] = HELPER
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-macosx_14_0_arm64"
