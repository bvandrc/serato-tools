"""The fixtures every test module can ask for. Helpers that aren't fixtures are in test/helpers/."""

import os
import platform
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from serato_tools import Crate, TrackBeatgrid, sqlite_library
from serato_tools.shared import serato_install, serato_process

from test.helpers.track_tags import copy_mp3, copy_mp3_without, copy_mp3_without_cues


@pytest.fixture(autouse=True)
def serato_running(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    """Stands in for `serato_is_running`, which every save of a library file calls, so no test lists this machine's
    processes: it returns False, Serato closed, unless a test sets its `return_value` to True, and counts its calls."""
    is_running = mock.Mock(return_value=False)
    monkeypatch.setattr(serato_process, "serato_is_running", is_running)
    return is_running


@pytest.fixture(autouse=True)
def running_installs(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    """Stands in for the installs the open Serato could be, which a message looks up once Serato is found open, so no
    test reads this machine's: none, unknown, unless a test sets its `return_value`."""
    seratos = mock.Mock(return_value=[])
    monkeypatch.setattr(serato_process, "get_running_seratos", seratos)
    return seratos


@pytest.fixture(autouse=True)
def location_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Where the home library's Serato 4 location database (`root.sqlite`) is, which `set_db_track_tags` writes a
    rating to, so no test writes this machine's: a path in `tmp_path`, with nothing there unless a test makes it."""
    filepath = tmp_path / "Serato Library" / "root.sqlite"
    monkeypatch.setattr(sqlite_library, "_DEFAULT_LOCATION_FILE", filepath)
    return filepath


@pytest.fixture
def on_macos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Runs the test as on macOS, with apps in the folder it returns, and none in the user's own."""
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    apps_dir = tmp_path / "Applications"
    apps_dir.mkdir()
    monkeypatch.setattr(serato_install, "_MAC_APP_DIRS", (apps_dir, tmp_path / "missing"))
    return apps_dir


@pytest.fixture
def on_windows(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    """Runs the test as on Windows, with the installs the mock it returns lists, as the registry lists them."""
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    installs = mock.Mock(return_value=[])
    monkeypatch.setattr(serato_install, "_windows_installs", lambda: iter(installs()))
    return installs


@pytest.fixture
def as_mount(monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    """Makes os.path.ismount, which Path.is_mount calls, report only the mount points it's called with as mounted, for
    the rest of the test.
    """

    def as_mount(*mount_points: Path):
        mounted = {os.path.normcase(p) for p in mount_points}
        monkeypatch.setattr(os.path, "ismount", lambda p: os.path.normcase(p) in mounted)

    return as_mount


@pytest.fixture
def new_crate(tmp_path: Path) -> Crate:
    """A new, empty crate at Test.crate in tmp_path, not yet saved."""
    return Crate.new(tmp_path / "Test.crate")


@pytest.fixture
def mp3(tmp_path: Path) -> Path:
    """A copy of the test mp3, which has every Serato tag, in a new temporary folder."""
    return copy_mp3(tmp_path)


@pytest.fixture
def no_cues_mp3(tmp_path: Path) -> Path:
    """A copy of the test mp3 without its Serato Markers2 and Serato Markers_ tags, in a new temporary folder."""
    return copy_mp3_without_cues(tmp_path)


@pytest.fixture
def no_beatgrid_mp3(tmp_path: Path) -> Path:
    """A copy of the test mp3 without its Serato BeatGrid tag, as for a track with cues from Mixed In Key that Serato
    hasn't analyzed, in a new temporary folder."""
    return copy_mp3_without(tmp_path, TrackBeatgrid.GEOB_KEY, name="no_beatgrid.mp3")


@pytest.fixture
def file_writes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The name of each file the test writes through `Path.write_bytes`, in order, as it's written.

    Every save of a database, crate, or pref file goes through it, so this is what the test saved. Clear it once the
    test's setup is done to record only what the test itself writes.
    """
    written: list[str] = []
    real_write_bytes = Path.write_bytes

    def record_write(path: Path, data: bytes) -> int:
        written.append(path.name)
        return real_write_bytes(path, data)

    monkeypatch.setattr(Path, "write_bytes", record_write)
    return written
