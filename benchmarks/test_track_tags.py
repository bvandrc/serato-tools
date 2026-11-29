"""How long one track's tags take to read and write, which a pass over a large library pays for each track."""

from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2

from benchmarks.helpers.files import TEST_CUES_V2, TEST_MP3


def test_read_track(benchmark: BenchmarkFixture):
    # reads the fixture itself, which a Track that isn't saved leaves as it was
    benchmark(Track, TEST_MP3)


def test_parse_cues(benchmark: BenchmarkFixture):
    with open(TEST_CUES_V2, "rb") as f:
        data = f.read()
    benchmark(TrackCuesV2, data)
