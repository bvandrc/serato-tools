import os
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library
from serato_tools.utils.bin_file_base import DEFAULT_TRACK_ROOT, get_track_root
from serato_tools.utils.serato_dir import DEFAULT_SERATO_DIR

from test.helpers.bin_files import TEST_DATABASE
from test.helpers.files import copy_into, mock_files
from test.helpers.platforms import POSIX_ONLY, WINDOWS_ONLY

type AsMount = Callable[..., None]


@pytest.fixture
def drive(tmp_path: Path) -> Path:
    """A folder standing in for an external drive's root (e.g. E:\\ or /Volumes/USB), with _Serato_ and Music in it."""
    drive = tmp_path.resolve() / "USB"
    mock_files({drive / "_Serato_" / Crate.LIB_DIR: [], drive / "Music": []})
    return drive


@pytest.fixture
def as_mount(monkeypatch: pytest.MonkeyPatch) -> AsMount:
    """Makes os.path.ismount, which Path.is_mount calls, report only the mount points it's called with as mounted, for
    the rest of the test.
    """

    def as_mount(*mount_points: Path):
        mounted = {os.path.normcase(p) for p in mount_points}
        monkeypatch.setattr(os.path, "ismount", lambda p: os.path.normcase(p) in mounted)

    return as_mount


@pytest.mark.parametrize(
    "parts",
    [
        pytest.param([DatabaseV2.FILENAME], id="database"),
        pytest.param([Crate.LIB_DIR, "House.crate"], id="crate"),
        pytest.param([Crate.LIB_DIR, "Serato Stems", "Stems.crate"], id="crate in a subfolder"),
    ],
)
def test_root_of_external_drive_library(drive: Path, as_mount: AsMount, parts: list[str]):
    as_mount(drive)
    assert get_track_root(drive.joinpath("_Serato_", *parts)) == drive


def test_root_of_home_library_is_its_drive_root(drive: Path, as_mount: AsMount):
    as_mount()
    serato_dir = drive / "_Serato_"
    assert get_track_root(serato_dir / DatabaseV2.FILENAME) == Path(serato_dir.drive, os.sep)


@pytest.mark.parametrize(
    "serato_dir",
    [
        pytest.param(DEFAULT_SERATO_DIR, id="as named"),
        pytest.param(DEFAULT_SERATO_DIR.with_name(DEFAULT_SERATO_DIR.name.upper()), id="in another case"),
    ],
)
def test_root_of_home_library_whose_music_folder_is_a_mount_point(as_mount: AsMount, serato_dir: Path):
    # a partition or network share mounted at ~/Music: only the path is looked at, so no real library is touched
    as_mount(DEFAULT_SERATO_DIR.parent)
    with mock.patch("os.path.ismount", wraps=os.path.ismount) as ismount:
        assert get_track_root(serato_dir / DatabaseV2.FILENAME) == DEFAULT_TRACK_ROOT
    assert ismount.call_count == 0, "the home library, the most common, is known by its path, without a system call"


def test_root_of_file_outside_a_serato_folder_is_home_library_root(drive: Path, as_mount: AsMount):
    as_mount(drive)
    assert get_track_root(drive / "Music" / "Exported.crate") == DEFAULT_TRACK_ROOT


def drive_crate(serato_dir: Path) -> Crate:
    """A new crate in `serato_dir`, a library folder, so its track paths are relative to that library's drive."""
    return Crate.new(serato_dir / Crate.LIB_DIR / "USB.crate")


def test_paths_relative_to_the_files_drive(drive: Path, as_mount: AsMount):
    as_mount(drive)
    crate = drive_crate(drive / "_Serato_")
    track = drive / "Music" / "Track.mp3"
    assert crate.track_root == drive
    assert crate.get_relative_path(track) == "Music/Track.mp3"
    assert crate.get_abspath("Music/Track.mp3") == track


