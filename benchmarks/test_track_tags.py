"""How long one track's tags take to read and write, which a pass over a large library pays for each track."""

import shutil
from pathlib import Path

from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2

TEST_MP3 = "test/data/test_mp3.mp3"


def test_read_track(benchmark: BenchmarkFixture, tmp_path: Path):
    mp3 = shutil.copy(TEST_MP3, tmp_path / "test.mp3")
    benchmark(Track, str(mp3))


def test_parse_cues(benchmark: BenchmarkFixture):
    with open("test/data/track_cues_v2.bin", "rb") as f:
        data = f.read()
    benchmark(TrackCuesV2, data)
