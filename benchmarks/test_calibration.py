"""The calibration workload, whose time the accepted ranges in limits.toml are multiples of."""

from pytest_benchmark.fixture import BenchmarkFixture

from benchmarks.helpers.timing import calibration_workload


def test_calibration(benchmark: BenchmarkFixture):
    benchmark(calibration_workload)
