"""The fixtures the benchmarks share: a synthetic library as large as a big real one, and fresh copies of it."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from benchmarks.helpers.library import SyntheticLibrary, write_library


@pytest.fixture(scope="session")
def library(tmp_path_factory: pytest.TempPathFactory) -> SyntheticLibrary:
    """The synthetic library, written once for the session, which benchmarks only read: use `fresh_library` to change it.

    Its track files don't exist, except any a benchmark creates.
    """
    return write_library(tmp_path_factory.mktemp("library"))


@pytest.fixture
def fresh_library(library: SyntheticLibrary, tmp_path: Path) -> Callable[[], str]:
    """A function that replaces a copy of `library`'s `_Serato_` folder with a fresh one, and returns its path.

    For a benchmark's untimed setup, so each round changes the library as loaded rather than as the last round left it.
    """
    serato_dir = tmp_path / "_Serato_"

    def fresh() -> str:
        shutil.rmtree(serato_dir, ignore_errors=True)
        shutil.copytree(library.serato_dir, serato_dir)
        # as Library takes it
        return str(serato_dir)

    return fresh
