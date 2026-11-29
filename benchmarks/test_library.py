"""How long Library's whole-library operations take, from loading the library to saving it, as a script would run one.

Each round starts from a fresh copy of the library, in its untimed setup, and a Library that hasn't parsed anything.
"""

import os
from collections.abc import Callable

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.library import Library
from serato_tools.track_cues_v2 import TrackCuesV2

from benchmarks.helpers.files import make_file
from benchmarks.helpers.library import TRACK_COUNT, SyntheticLibrary
from benchmarks.helpers.timing import ROUNDS

# the tracks each batch operation changes: every 100th, so they're spread across the database and crates
BATCH_STEP = 100


def renamed(path: str) -> str:
    return path.replace(".mp3", " (Renamed).mp3")


def test_rename_track_file(benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], str]):
    src = library.track_paths[TRACK_COUNT // 2]

    def setup():
        serato_dir = fresh_library()
        make_file(src)
        if os.path.exists(renamed(src)):
            os.remove(renamed(src))
        return (Library(serato_dir),), {}

    benchmark.pedantic(lambda lib: lib.rename_track_file(src, renamed(src)), setup=setup, rounds=ROUNDS)


def test_rename_track_files_in_a_batch(
    benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], str]
):
    tracks = library.track_paths[::BATCH_STEP]

    def setup():
        serato_dir = fresh_library()
        for track in tracks:
            make_file(track)
            if os.path.exists(renamed(track)):
                os.remove(renamed(track))
        return (Library(serato_dir),), {}

    def rename_all(lib: Library):
        with lib.batch():
            for track in tracks:
                lib.rename_track_file(track, renamed(track))

    benchmark.pedantic(rename_all, setup=setup, rounds=ROUNDS)


def test_remove_track_files(benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], str]):
    tracks = library.track_paths[::BATCH_STEP]
    benchmark.pedantic(
        lambda lib: lib.remove_track_files(tracks, delete_files=False),
        setup=lambda: ((Library(fresh_library()),), {}),
        rounds=ROUNDS,
    )


@pytest.fixture(scope="module")
def small_mp3() -> bytes:
    """The test mp3's tags and the first of its audio, which is all mutagen reads, so a copy per track stays small."""
    with open("test/data/test_mp3.mp3", "rb") as f:
        data = f.read()
    # the ID3 header's tag size is 4 bytes of 7 bits each, after the 10-byte header
    tag_size = sum(b << (7 * (3 - i)) for i, b in enumerate(data[6:10]))
    return data[: 10 + tag_size + 64 * 1024]


def test_set_db_tracks_tags(
    benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], str], small_mp3: bytes
):
    tracks = library.track_paths[::BATCH_STEP]
    tags = {track: {"comment": "Benchmarked", "color": TrackCuesV2.TrackColors.RED} for track in tracks}

    def setup():
        serato_dir = fresh_library()
        for track in tracks:
            make_file(track, small_mp3)
        return (Library(serato_dir),), {}

    benchmark.pedantic(lambda lib: lib.set_db_tracks_tags(tags), setup=setup, rounds=ROUNDS)
