"""How long crate operations take on a large library."""

import os
from pathlib import Path

from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.crate import Crate

from benchmarks.helpers.library import SyntheticLibrary, crate_bytes
from benchmarks.helpers.timing import ROUNDS


def test_load_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    # a crate of every track, so its time grows with the library's, as the database's does; loading all of a library's
    # crates is in the Library benchmarks
    path = os.path.join(tmp_path, "All.crate")
    with open(path, "wb") as f:
        f.write(crate_bytes(library.track_paths))
    benchmark(Crate, path)


def test_add_every_track_to_a_new_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    # never saved, so each round's new crate can have the same path
    path = os.path.join(tmp_path, "All.crate")
    benchmark.pedantic(
        lambda crate: crate.add_tracks(library.track_paths), setup=lambda: ((Crate.new(path),), {}), rounds=ROUNDS
    )


def test_add_tracks_already_in_a_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary, tmp_path: Path):
    crate = Crate.new(os.path.join(tmp_path, "All.crate"))
    crate.add_tracks(library.track_paths)
    # adds none, so each round checks every track against the same crate
    benchmark(crate.add_tracks, library.track_paths)
