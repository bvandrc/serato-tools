"""How long one track's tags take to read and write, which a pass over a large library pays for each track."""

from pytest_codspeed import BenchmarkFixture

from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2

from test.helpers.track_tags import TEST_MP3, cues_v2_data


def test_read_track(benchmark: BenchmarkFixture):
    # reads the fixture itself, which a Track that isn't saved leaves as it was
    benchmark(Track, TEST_MP3)


def test_parse_cues(benchmark: BenchmarkFixture):
    benchmark(TrackCuesV2, cues_v2_data())
