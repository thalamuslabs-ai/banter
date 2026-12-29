"""Starts the audio helper and speaks its protocol, described in native/banter-audio/main.swift."""

from __future__ import annotations

import json
import subprocess
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio import SAMPLE_RATE

BINARY = Path(__file__).parent / "bin" / "banter-audio"
BLOCK = np.dtype([("queued", "<u4"), ("underrun", "<u4"), ("audio", "<f4", 480)])
BLOCK_MS = 1000 * 480 / SAMPLE_RATE
START_SECONDS = 10


class HelperError(Exception):
    """The microphone and speakers cannot be used, with a message for the user."""


@dataclass(frozen=True)
class MicBlock:
    audio: np.ndarray  # 480 float32 samples
    queued_ms: float  # reply audio waiting to be played
    underrun_ms: float  # total silence inserted because a reply was late


class AudioHelper:
    """The microphone and speakers. Entering starts them, leaving stops them."""

    def __init__(self, command: list[str] | None = None):
        self._command = command or [str(BINARY)]
        self._changed = threading.Condition()
        self._blocks: deque[bytes] = deque()
        self._newest = bytes(BLOCK.itemsize)
        self._ended = False
        self._events: deque[dict] = deque()
        self._error: dict | None = None

    def check(self) -> None:
        """Ask for microphone access, waiting for the user's answer if macOS shows a prompt."""
        process = self._start("--check", stdin=subprocess.DEVNULL)
        with process:
            try:
                self._read_events(process)
            except BaseException:
                process.kill()
                raise
        if process.returncode:
            raise self._failure(process.returncode)

    def __enter__(self) -> AudioHelper:
        self._process = self._start(stdin=subprocess.PIPE)
        self._threads = [
            threading.Thread(target=work, args=(self._process,), daemon=True)
            for work in (self._read_blocks, self._read_events)
        ]
        for thread in self._threads:
            thread.start()
        try:
            self._wait_for_block(START_SECONDS)  # devices can take a second or more to start
        except BaseException:
            self._stop()
            raise
        return self

    def __exit__(self, *_) -> None:
        self._stop()

    def read(self, timeout: float = 8.0) -> MicBlock:
        """The next 20 ms from the microphone. The default allows for a slow change of devices."""
        self._wait_for_block(timeout)
        block = np.frombuffer(self._blocks.popleft(), BLOCK)[0]
        return MicBlock(
            audio=block["audio"].astype(np.float32),
            queued_ms=1000 * int(block["queued"]) / SAMPLE_RATE,
            underrun_ms=1000 * int(block["underrun"]) / SAMPLE_RATE,
        )

    def pending_ms(self) -> float:
        """Microphone audio that arrived but was not read yet."""
        return len(self._blocks) * BLOCK_MS

    def queued_ms(self) -> float:
        """Reply audio waiting to be played now. In a backlog, the blocks being read hold older numbers."""
        return 1000 * int(np.frombuffer(self._newest, BLOCK)[0]["queued"]) / SAMPLE_RATE

    def play(self, audio: np.ndarray) -> None:
        """Add mono audio to the end of the playback queue."""
        try:
            self._process.stdin.write(audio.astype("<f4").tobytes())
            self._process.stdin.flush()
        except OSError as error:
            raise self._crashed() from error

    def events(self) -> list[dict]:
        """Events since the last call, such as a change of devices."""
        return [self._events.popleft() for _ in range(len(self._events))]

    def _start(self, *options: str, stdin: int) -> subprocess.Popen:
        try:
            return subprocess.Popen(
                [*self._command, *options],
                stdin=stdin,
                stdout=subprocess.PIPE if stdin == subprocess.PIPE else subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                process_group=0,  # Ctrl-C reaches Python only, which then stops the helper
            )
        except FileNotFoundError as error:
            raise HelperError(f"the audio helper is missing: {self._command[0]}\nBuild it with native/build.sh") from error

    def _stop(self) -> None:
        self._process.kill()
        self._process.wait()
        for thread in self._threads:
            thread.join()
        for pipe in (self._process.stdin, self._process.stdout, self._process.stderr):
            try:
                pipe.close()
            except OSError:
                pass  # audio that was never sent

    # Two threads empty the helper's pipes, so it never waits for Python.

    def _read_blocks(self, process: subprocess.Popen) -> None:
        while len(data := process.stdout.read(BLOCK.itemsize)) == BLOCK.itemsize:
            with self._changed:
                self._blocks.append(data)
                self._newest = data
                self._changed.notify()
        with self._changed:
            self._ended = True
            self._changed.notify()

    def _read_events(self, process: subprocess.Popen) -> None:
        for line in process.stderr:
            try:
                event = json.loads(line)
                name = event["event"]
            except (ValueError, TypeError, KeyError):
                continue  # macOS writes its own messages here too
            if name == "error":
                self._error = event
            self._events.append(event)

    def _wait_for_block(self, timeout: float) -> None:
        with self._changed:
            self._changed.wait_for(lambda: self._blocks or self._ended, timeout)
            if self._blocks:
                return
            ended = self._ended
        if ended:
            raise self._crashed()
        raise HelperError(f"no audio from the microphone for {timeout:g} seconds")

    def _crashed(self) -> HelperError:
        """Why the running helper ended. Its last message can arrive just after its audio ends."""
        try:
            code = self._process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            code = None
        self._threads[1].join(timeout=0.5)
        return self._failure(code)

    def _failure(self, exit_code: int | None) -> HelperError:
        error = self._error or {}
        if error.get("code") == "mic_denied":
            return HelperError(
                "microphone access is off. Allow it for your terminal app in "
                "System Settings > Privacy & Security > Microphone, then try again."
            )
        if error.get("code") == "no_device":
            return HelperError("no microphone found")
        if error:
            return HelperError(f"the audio helper failed: {error.get('message')}")
        return HelperError(f"the audio helper stopped unexpectedly (exit code {exit_code})")
