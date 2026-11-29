"""How long crate operations take on a large library."""

import os
from pathlib import Path

from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.crate import Crate

from benchmarks.helpers.library import SyntheticLibrary
from benchmarks.helpers.timing import ROUNDS


def test_load_every_crate(benchmark: BenchmarkFixture, library: SyntheticLibrary):
    benchmark(lambda: [Crate(f) for f in library.crate_files])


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
