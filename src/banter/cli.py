"""The ``banter`` command. Nothing here imports MLX until a model is needed."""

from __future__ import annotations

import argparse
import json
import os
import sys
from importlib import metadata, resources
from pathlib import Path

import numpy as np

from .audio import AudioError, load_user_audio, load_voice
from .backends.haru import REPO, REVISION, HaruBackend
from .infer import run
from .memory import MemoryMeter


class CommandError(Exception):
    """A problem to show the user as one message, without a traceback."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="banter", description="Talk to full-duplex voice models on your Mac.")
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")

    infer = commands.add_parser("infer", help="play a recording to the model and save its reply")
    infer.add_argument("input", type=Path, help="recording of the user")
    infer.add_argument("output", type=Path, help="the model's reply (.wav)")
    infer.add_argument("--voice", type=Path, required=True, help="developer option: clip of the voice the model speaks with")
    infer.add_argument("--bits", type=int, choices=(8, 16), default=8, help="precision of the language model (default: 8)")
    infer.add_argument("--model", help="checkpoint directory (default: download Haru-4B)")
    infer.add_argument("--card", type=Path, help="text file describing the character")
    infer.add_argument("--seed", type=_seed, help="make the run repeatable")
    infer.add_argument("--realtime", action="store_true", help="feed the recording at the speed it was spoken")
    infer.add_argument("--stereo", action="store_true", help="write the user on the left and the model on the right")
    infer.add_argument("--report", type=Path, help="write timing and memory numbers as JSON")
    infer.set_defaults(command=infer_command)
    return parser


def _seed(text: str) -> int:
    if not (text.isascii() and text.isdigit() and int(text) < 2**64):
        raise argparse.ArgumentTypeError("must be a whole number between 0 and 2^64 - 1")
    return int(text)


def infer_command(args: argparse.Namespace) -> None:
    import soundfile as sf

    # Everything that can be wrong with the arguments is checked before the slow model load.
    _check_outputs(args)
    if args.model and not Path(args.model).expanduser().is_dir():
        raise CommandError(f"no such model folder: {args.model}")
    user = load_user_audio(args.input)
    voice = load_voice(args.voice)
    card = _read_card(args.card)

    memory = MemoryMeter()
    print("Loading the model (the first run downloads about 10.5 GB)...", flush=True)
    backend = _load_backend(args.model, args.bits)
    memory.loaded()

    result = run(backend.session(voice, card, args.seed), backend, user, args.realtime)
    audio = result.reply
    if args.stereo:
        audio = np.stack([np.pad(user, (0, len(audio) - len(user))), audio], axis=1)
    sf.write(args.output, audio, backend.sample_rate)

    text = "".join(frame.text for frame in result.frames).strip()
    timings = result.timings.report()
    if args.report:
        run_info = {
            "model": args.model or REPO,
            "revision": None if args.model else REVISION,
            "versions": {name: metadata.version(name) for name in ("banter", "haru-speech-mlx", "mlx")},
            "bits": args.bits,
            "seed": args.seed,
            "realtime": args.realtime,
            "text": text,
        }
        args.report.write_text(json.dumps({**run_info, **timings, **memory.report()}, indent=2, ensure_ascii=False) + "\n")
    if timings["frames"]:
        print(
            f"{timings['frames']} frames: p50 {timings['p50']:.1f} ms, p99 {timings['p99']:.1f} ms, "
            f"budget {timings['budget_ms']:.0f} ms, missed {timings['miss_rate']:.1%}"
        )
    print(f"Reply saved to {args.output}")
    print(text)


def _check_outputs(args: argparse.Namespace) -> None:
    if args.output.suffix.lower() != ".wav":
        raise CommandError(f"the output must be a .wav file: {args.output}")
    outputs = [path for path in (args.output, args.report) if path]
    for path in outputs:
        if not path.parent.is_dir():
            raise CommandError(f"no such folder: {path.parent}")
        if path.is_dir() or not os.access(path if path.exists() else path.parent, os.W_OK):
            raise CommandError(f"cannot write to {path}")
        for source in (args.input, args.voice, args.card):
            if source and path.exists() and source.exists() and path.samefile(source):
                raise CommandError(f"{path} would overwrite an input file")
    if len(outputs) == 2 and outputs[0].resolve() == outputs[1].resolve():
        raise CommandError(f"the report would overwrite the reply: {args.output}")


def _read_card(path: Path | None) -> str:
    if path is None:
        return (resources.files("banter") / "assets" / "card_en.txt").read_text(encoding="utf-8").strip()
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as error:
        raise CommandError(f"cannot read the card {path}: {error}") from error


def _load_backend(model: str | None, bits: int) -> HaruBackend:
    try:
        return HaruBackend.load(model=model, bits=bits)
    # The Hub client, its HTTP library, MLX and the tokenizer share no base class for their errors.
    except Exception as error:
        reason = (str(error).strip() or type(error).__name__).splitlines()[0]
        raise CommandError(f"cannot load the model: {reason}") from error


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.command(args)
    except (CommandError, AudioError) as error:
        print(f"banter: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nbanter: stopped", file=sys.stderr)
        return 130
    return 0
