"""How long a USB export of a large library takes."""

from pathlib import Path

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from serato_tools import usb_export

from benchmarks.helpers.library import SyntheticLibrary, write_library

DRIVE_TRACKS = "Tracks"


@pytest.fixture
def exported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[SyntheticLibrary, str]:
    """A library of its own, with its track files, already exported once to a drive; and the drive's path."""
    library = write_library(tmp_path / "local")
    library.make_track_files()
    # the export reads the local library from paths it builds at import, from the default library folder; set without
    # raising, since releases differ in which of them they have, so the suite can time older ones too
    # as str, as the module builds them
    for name, value in [
        ("LOCAL_SERATO_DIR", library.serato_dir),
        ("LOCAL_SERATO_DATABASE_PATH", library.database_file),
        ("LOCAL_SERATO_STEMS_CRATE_PATH", library.serato_dir / "Subcrates" / "Serato Stems" / "Stems.crate"),
        ("LOCAL_SERATO_DRIVE", library.serato_dir.drive),
    ]:
        monkeypatch.setattr(usb_export, name, str(value), raising=False)
    drive = tmp_path / "Drive"
    drive.mkdir()
    usb_export.copy_crates_to_usb(library.crate_files, str(drive), DRIVE_TRACKS)
    return library, str(drive)


def test_export_again_unchanged(benchmark: BenchmarkFixture, exported: tuple[SyntheticLibrary, str]):
    # every track is on the drive already, so this rewrites the drive's library and copies no track
    library, drive = exported
    benchmark(usb_export.copy_crates_to_usb, library.crate_files, drive, DRIVE_TRACKS)
