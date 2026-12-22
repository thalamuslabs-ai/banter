"""The ``banter`` command. Nothing here imports MLX until a model is needed."""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(prog="banter", description="Talk to full-duplex voice models on your Mac.")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
