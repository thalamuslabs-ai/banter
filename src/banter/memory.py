"""GPU memory of a run, as MLX counts it."""

from __future__ import annotations


class MemoryMeter:
    """Separates the peak while loading a model from the peak while running it.

    Create it before loading, call :meth:`loaded` after, :meth:`report` at the end.
    """

    def __init__(self) -> None:
        import mlx.core as mx

        self._mx = mx
        mx.reset_peak_memory()
        self._load_peak = self._steady = 0

    def loaded(self) -> None:
        self._load_peak = self._mx.get_peak_memory()
        self._mx.clear_cache()
        self._steady = self._mx.get_active_memory()
        self._mx.reset_peak_memory()

    def report(self) -> dict:
        device = self._mx.device_info()
        return {
            "chip": device["device_name"],
            "load_peak_bytes": self._load_peak,
            "steady_bytes": self._steady,
            "run_peak_bytes": self._mx.get_peak_memory(),
            "run_cache_bytes": self._mx.get_cache_memory(),  # freed buffers MLX still holds, not in the peak
            "working_set_limit_bytes": device["max_recommended_working_set_size"],
        }
