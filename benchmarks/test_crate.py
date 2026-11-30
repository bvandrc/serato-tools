"""How long crate operations take on a large library."""

from pathlib import Path

from pytest_codspeed import BenchmarkFixture

from serato_tools.crate import Crate

from benchmarks.helpers.library import SyntheticLibrary
from benchmarks.helpers.pedantic import target_args


def test_load_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    # a crate of every track, so its time grows with the library's, as the database's does; loading all of a library's
    # crates is in the Library benchmarks
    crate = Crate.new(str(tmp_path / "All.crate"))
    crate.add_tracks(library.track_paths)
    crate.save()
    benchmark(Crate, crate.filepath)


def test_add_every_track_to_a_new_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    # never saved, so each round's new crate can have the same path
    path = str(tmp_path / "All.crate")
    benchmark.pedantic(lambda crate: crate.add_tracks(library.track_paths), setup=lambda: target_args(Crate.new(path)))


def test_add_tracks_already_in_a_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    crate = Crate.new(str(tmp_path / "All.crate"))
    crate.add_tracks(library.track_paths)
    # adds none, so each round checks every track against the same crate
    benchmark(crate.add_tracks, library.track_paths)
