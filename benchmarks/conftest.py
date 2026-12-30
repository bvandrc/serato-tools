"""The fixtures the benchmarks share: a synthetic library as large as a big real one, and fresh copies of it."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from serato_tools.shared import serato_process

from benchmarks.helpers.library import SyntheticLibrary, write_library


@pytest.fixture(autouse=True)
def serato_closed(monkeypatch: pytest.MonkeyPatch):
    """Serato closed for every save, rather than each listing this machine's processes, which only Windows and macOS
    can, so every OS measures the same work."""
    monkeypatch.setattr(serato_process, "serato_is_running", lambda: False)


@pytest.fixture(scope="session")
def library(tmp_path_factory: pytest.TempPathFactory) -> SyntheticLibrary:
    """The synthetic library, written once for the session, which benchmarks only read; `fresh_library` changes a copy.

    Its track files don't exist, except any a benchmark creates.
    """
    return write_library(tmp_path_factory.mktemp("library"))


@pytest.fixture
def fresh_library(library: SyntheticLibrary, tmp_path: Path) -> Callable[[], Path]:
    """A function that replaces a copy of `library`'s `_Serato_` folder with a fresh one, and returns its path.

    For a benchmark's untimed setup, so each round changes the library as loaded rather than as the last round left it.
    """
    serato_dir = tmp_path / "_Serato_"

    def fresh() -> Path:
        shutil.rmtree(serato_dir, ignore_errors=True)
        shutil.copytree(library.serato_dir, serato_dir)
        return serato_dir

    return fresh
