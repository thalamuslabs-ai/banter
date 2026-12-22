import pytest

from banter.timing import FrameTimings


def test_percentiles_are_nearest_rank():
    timings = FrameTimings(133)
    for ms in range(100, 0, -1):
        timings.record(ms)
    assert (timings.percentile(0.50), timings.percentile(0.99)) == (50, 99)


def test_miss_rate_counts_frames_over_budget():
    timings = FrameTimings(133)
    for ms in (100, 133, 134, 200):
        timings.record(ms)
    assert timings.miss_rate == 0.5


def test_report_summarizes_the_run():
    timings = FrameTimings(133)
    for ms in (100, 200):
        timings.record(ms)
    assert timings.report() == {
        "frames": 2, "budget_ms": 133, "p50": 100, "p95": 200, "p99": 200, "max_ms": 200, "miss_rate": 0.5,
    }


def test_no_frames_reports_no_numbers():
    report = FrameTimings(133).report()
    assert report["frames"] == 0
    assert report["p99"] is None and report["miss_rate"] is None


def test_percentile_of_nothing_is_an_error():
    with pytest.raises(ValueError):
        FrameTimings(133).percentile(0.5)
