"""The ``banter`` command. Nothing here imports MLX until a model is needed."""

from __future__ import annotations

import argparse
import json
import math
import os
import secrets
import signal
import sys
from importlib import metadata, resources
from pathlib import Path

import numpy as np

from . import models
from .audio import AudioError, load_user_audio, load_voice
from .backends.base import Backend
from .backends.haru import HaruBackend
from .backends.voicechat import VoiceChatBackend
from .helper import AudioHelper, HelperError
from .infer import run
from .keys import Keys
from .live import converse
from .memory import MemoryMeter
from .meter import Meter
from .models import DEFAULT, HARU, MODELS, VOICECHAT, Model

PACKAGE = "banter-voice"  # the name on PyPI; "banter" was taken
BUILT_IN_VOICE = Path(__file__).parent / "assets" / "voice_en.wav"  # donated under CC0, see docs/voices-and-characters.mdx
FULL_PRECISION_GB = 32  # a first guess: 16-bit Haru needs about 13 GB, and other apps need room too

BACKENDS = {HARU.name: HaruBackend, VOICECHAT.name: VoiceChatBackend}
ALL_BITS = sorted({bits for model in MODELS.values() for bits in model.bits})


class CommandError(Exception):
    """A problem to show the user as one message, without a traceback."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="banter", description="Talk to full-duplex voice models on your Mac.")
    parser.add_argument("--version", action="version", version=f"banter {metadata.version(PACKAGE)}")
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")

    live = commands.add_parser("run", help="talk to the model through your microphone and speakers")
    live.add_argument("model", nargs="?", choices=MODELS, default=DEFAULT.name, help=f"which model (default: {DEFAULT.name}); see banter list")
    live.add_argument("--voice", type=Path, help="clip of the voice the model speaks with (default: the built-in voice)")
    live.add_argument(
        "--bits", type=int, choices=ALL_BITS,
        help=f"precision of the language model (default for Haru-4B: 16 with {FULL_PRECISION_GB} GB of memory or more, otherwise 8)",
    )
    live.add_argument("--card", type=Path, help="text file describing the character")
    live.add_argument("--seed", type=_seed, help="repeat the random choices of an earlier conversation (default: random)")
    live.add_argument("--minutes", type=_minutes, default=60, help="stop after this long (default: 60)")
    live.add_argument("--record", type=Path, metavar="WAV", help="save the conversation: you on the left, the model on the right")
    live.add_argument("--report", type=Path, metavar="JSON", help="write timing and memory numbers as JSON")
    live.add_argument("--yes", action="store_true", help="download the model without asking")
    live.set_defaults(command=run_command)

    infer = commands.add_parser("infer", help="play a recording to the model and save its reply")
    infer.add_argument("input", type=Path, help="recording of the user")
    infer.add_argument("output", type=Path, help="the model's reply (.wav)")
    infer.add_argument("--voice", type=Path, help="clip of the voice the model speaks with (default: the built-in voice)")
    infer.add_argument("--bits", type=int, choices=ALL_BITS, help="precision of the language model (default: the smallest the model has)")
    infer.add_argument("--model", default=DEFAULT.name, help=f"name from banter list, or a folder with Haru-4B weights (default: {DEFAULT.name})")
    infer.add_argument("--card", type=Path, help="text file describing the character")
    infer.add_argument("--seed", type=_seed, help="make the run repeatable")
    infer.add_argument("--realtime", action="store_true", help="feed the recording at the speed it was spoken")
    infer.add_argument("--stereo", action="store_true", help="write the user on the left and the model on the right")
    infer.add_argument("--report", type=Path, help="write timing and memory numbers as JSON")
    infer.add_argument("--yes", action="store_true", help="download the model without asking")
    infer.set_defaults(command=infer_command)

    listing = commands.add_parser("list", help="show the models you can use")
    listing.set_defaults(command=list_command)
    return parser


def _seed(text: str) -> int:
    if not (text.isascii() and text.isdigit() and int(text) < 2**64):
        raise argparse.ArgumentTypeError("must be a whole number between 0 and 2^64 - 1")
    return int(text)


def _minutes(text: str) -> float:
    try:
        minutes = float(text)
    except ValueError:
        minutes = math.nan
    if not (0 < minutes < math.inf):
        raise argparse.ArgumentTypeError("must be a number above 0")
    return minutes


def list_command(args: argparse.Namespace) -> None:
    print(f"{'NAME':<12}{'MODEL':<26}{'DOWNLOAD':<11}ON THIS MAC")
    for model in MODELS.values():
        default = "  (default)" if model is DEFAULT else ""
        here = "yes" if models.is_downloaded(model) else "no"
        print(f"{model.name:<12}{model.title:<26}{f'{model.download_gb:g} GB':<11}{here}{default}")
        print(f"{'':<12}Know its limits: {model.limits}")


def _confirm_download(model: Model, yes: bool) -> None:
    """Ask before a large download. Returns only if the model is here or may be downloaded."""
    if yes or models.is_downloaded(model):
        return
    print(f"{model.title} is not on this Mac yet. To see all models: banter list")
    if not sys.stdin.isatty():
        raise CommandError(f"{model.title} was not downloaded ({model.download_gb:g} GB). Add --yes to allow it.")
    print(f"Download {model.download_gb:g} GB? [Y/n] ", end="", flush=True)
    answer = sys.stdin.readline()  # empty after Ctrl-D, unlike a plain Return
    if answer.strip().lower() not in ("", "y", "yes") or not answer:
        raise CommandError(f"{model.title} was not downloaded")


def run_command(args: argparse.Namespace) -> None:
    model = MODELS[args.model]
    _check_outputs(args.record, args.report, [args.voice, args.card])
    _check_bits(model, args.bits)
    voice = _read_voice(args.voice, model)
    card = _read_card(args.card, model)
    helper = AudioHelper()
    helper.check()  # before the slow model load
    _confirm_download(model, args.yes)

    bits = args.bits or model.bits[-1 if _memory_gb() >= FULL_PRECISION_GB else 0]
    seed = secrets.randbelow(2**32) if args.seed is None else args.seed
    settings = f"{bits}-bit, seed {seed}"
    memory = MemoryMeter()
    if _memory_gb() < model.memory_gb:
        print(f"{model.title} may not run well here: it is meant for Macs with {model.memory_gb} GB of memory or more")
    print(f"Loading {model.title}, {settings}...", flush=True)
    backend = _load_backend(model, None, bits)
    memory.loaded()

    text = []
    keys = Keys()
    buttons = "  [R] start fresh  [Ctrl-C] stop" if keys.available else ""
    meter = Meter(backend.budget_ms, sys.stdout, buttons)
    recording = Recording(args.record, backend.sample_rate) if args.record else None

    def on_frame(user, frame, delay_ms):
        if text:
            meter.update(frame.ms, delay_ms, frame.text)
        else:  # frame 0: its time includes the prompt
            if model.note:
                meter.notice(model.note)
            fresh = "R to start fresh, or " if keys.available else ""
            meter.notice(f"Listening. Press {fresh}Ctrl-C to stop")
        text.append(frame.text)
        if recording:
            recording.add(user, frame.audio)

    # Pausing would leave the microphone on: the helper has its own process group. So Ctrl-Z works like Ctrl-C.
    pause = signal.signal(signal.SIGTSTP, signal.default_int_handler)
    try:
        session = backend.session(voice, card, seed)
        with keys:
            result = converse(session, backend, helper, on_frame, meter.notice, args.minutes * 60, keys)
    finally:
        signal.signal(signal.SIGTSTP, pause)
        meter.close()
        if recording:
            recording.close()

    timings = result.timings.report()
    if args.report:
        live = {name: getattr(result, name) for name in (
            "underrun_ms", "early_underrun_ms", "delay_ms", "dropped_mic_ms", "stopped_by")}
        _write_report(args.report, model, None, bits, seed, "".join(text).strip(), {**live, **timings, **memory.report()})
    _print_timings(timings)
    if args.record:
        print(f"Conversation saved to {args.record}")
    print(f"If it sounded bad, note these settings: {settings}")


class Recording:
    """Writes a conversation to disk as it happens, with both sides as they sounded together."""

    def __init__(self, path: Path, sample_rate: int):
        import soundfile as sf

        self._file = sf.SoundFile(path, "w", sample_rate, channels=2)
        self._waiting = np.zeros(0, np.float32)

    def add(self, user: np.ndarray, reply: np.ndarray) -> None:
        # A user frame is spoken while the model's previous frame plays.
        if len(user):
            self._file.write(np.stack([user, self._waiting], axis=1))
        self._waiting = reply

    def close(self) -> None:
        self._file.close()


def _memory_gb() -> float:
    return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30


def infer_command(args: argparse.Namespace) -> None:
    import soundfile as sf

    # Everything that can be wrong with the arguments is checked before the slow model load.
    _check_outputs(args.output, args.report, [args.input, args.voice, args.card])
    folder = None if args.model in MODELS else args.model  # only Haru-4B can be loaded from one
    model = HARU if folder else MODELS[args.model]
    _check_bits(model, args.bits)
    bits = args.bits or model.bits[0]
    if folder and not Path(folder).expanduser().is_dir():
        raise CommandError(f"no such model or folder: {folder}")
    user = load_user_audio(args.input)
    voice = _read_voice(args.voice, model)
    card = _read_card(args.card, model)

    if not folder:
        _confirm_download(model, args.yes)
    memory = MemoryMeter()
    print(f"Loading {folder or model.title}...", flush=True)
    backend = _load_backend(model, folder, bits)
    memory.loaded()

    result = run(backend.session(voice, card, args.seed), backend, user, args.realtime)
    audio = result.reply
    if args.stereo:
        audio = np.stack([np.pad(user, (0, len(audio) - len(user))), audio], axis=1)
    sf.write(args.output, audio, backend.sample_rate)

    text = "".join(frame.text for frame in result.frames).strip()
    timings = result.timings.report()
    if args.report:
        extra = {"realtime": args.realtime, **timings, **memory.report()}
        _write_report(args.report, model, folder, bits, args.seed, text, extra)
    _print_timings(timings)
    print(f"Reply saved to {args.output}")
    print(text)
    for number, frame in enumerate(result.frames):
        if frame.notice:
            print(f"[{number * backend.frame_samples / backend.sample_rate:.0f} s: {frame.notice}]")


def _write_report(path: Path, model: Model, folder: str | None, bits: int, seed: int | None, text: str, extra: dict) -> None:
    info = {
        "model": folder or model.repo,
        "revision": None if folder else model.revision,
        "versions": {name: metadata.version(name) for name in (PACKAGE, model.package, "mlx")},
        "bits": bits,
        "seed": seed,
        "text": text,
    }
    path.write_text(json.dumps({**info, **extra}, indent=2, ensure_ascii=False) + "\n")


def _print_timings(timings: dict) -> None:
    if timings["frames"]:
        print(
            f"{timings['frames']} frames: p50 {timings['p50']:.1f} ms, p99 {timings['p99']:.1f} ms, "
            f"budget {timings['budget_ms']:.0f} ms, missed {timings['miss_rate']:.1%}"
        )


def _check_outputs(audio: Path | None, report: Path | None, inputs: list[Path | None]) -> None:
    if audio and audio.suffix.lower() != ".wav":
        raise CommandError(f"the output must be a .wav file: {audio}")
    outputs = [path for path in (audio, report) if path]
    for path in outputs:
        if not path.parent.is_dir():
            raise CommandError(f"no such folder: {path.parent}")
        if path.is_dir() or not os.access(path if path.exists() else path.parent, os.W_OK):
            raise CommandError(f"cannot write to {path}")
        for source in inputs:
            if source and path.exists() and source.exists() and path.samefile(source):
                raise CommandError(f"{path} would overwrite an input file")
    if audio and report and audio.resolve() == report.resolve():
        raise CommandError(f"the report would overwrite the audio: {audio}")


def _check_bits(model: Model, bits: int | None) -> None:
    if bits and bits not in model.bits:
        raise CommandError(f"{model.title} cannot use --bits {bits}, only {' or '.join(map(str, model.bits))}")


def _read_voice(path: Path | None, model: Model) -> np.ndarray | None:
    if model.takes_voice:
        return load_voice(path or BUILT_IN_VOICE)
    if path:
        raise CommandError(f"{model.title} has one voice of its own, so it cannot use --voice")
    return None


def _read_card(path: Path | None, model: Model) -> str:
    if path is None:
        return (resources.files("banter") / "assets" / model.card).read_text(encoding="utf-8").strip()
    try:
        card = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as error:
        raise CommandError(f"cannot read the card {path}: {error}") from error
    if model.ascii_card and not card.isascii():
        odd = next(letter for letter in card if not letter.isascii())
        raise CommandError(f"{model.title} needs a card in plain ASCII text, without characters such as {odd}")
    return card


def _load_backend(model: Model, folder: str | None, bits: int) -> Backend:
    try:
        return BACKENDS[model.name].load(model=folder, bits=bits)
    # The Hub client, its HTTP library, MLX and the tokenizer share no base class for their errors.
    except Exception as error:
        reason = (str(error).strip() or type(error).__name__).splitlines()[0]
        raise CommandError(f"cannot load the model: {reason}") from error


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.command(args)
    except (CommandError, AudioError, HelperError) as error:
        print(f"banter: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nbanter: stopped", file=sys.stderr)
        return 130
    return 0
