"""How long Library's whole-library operations take, from loading the library to saving it, as a script would run one.

Each round starts from a fresh copy of the library, in its untimed setup, and a Library that hasn't parsed anything.
"""

from collections.abc import Callable
from pathlib import Path

from pytest_codspeed import BenchmarkFixture

from serato_tools.library import Library
from serato_tools.track_cues_v2 import TrackCuesV2

from benchmarks.helpers.files import make_file, small_mp3
from benchmarks.helpers.library import TRACK_COUNT, SyntheticLibrary
from benchmarks.helpers.pedantic import target_args

# the tracks each batch operation changes: every 100th, so they're spread across the database and crates
BATCH_STEP = 100


def renamed(path: str) -> Path:
    track = Path(path)
    return track.with_stem(f"{track.stem} (Renamed)")


def test_rename_track_file(benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], Path]):
    src = library.track_paths[TRACK_COUNT // 2]

    def setup():
        serato_dir = fresh_library()
        make_file(src)
        renamed(src).unlink(missing_ok=True)
        return target_args(Library(serato_dir))

    benchmark.pedantic(lambda lib: lib.rename_track_file(src, renamed(src)), setup=setup)


def test_rename_track_files_in_a_batch(
    benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], Path]
):
    tracks = library.track_paths[::BATCH_STEP]

    def setup():
        serato_dir = fresh_library()
        for track in tracks:
            make_file(track)
            renamed(track).unlink(missing_ok=True)
        return target_args(Library(serato_dir))

    def rename_all(lib: Library):
        with lib.batch():
            for track in tracks:
                lib.rename_track_file(track, renamed(track))

    benchmark.pedantic(rename_all, setup=setup)


def test_remove_track_files(benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], Path]):
    tracks = library.track_paths[::BATCH_STEP]
    benchmark.pedantic(
        lambda lib: lib.remove_track_files(tracks, delete_files=False),
        setup=lambda: target_args(Library(fresh_library())),
    )


def test_match_track_paths_to_files(
    benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], Path]
):
    # each track's file there, so each path is looked up in its folders' listings rather than given up on, as in a
    # library whose paths are already spelled as their files are, the usual case
    library.make_track_files()
    benchmark.pedantic(
        lambda lib: lib.match_track_paths_to_files(), setup=lambda: target_args(Library(fresh_library()))
    )


def test_set_db_tracks_tags(benchmark: BenchmarkFixture, library: SyntheticLibrary, fresh_library: Callable[[], Path]):
    tracks = library.track_paths[::BATCH_STEP]
    tags = {track: {"comment": "Benchmarked", "color": TrackCuesV2.TrackColors.RED} for track in tracks}

    def setup():
        serato_dir = fresh_library()
        for track in tracks:
            make_file(track, small_mp3())
        return target_args(Library(serato_dir))

    benchmark.pedantic(lambda lib: lib.set_db_tracks_tags(tags), setup=setup)
