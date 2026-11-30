"""How long a USB export of a large library takes."""

from pathlib import Path

import pytest
from pytest_codspeed import BenchmarkFixture

from serato_tools import usb_export

from benchmarks.helpers.library import SyntheticLibrary, write_library
from test.helpers.usb_export import export_from

DRIVE_TRACKS = "Tracks"


@pytest.fixture
def exported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[SyntheticLibrary, str]:
    """A library of its own, with its track files, already exported once to a drive; and the drive's path."""
    library = write_library(tmp_path / "local")
    library.make_track_files()
    export_from(library.serato_dir, monkeypatch)
    drive = tmp_path / "Drive"
    drive.mkdir()
    usb_export.copy_crates_to_usb(library.crate_files, str(drive), DRIVE_TRACKS)
    return library, str(drive)


def test_export_again_unchanged(benchmark: BenchmarkFixture, exported: tuple[SyntheticLibrary, str]):
    # every track is on the drive already, so this rewrites the drive's library and copies no track
    library, drive = exported
    benchmark(usb_export.copy_crates_to_usb, library.crate_files, drive, DRIVE_TRACKS)
