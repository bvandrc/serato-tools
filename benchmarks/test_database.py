"""How long the database's own operations take on a large library."""

import itertools
import os
from pathlib import Path

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools.database_v2 import DatabaseV2

from benchmarks.helpers.library import TRACK_COUNT, SyntheticLibrary
from benchmarks.helpers.timing import ROUNDS


@pytest.fixture
def database(library: SyntheticLibrary) -> DatabaseV2:
    """The library's database, loaded for this benchmark alone, which it can change without saving."""
    return DatabaseV2(library.database_file)


def new_comments():
    """A different comment on each call, so every round of a benchmark changes the tracks it edits."""
    numbers = itertools.count()
    return lambda *_: f"Comment {next(numbers)}"


def test_load(benchmark: BenchmarkFixture, library: SyntheticLibrary):
    benchmark(DatabaseV2, library.database_file)


def test_serialize(benchmark: BenchmarkFixture, database: DatabaseV2):
    benchmark(database.to_bytes)


def test_save_unchanged(benchmark: BenchmarkFixture, database: DatabaseV2):
    # what Library.save() pays for each file it parsed: a serialization to see whether it changed, and no write
    benchmark(database.save)


def test_save_as(benchmark: BenchmarkFixture, database: DatabaseV2, tmp_path: Path):
    benchmark(database.save, os.path.join(tmp_path, DatabaseV2.FILENAME))


def test_get_track_paths(benchmark: BenchmarkFixture, database: DatabaseV2):
    benchmark(database.get_track_paths)


def test_search_tracks(benchmark: BenchmarkFixture, database: DatabaseV2):
    # as the database CLI's track filter reads it
    benchmark(lambda: list(database.get_entries(f"Track {TRACK_COUNT // 2}")))


def test_modify_one_track(benchmark: BenchmarkFixture, database: DatabaseV2, library: SyntheticLibrary):
    track = library.track_paths[TRACK_COUNT // 2]
    benchmark(database.modify, [{"field": DatabaseV2.Fields.COMMENT, "files": [track], "func": new_comments()}])


def test_modify_every_track(benchmark: BenchmarkFixture, database: DatabaseV2):
    benchmark(database.modify, [{"field": DatabaseV2.Fields.COMMENT, "func": new_comments()}])


def test_modify_tracks_unchanged(benchmark: BenchmarkFixture, database: DatabaseV2):
    # a pass over every track that changes none, as find_missing makes when no track is missing
    benchmark(database.modify_tracks, lambda track: track)


def test_remove_tracks(benchmark: BenchmarkFixture, library: SyntheticLibrary):
    removed = library.track_paths[::100]
    benchmark.pedantic(
        lambda db: db.remove_tracks(removed),
        setup=lambda: ((DatabaseV2(library.database_file),), {}),
        rounds=ROUNDS,
    )


def test_remove_duplicates(benchmark: BenchmarkFixture, database: DatabaseV2):
    # finds none, as in most libraries, so each round passes over the same tracks
    benchmark(database.remove_duplicates)


def test_to_json_object(benchmark: BenchmarkFixture, database: DatabaseV2):
    benchmark(database.to_json_object)


def test_stringify(benchmark: BenchmarkFixture, database: DatabaseV2):
    # what print() and the database CLI output
    benchmark(str, database)
