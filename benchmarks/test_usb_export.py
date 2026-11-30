"""How long a USB export of a large library takes."""

from functools import partial
from pathlib import Path

import pytest
from pytest_codspeed import BenchmarkFixture

from serato_tools import usb_export
from serato_tools.library import Library

from benchmarks.helpers.library import SyntheticLibrary, write_library

DRIVE_TRACKS = "Tracks"


@pytest.fixture
def exported(tmp_path: Path) -> tuple[SyntheticLibrary, str]:
    """A library of its own, with its track files, already exported once to a drive; and the drive's path."""
    library = write_library(tmp_path / "local")
    library.make_track_files()
    drive = tmp_path / "Drive"
    drive.mkdir()
    usb_export.copy_crates_to_usb(
        library=Library(library.serato_dir),
        crate_files=library.crate_files,
        dest_drive_root=str(drive),
        dest_tracks_relpath=DRIVE_TRACKS,
    )
    return library, str(drive)


def test_export_again_unchanged(benchmark: BenchmarkFixture, exported: tuple[SyntheticLibrary, str]):
    # every track is on the drive already, so this rewrites the drive's library and copies no track
    library, drive = exported
    export = partial(usb_export.copy_crates_to_usb, library=Library(library.serato_dir))
    benchmark(export, crate_files=library.crate_files, dest_drive_root=drive, dest_tracks_relpath=DRIVE_TRACKS)