def test_path_in_a_sibling_of_the_drive_is_outside_it(drive: Path, as_mount: AsMount):
    as_mount(drive)
    crate = drive_crate(drive / "_Serato_")
    # a sibling folder whose name starts with the drive's isn't inside it
    sibling_track = drive.with_name(drive.name + "2") / "Music" / "Track.mp3"
    with pytest.raises(ValueError, match="isn't on the library's drive"):
        crate.get_relative_path(sibling_track)


def test_relative_path_is_taken_as_relative_to_the_drive(drive: Path, as_mount: AsMount):
    as_mount(drive)
    crate = drive_crate(drive / "_Serato_")
    assert crate.get_relative_path(Path("Music", "Track.mp3")) == "Music/Track.mp3"


@WINDOWS_ONLY
def test_home_library_drops_another_drive(new_crate: Crate):
    # only Windows has paths outside the home library's root, on another drive; unlike an external library, the home
    # library keeps the old behavior for one
    other_drive = "Z:" if not str(DEFAULT_TRACK_ROOT).upper().startswith("Z") else "Y:"
    assert new_crate.get_relative_path(f"{other_drive}\\Music\\Track.mp3") == "Music/Track.mp3"


@pytest.mark.parametrize(
    "drive_root, track, serato_file",
    [
        pytest.param(
            "E:\\", "E:\\Music\\Track.mp3", "E:\\_Serato_\\database V2", id="Windows drive letter", marks=WINDOWS_ONLY
        ),
        pytest.param(
            "/Volumes/USB",
            "/Volumes/USB/Music/Track.mp3",
            "/Volumes/USB/_Serato_/database V2",
            id="POSIX mount point",
            marks=POSIX_ONLY,
        ),
    ],
)
def test_external_drive_paths(as_mount: AsMount, drive_root: str, track: str, serato_file: str):
    as_mount(Path(drive_root))
    assert get_track_root(serato_file) == Path(drive_root)
    crate = drive_crate(Path(serato_file).parent)
    assert crate.get_relative_path(track) == "Music/Track.mp3"
    assert crate.get_abspath("Music/Track.mp3") == Path(track)


def test_external_drive_library_tracks(drive: Path, as_mount: AsMount):
    as_mount(drive)
    serato_dir = drive / "_Serato_"
    copy_into(serato_dir, TEST_DATABASE, DatabaseV2.FILENAME)
    old, kept = mock_files({drive / "Music": ["Old.mp3", "Kept.mp3"]})
    new = drive / "Music" / "New.mp3"

    crate = Crate.new(serato_dir / Crate.LIB_DIR / "USB.crate")
    crate.add_tracks([old, kept])
    assert crate.get_track_relpaths() == ["Music/Old.mp3", "Music/Kept.mp3"], "stored relative to the drive"
    assert crate.get_track_abspaths() == [old, kept], "resolved from the drive"
    assert [t.track_root for t in crate.get_tracks()] == [drive, drive], "each track keeps its file's root"
    crate.save()

    library = Library(serato_dir)
    assert library.track_root == drive, "the library's root is its files'"
    library.rename_track_file(old, new)
    assert Crate(crate.filepath).get_track_relpaths() == ["Music/New.mp3", "Music/Kept.mp3"], "renamed"

    library.remove_track_files([new], delete_files=True)
    assert Crate(crate.filepath).get_track_relpaths() == ["Music/Kept.mp3"], "removed"
    assert not new.exists(), "file deleted"


def test_external_drive_library_rejects_track_on_another_drive(drive: Path, as_mount: AsMount):
    as_mount(drive)
    crate = Crate.new(drive / "_Serato_" / Crate.LIB_DIR / "USB.crate")
    other_drive_track = drive.parent / "Other" / "Music" / "Track.mp3"
    with pytest.raises(ValueError, match="isn't on the library's drive"):
        crate.add_tracks([other_drive_track])
    assert crate.get_track_relpaths() == [], "nothing added"
