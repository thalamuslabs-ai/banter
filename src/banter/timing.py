"""Per-frame timing against a model's real-time budget."""

from __future__ import annotations

import math
from bisect import insort


class FrameTimings:
    """Compute times of the frames of one run, in milliseconds."""

    def __init__(self, budget_ms: float):
        self.budget_ms = budget_ms
        self._ms: list[float] = []  # sorted, so a live meter can ask for percentiles on every frame

    def record(self, ms: float) -> None:
        insort(self._ms, ms)

    def percentile(self, p: float) -> float:
        """Nearest-rank percentile, ``0 < p <= 1``."""
        if not self._ms:
            raise ValueError("no frames recorded")
        return self._ms[math.ceil(p * len(self._ms)) - 1]

    @property
    def miss_rate(self) -> float:
        """Share of frames that took longer than the budget."""
        if not self._ms:
            raise ValueError("no frames recorded")
        return sum(ms > self.budget_ms for ms in self._ms) / len(self._ms)

    def report(self) -> dict:
        """Summary for JSON; the numbers are None when no frame was recorded."""
        empty = not self._ms
        return {
            "frames": len(self._ms),
            "budget_ms": self.budget_ms,
            "p50": None if empty else self.percentile(0.50),
            "p95": None if empty else self.percentile(0.95),
            "p99": None if empty else self.percentile(0.99),
            "max_ms": None if empty else max(self._ms),
            "miss_rate": None if empty else self.miss_rate,
        }
