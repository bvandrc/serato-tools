"""How long one track's tags take to read, change, and write, which a pass over a large library pays for each track."""

import dataclasses
from pathlib import Path

import pytest
from pytest_codspeed import BenchmarkFixture

from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.utils.track_colors import TrackColors
from serato_tools.utils.track_tags import SeratoGeobTag

from benchmarks.helpers.files import make_file, small_mp3
from benchmarks.helpers.pedantic import target_args
from test.helpers.track_tags import GEOB_DATA, TEST_MP3, cues_v2_data


def test_read_track(benchmark: BenchmarkFixture):
    # reads the fixture itself, which a Track that isn't saved leaves as it was
    benchmark(Track, TEST_MP3)


@pytest.mark.parametrize("tag_class", GEOB_DATA, ids=lambda tag_class: tag_class.__name__)
def test_parse_tag(benchmark: BenchmarkFixture, tag_class: type[SeratoGeobTag]):
    benchmark(tag_class, GEOB_DATA[tag_class].read_bytes())


def move_every_cue(info: TrackCuesV2.TrackCuesInfo) -> TrackCuesV2.TrackCuesInfo:
    """`info` with every cue a millisecond later, so each round changes them."""
    return dataclasses.replace(info, cues=[dataclasses.replace(cue, position=cue.position + 1) for cue in info.cues])


def test_modify_cues(benchmark: BenchmarkFixture):
    cues = TrackCuesV2(cues_v2_data())
    benchmark(cues.modify_entries, move_every_cue)


def test_snap_cues_to_beats(benchmark: BenchmarkFixture):
    # the test mp3's own beatgrid, which needs its file for the track's length; a fresh Track each round, since cues
    # already on the beats don't move, and snapping only changes it in memory, leaving the file as it was
    benchmark.pedantic(
        lambda track: track.snap_cues_to_beats(tolerance_beats=1 / 16), setup=lambda: target_args(Track(TEST_MP3))
    )


def test_save_track(benchmark: BenchmarkFixture, tmp_path: Path):
    path = tmp_path / "track.mp3"

    def setup():
        # a fresh file each round, with a change to save
        make_file(path, small_mp3())
        track = Track(path)
        track.set_track_color(TrackColors.RED)
        return target_args(track)

    benchmark.pedantic(lambda track: track.save(), setup=setup)
