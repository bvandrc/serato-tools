"""The fixtures every test module can ask for. Helpers that aren't fixtures are in test/helpers/."""

import os
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from serato_tools.crate import Crate
from serato_tools.utils import serato_process


@pytest.fixture(autouse=True)
def serato_running(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    """Stands in for `serato_is_running`, which every save of a library file calls, so no test lists this machine's
    processes: it returns False, Serato closed, unless a test sets its `return_value` to True, and counts its calls."""
    is_running = mock.Mock(return_value=False)
    monkeypatch.setattr(serato_process, "serato_is_running", is_running)
    return is_running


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
    # imported here so the tests that don't touch track tags don't need the track_tags extra (mutagen)
    from test.helpers.track_tags import copy_mp3

    return copy_mp3(tmp_path)


@pytest.fixture
def no_cues_mp3(tmp_path: Path) -> Path:
    """A copy of the test mp3 without its Serato Markers2 and Serato Markers_ tags, in a new temporary folder."""
    from test.helpers.track_tags import copy_mp3_without_cues

    return copy_mp3_without_cues(tmp_path)


@pytest.fixture
def no_beatgrid_mp3(tmp_path: Path) -> Path:
    """A copy of the test mp3 without its Serato BeatGrid tag, as for a track with cues from Mixed In Key that Serato
    hasn't analyzed, in a new temporary folder."""
    from serato_tools.track_beatgrid import TrackBeatgrid

    from test.helpers.track_tags import copy_mp3_without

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
