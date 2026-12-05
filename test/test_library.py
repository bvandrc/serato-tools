import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

import pytest

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library, open_crate_file, split_crate_name
from serato_tools.smart_crate import SmartCrate
from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_rating import TrackRating
from serato_tools.track_text_frames import TrackTextFrames
from serato_tools.utils.bin_file_base import DataTypeError, SeratoBinFile
from serato_tools.utils.files import path_match_key
from serato_tools.utils.serato_process import SeratoRunningError, SeratoRunningWarning, allow_serato_running
from serato_tools.utils.track_colors import TrackColors
from serato_tools.utils.track_tags import GeobKeys

from test.helpers.bin_files import LibraryFolders, home_relpath
from test.helpers.files import mock_files
from test.helpers.sqlite_library import RootSqlite
from test.helpers.track_tags import copy_mp3, copy_mp3_without_cues, has_tags_v1

if TYPE_CHECKING:
    from serato_tools.db_track_props import DbTrackTags
    from serato_tools.utils import StrPath

# the test mp3's track color
FIXTURE_COLOR = b"\xbb\xbb\xbb"
# track colors as the database holds them, 0xRRGGBB
PURPLE_IN_DB = 0xBB99FF
RED_IN_DB = 0xFF9999
BLUE1_IN_DB = 0x99BBFF
# the Stems crate's name for LibraryFolders.make_crate, which makes it in its own folder in Subcrates
STEMS_CRATE_NAME = str(Library.STEMS_CRATE_RELPATH.relative_to(Crate.LIB_DIR).with_suffix(""))


@pytest.fixture
def folders(tmp_path: Path) -> LibraryFolders:
    return LibraryFolders(tmp_path / "_Serato_", tmp_path / "Music")


def track_paths(file: SeratoBinFile) -> list[str]:
    """The track paths in `file` as saved, read again from disk rather than from its entries in memory."""
    return type(file)(file.filepath).get_track_relpaths()


def set_genre(database: DatabaseV2, track: Path):
    """Sets `track`'s genre to House in `database`, without saving it."""
    database.modify([{"field": DatabaseV2.Fields.GENRE, "files": [track], "func": lambda *args: "House"}])


def file_paths_named(library: Library, names: list[str]) -> list[Path]:
    """The paths of the library's database and crates whose file names are in `names`, sorted."""
    files = [library.database, *library.crates, *library.smart_crates, *filter(None, [library.stems_crate])]
    return sorted(f.filepath for f in files if f.filepath.name in names)


def test_files_are_parsed_when_first_needed(folders: LibraryFolders):
    no_database = folders.serato_dir.parent / "No database" / "_Serato_"
    no_database.mkdir(parents=True)
    library = Library(no_database)
    with pytest.raises(FileNotFoundError):  # the database parsed on first access, not on init
        _ = library.database

    library = Library(folders.serato_dir)
    assert library.crates == [], "no Subcrates folder means no crates"
    assert library.smart_crates == [], "no SmartCrates folder means no smart crates"
    assert library.stems_crate is None, "no Stems crate file means no Stems crate"
    assert library.database is library.database, "database parsed once"


def test_crate_files(folders: LibraryFolders):
    library = Library(folders.serato_dir)
    assert library.crate_files == [], "no crate folders means no crate files"

    crate_dir, smart_crate_dir = (folders.serato_dir / c.LIB_DIR for c in (Crate, SmartCrate))
    mock_files({crate_dir: ["House.crate", ".DS_Store"], smart_crate_dir: ["Deep.scrate"]})
    assert library.crate_files == [
        crate_dir / "House.crate",
        smart_crate_dir / "Deep.scrate",
    ], "crates made since the Library was, crates first, and only crate files"
    assert "crates" not in vars(library), "listing the files doesn't parse them"


@pytest.mark.parametrize(
    "names, pattern, matched",
    [
        # "house*" is also a valid regex whose .search() would match "housing"
        pytest.param(["house.crate", "housing.crate"], "house*", {"house.crate"}, id="glob tried before regex"),
        pytest.param(
            ["house.crate", "house.scrate"], "*house*", {"house.crate", "house.scrate"}, id="glob matches both kinds"
        ),
        pytest.param(
            ["deep.crate", "house.crate", "techno.crate"],
            "deep|house",
            {"deep.crate", "house.crate"},
            id="invalid as a glob match, so regex",
        ),
        pytest.param(["house.crate", ".DS_Store", "notes.txt"], "*", {"house.crate"}, id="non-crate files never"),
        pytest.param(["house.crate"], "*[techno*", set(), id="invalid regex and no glob match"),
        pytest.param(
            ["house.crate", "test crate.crate", "house.scrate"],
            "*crate*",
            {"test crate.crate"},
            id="glob ignores the extension",
        ),
        pytest.param(["house.crate", "house.scrate"], "*.scrate", set(), id="glob can't match the extension"),
        pytest.param(["house.crate", "deep.crate"], "use$", {"house.crate"}, id="regex ignores the extension"),
        pytest.param(["Pop, Rock, etc..crate"], "*etc.", {"Pop, Rock, etc..crate"}, id="name ending in a dot"),
        pytest.param(
            ["Bass.crate", "Bass%%DnB.crate", "House.crate"],
            "Bass*",
            {"Bass.crate", "Bass%%DnB.crate"},
            id="subcrates match their parent's name",
        ),
    ],
)
def test_find_crate_files(folders: LibraryFolders, names: list[str], pattern: str, matched: set[str]):
    smart = SmartCrate.EXTENSION
    mock_files(
        {
            folders.serato_dir / Crate.LIB_DIR: [name for name in names if not name.endswith(smart)],
            folders.serato_dir / SmartCrate.LIB_DIR: [name for name in names if name.endswith(smart)],
        }
    )
    found = Library(folders.serato_dir).find_crate_files(pattern)
    assert {f.name for f in found} == matched


@pytest.mark.parametrize("crate_class", [Crate, SmartCrate])
def test_open_crate_file_opens_it_as_its_extension_says(folders: LibraryFolders, crate_class: type[Crate | SmartCrate]):
    file = folders.make_crate("House", [], crate_class)
    crate = open_crate_file(file)
    assert type(crate) is crate_class
    assert crate.filepath == Path(file)


@pytest.mark.parametrize(
    "name, parts",
    [
        ("House", ["House"]),
        ("Bass%%DnB", ["Bass", "DnB"]),
        ("Bass≫≫Riddim≫≫Wonky Monxxy Riddim", ["Bass", "Riddim", "Wonky Monxxy Riddim"]),
    ],
)
def test_split_crate_name_splits_either_kinds_name(name: str, parts: list[str]):
    assert split_crate_name(name) == parts


@pytest.mark.parametrize(
    "given",
    [
        pytest.param("_Serato_", id="the library folder itself"),
        pytest.param("", id="the drive or folder it's in"),
    ],
)
def test_library_takes_its_folder_or_the_drive_its_on(tmp_path: Path, folders: LibraryFolders, given: str):
    crate = folders.make_crate("House", [])
    library = Library(tmp_path / given)
    assert library.serato_dir == folders.serato_dir
    assert library.crate_files == [crate], "and finds its crates there"


def test_library_raises_with_no_library_there(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="no Serato library folder"):
        Library(tmp_path)


def test_open_crate_file_refuses_another_extension(tmp_path: Path):
    [notes] = mock_files({tmp_path: ["Notes.txt"]})
    with pytest.raises(ValueError, match="not a crate file"):
        open_crate_file(notes)


@pytest.mark.parametrize(
    "files, found",
    [
        pytest.param([], [], id="none"),
        pytest.param(
            ["A.1.2.serato-stems"], ["A.1.2.serato-stems"], id="with the separation's version, as Serato names it"
        ),
        pytest.param(["A.serato-stems"], ["A.serato-stems"], id="without a version"),
        pytest.param(
            ["A.1.2.serato-stems", "A.2.0.serato-stems"],
            ["A.1.2.serato-stems", "A.2.0.serato-stems"],
            id="separated again with a newer version",
        ),
        pytest.param(["a.1.2.serato-stems"], ["a.1.2.serato-stems"], id="in another case"),
        # a prefix match would take another track's
        pytest.param(["A Extended.1.2.serato-stems"], [], id="another track's, with the same start"),
        pytest.param(["A.1.1.2.serato-stems"], [], id="the stems of A.1.mp3"),
    ],
)
def test_find_stems_files(folders: LibraryFolders, files: list[str], found: list[str]):
    for name in files:
        folders.make_track(name)
    library, track = Library(folders.serato_dir), folders.music_path("A.mp3")
    assert library.find_stems_files(track) == list(map(folders.music_path, found))
    assert library.find_stems_files(track, use_cached=True) == library.find_stems_files(track), "same when cached"


def test_find_stems_files_named_in_another_unicode_normalization(folders: LibraryFolders):
    # a macOS drive lists names decomposed, while the library's paths are usually composed
    stems = folders.make_track("Cafe\N{COMBINING ACUTE ACCENT}.1.2.serato-stems")
    track = folders.music_path("Caf\N{LATIN SMALL LETTER E WITH ACUTE}.mp3")
    assert Library(folders.serato_dir).find_stems_files(track) == [stems]


def test_find_stems_files_cached_lists_each_folder_once(folders: LibraryFolders):
    stems = folders.make_track("A.1.2.serato-stems")
    library, a, b = Library(folders.serato_dir), folders.music_path("A.mp3"), folders.music_path("B.mp3")

    with mock.patch("serato_tools.library.os.listdir", wraps=os.listdir) as listdir:
        assert library.find_stems_files(a, use_cached=True) == [stems]
        assert library.find_stems_files(b, use_cached=True) == []
        assert listdir.call_count == 1, "cached: the folder listed once, for both of its tracks"
        library.find_stems_files(a)
        library.find_stems_files(a)
        assert listdir.call_count == 3, "not cached: listed again on each call"

    added = folders.make_track("B.1.2.serato-stems")
    assert library.find_stems_files(b, use_cached=True) == [], (
        "cached: one added after the folder was listed isn't found"
    )
    assert library.find_stems_files(b) == [added]


@pytest.mark.parametrize(
    "files, orphans",
    [
        pytest.param(
            ["A.mp3", "A.1.2.serato-stems", "A.serato-stems"], [], id="its track's, with or without a version"
        ),
        pytest.param(
            ["Gone.1.2.serato-stems", "Gone.serato-stems"],
            ["Gone.1.2.serato-stems", "Gone.serato-stems"],
            id="no track",
        ),
        pytest.param(["A.mp3", "a.1.2.serato-stems"], [], id="its track's, in another case"),
        pytest.param(["Gone.1.2.SERATO-STEMS"], ["Gone.1.2.SERATO-STEMS"], id="its extension in another case"),
        pytest.param(["A.flac", "A.1.2.serato-stems"], [], id="its track in another format"),
        pytest.param(["A.1.2.mp3", "A.1.2.serato-stems"], [], id="its track's, named without a version"),
        # each would be the stems of a track whose name only starts as A's does
        pytest.param(["A.mp3", "A.1.1.2.serato-stems"], ["A.1.1.2.serato-stems"], id="the stems of a gone A.1.mp3"),
        pytest.param(["A.mp3", "A Extended.1.2.serato-stems"], ["A Extended.1.2.serato-stems"], id="another track's"),
        pytest.param(["Gone.mp3.serato-stems"], ["Gone.mp3.serato-stems"], id="named with its gone track's extension"),
    ],
)
def test_find_orphaned_stems_files(
    folders: LibraryFolders, file_writes: list[str], files: list[str], orphans: list[str]
):
    folders.add_to_database(folders.music_path("Kept.mp3"))
    for name in ["Kept.mp3", *files]:
        folders.make_track(name)
    file_writes.clear()

    assert Library(folders.serato_dir).find_orphaned_stems_files() == sorted(map(folders.music_path, orphans))
    assert all(map(Path.exists, map(folders.music_path, files))), "nothing deleted"
    assert file_writes == [], "nothing saved"


COMPOSED_CAFE = "Caf\N{LATIN SMALL LETTER E WITH ACUTE}"
DECOMPOSED_CAFE = "Cafe\N{COMBINING ACUTE ACCENT}"


@pytest.mark.parametrize(
    "track_name, stems_name",
    [
        pytest.param(COMPOSED_CAFE, DECOMPOSED_CAFE, id="its stems named decomposed"),
        pytest.param(DECOMPOSED_CAFE, COMPOSED_CAFE, id="its track named decomposed"),
    ],
)
def test_find_orphaned_stems_files_named_in_another_unicode_normalization(
    folders: LibraryFolders, track_name: str, stems_name: str
):
    # a macOS drive lists names decomposed, while another file may be named composed
    folders.add_to_database(folders.make_track(f"{track_name}.mp3"))
    folders.make_track(f"{stems_name}.1.2.serato-stems")
    assert Library(folders.serato_dir).find_orphaned_stems_files() == [], "its track's"


def test_find_orphaned_stems_files_looks_in_each_library_track_folder_once(folders: LibraryFolders):
    # a track still in the database whose file is gone, and two in one folder, one of them under another case
    folders.add_to_database(
        folders.music_path("Deleted.mp3"),
        folders.music_path(os.path.join("Sub", "A.mp3")),
        folders.music_path(os.path.join("SUB", "B.mp3")),
    )
    orphans = [
        folders.make_track("Deleted.1.2.serato-stems"),
        folders.make_track(os.path.join("Sub", "Gone.1.2.serato-stems")),
    ]
    folders.make_track(os.path.join("Unlisted", "Gone.1.2.serato-stems"))
    library = Library(folders.serato_dir)

    with mock.patch("serato_tools.library.os.listdir", wraps=os.listdir) as listdir:
        assert library.find_orphaned_stems_files() == orphans, "not in a folder holding none of the library's tracks"

    # matched ignoring case, as the drive Serato runs on does, though this one may not
    listed = [path_match_key(str(call.args[0])) for call in listdir.call_args_list]
    assert len(listed) == len(set(listed)), "each folder listed once"
    assert path_match_key(str(folders.music_path("Unlisted"))) not in listed


def test_rename_track_file(folders: LibraryFolders, file_writes: list[str]):
    src, dest = folders.make_track("Old.mp3"), folders.music_path("New.mp3")
    folders.add_to_database(src)
    folders.make_crate("With", [src])
    folders.make_crate("Without", [])
    folders.make_crate("Smart", [src], SmartCrate)
    folders.make_crate(STEMS_CRATE_NAME, [src])
    file_writes.clear()

    library = Library(folders.serato_dir)
    result = library.rename_track_file(src, dest)

    assert dest.exists(), "file at its new path"
    assert not src.exists(), "file gone from its old path"
    assert result.files_renamed == {src: dest}, "the track's file, with no stems files to rename"
    assert sorted(file_writes) == sorted([DatabaseV2.FILENAME, "With.crate", "Smart.scrate", "Stems.crate"]), (
        "only those with it"
    )
    assert sorted(result.library_files_changed) == file_paths_named(library, file_writes), "returns those files"
    old_path, new_path = home_relpath(src), home_relpath(dest)
    db_paths = track_paths(library.database)
    assert new_path in db_paths, "db path updated"
    assert old_path not in db_paths, "db old path gone"
    crates = {c.filepath.name: c for c in [*library.crates, *library.smart_crates]}
    assert track_paths(crates["With.crate"]) == [new_path], "crate path updated"
    assert track_paths(crates["Smart.scrate"]) == [new_path], "smart crate path updated"
    assert library.stems_crate is not None
    assert track_paths(library.stems_crate) == [new_path], "Stems crate path updated"
    assert library.stems_crate.filepath not in [c.filepath for c in library.crates], (
        "the Stems crate kept apart from the user's crates"
    )

    with mock.patch.object(SeratoBinFile, "__init__", autospec=True, side_effect=SeratoBinFile.__init__) as parse:
        library.rename_track_file(dest, src)
    assert parse.call_count == 0, "a second rename uses the files already parsed, rather than parsing them again"


def test_rename_track_file_in_a_given_database(folders: LibraryFolders, file_writes: list[str]):
    src, dest = folders.make_track("Old.mp3"), folders.music_path("New.mp3")
    folders.add_to_database(src)
    db = DatabaseV2(folders.db_file)
    db._entries.append((DatabaseV2.Fields.TRACK, [(DatabaseV2.Fields.FILE_PATH, "Unsaved.mp3")]))
    file_writes.clear()

    Library(folders.serato_dir, database=db).rename_track_file(src, dest)

    assert home_relpath(dest) in db.get_track_relpaths(), "the given database updated"
    assert file_writes == [DatabaseV2.FILENAME], "and saved once"
    assert "Unsaved.mp3" in track_paths(db), "with its unsaved changes, rather than reparsed"


@pytest.mark.parametrize(
    "dest, rename_side_effect",
    [
        # rename made to overwrite on every OS, as on POSIX, so only Library's own check can refuse
        pytest.param(lambda folders: folders.make_track("Taken.mp3"), os.replace, id="dest exists"),
        # rename refusing, as on Windows, a clash Path.exists misses, such as a case change on some filesystems
        pytest.param(lambda folders: folders.music_path("New.mp3"), FileExistsError, id="rename finds a clash"),
    ],
)
def test_rename_track_file_refuses_to_overwrite(
    folders: LibraryFolders, file_writes: list[str], dest, rename_side_effect
):
    src = folders.make_track("Old.mp3")
    folders.add_to_database(src)
    dest_path = dest(folders)
    file_writes.clear()

    with (
        mock.patch.object(Path, "rename", autospec=True, side_effect=rename_side_effect),
        pytest.raises(FileExistsError),
    ):
        Library(folders.serato_dir).rename_track_file(src, dest_path)

    assert src.exists(), "src left in place"
    assert file_writes == [], "nothing saved"
    assert home_relpath(src) in track_paths(DatabaseV2(folders.db_file)), "db unchanged"


@pytest.mark.parametrize(
    "track, dest, stems, renamed",
    [
        pytest.param(
            "Old.mp3",
            "New.mp3",
            ["Old.1.2.serato-stems", "OLD.2.0.SERATO-STEMS", "Old.serato-stems"],
            ["New.1.2.serato-stems", "New.2.0.SERATO-STEMS", "New.serato-stems"],
            id="each version and extension kept, whatever its case",
        ),
        # its stems file named for it without a version, which would be Old.mp3's with one
        pytest.param("Old.1.2.mp3", "New.mp3", ["Old.1.2.serato-stems"], ["New.serato-stems"], id="no version"),
        pytest.param(
            "Old.mp3",
            os.path.join("Moved", "New.mp3"),
            ["Old.1.2.serato-stems"],
            [os.path.join("Moved", "New.1.2.serato-stems")],
            id="to another folder",
        ),
    ],
)
def test_rename_track_file_renames_its_stems_files(
    folders: LibraryFolders, track: str, dest: str, stems: list[str], renamed: list[str]
):
    src, dest_path = folders.make_track(track), folders.music_path(dest)
    dest_path.parent.mkdir(exist_ok=True)
    stems_files = list(map(folders.make_track, stems))
    other = folders.make_track("Other.1.2.serato-stems")
    library = Library(folders.serato_dir)
    assert library.find_stems_files(src, use_cached=True) == sorted(stems_files)

    result = library.rename_track_file(src, dest_path)

    renamed_files = list(map(folders.music_path, renamed))
    assert all(map(Path.exists, renamed_files)), "stems files at their new names"
    assert not any(map(Path.exists, stems_files)), "and gone from their old ones"
    assert other.exists(), "another track's stems file left as it was"
    assert result.files_renamed == dict(zip([src, *stems_files], [dest_path, *renamed_files], strict=True)), (
        "the track's file, then its stems files"
    )
    assert library.find_stems_files(dest_path, use_cached=True) == sorted(renamed_files), "a cached lookup sees them"


def test_rename_track_file_refuses_to_overwrite_a_stems_file(folders: LibraryFolders, file_writes: list[str]):
    src, dest = folders.make_track("Old.mp3"), folders.music_path("New.mp3")
    stems = folders.make_track("Old.1.2.serato-stems")
    taken = folders.make_track("New.1.2.serato-stems")
    folders.add_to_database(src)
    file_writes.clear()

    with pytest.raises(FileExistsError, match=re.escape(str(taken))):
        Library(folders.serato_dir).rename_track_file(src, dest)

    assert src.exists(), "the track left in place"
    assert stems.exists(), "its stems file left in place"
    assert file_writes == [], "nothing saved"


def test_rename_track_file_not_in_the_library(folders: LibraryFolders, file_writes: list[str]):
    src, dest = folders.make_track("Unimported.mp3"), folders.music_path("New.mp3")
    file_writes.clear()

    result = Library(folders.serato_dir).rename_track_file(src, dest)

    assert dest.exists(), "file still at its new path"
    assert not src.exists(), "file still gone from its old path"
    assert result.library_files_changed == [], "no library file changed"
    assert file_writes == [], "nothing saved"


def test_remove_track_files(folders: LibraryFolders, file_writes: list[str]):
    removed, missing, kept = map(folders.make_track, ["Removed.mp3", "Missing.mp3", "Kept.mp3"])
    folders.add_to_database(removed, missing, kept)
    folders.make_crate("With", [removed, kept])
    folders.make_crate("Without", [kept])
    folders.make_crate("Smart", [missing], SmartCrate)
    folders.make_crate(STEMS_CRATE_NAME, [removed, kept])
    missing.unlink()
    file_writes.clear()

    library = Library(folders.serato_dir)
    result = library.remove_track_files([removed, missing], delete_files=True)

    assert not removed.exists(), "file deleted"
    assert kept.exists(), "other file kept"
    assert result.files_deleted == [removed], "lists only the file that was there to delete"
    assert sorted(file_writes) == sorted([DatabaseV2.FILENAME, "With.crate", "Smart.scrate", "Stems.crate"]), (
        "only those with it"
    )
    assert sorted(result.library_files_changed) == file_paths_named(library, file_writes)
    kept_path = home_relpath(kept)
    db_paths = track_paths(library.database)
    assert kept_path in db_paths, "other track kept in db"
    for track in [removed, missing]:
        assert home_relpath(track) not in db_paths, f"{track} removed from db, even if missing"
    for crate in library.crates:
        assert track_paths(crate) == [kept_path], f"{crate.filepath} has only the kept track"
    assert track_paths(library.smart_crates[0]) == [], "missing track removed from smart crate"
    assert library.stems_crate is not None
    assert track_paths(library.stems_crate) == [kept_path], "removed track removed from the Stems crate"


def test_remove_track_files_from_the_library_only(folders: LibraryFolders, file_writes: list[str]):
    removed = folders.make_track("Removed.mp3")
    stems = folders.make_track("Removed.1.2.serato-stems")
    folders.add_to_database(removed)
    file_writes.clear()

    library = Library(folders.serato_dir)
    result = library.remove_track_files([removed], delete_files=False)

    assert removed.exists(), "file kept"
    assert stems.exists(), "stems file kept"
    assert result.files_deleted == [], "no file deleted"
    assert home_relpath(removed) not in track_paths(library.database), "removed from the db"
    assert file_writes == [DatabaseV2.FILENAME]


def test_remove_track_files_deletes_their_stems_files(folders: LibraryFolders):
    removed, missing = folders.make_track("Removed.mp3"), folders.music_path("Missing.mp3")
    stems = [
        folders.make_track("Removed.1.2.serato-stems"),
        folders.make_track("Removed.2.0.serato-stems"),
        folders.make_track("Missing.1.2.serato-stems"),
    ]

    library = Library(folders.serato_dir)
    assert library.find_stems_files(removed, use_cached=True) == list(map(Path, stems[:2]))

    result = library.remove_track_files([removed, missing], delete_files=True)

    assert not any(map(Path.exists, stems)), "every stems file deleted, even the missing track's"
    assert result.files_deleted == list(map(Path, [removed, *stems])), "each track's file, then its stems files"
    assert library.find_stems_files(removed, use_cached=True) == [], "a cached lookup sees them deleted"


# a name too long for the filesystem, which Path.exists raises for on Python 3.12 and 3.13
TOO_LONG_NAME = f"{'M' * 300}.mp3"


@pytest.mark.parametrize(
    "name", [pytest.param("Missing.mp3", id="missing"), pytest.param(TOO_LONG_NAME, id="too long")]
)
def test_remove_track_files_refuses_missing_files(folders: LibraryFolders, file_writes: list[str], name: str):
    present, missing = folders.make_track("Present.mp3"), folders.music_path(name)
    folders.add_to_database(present, missing)
    file_writes.clear()

    with pytest.raises(FileNotFoundError, match=re.escape(name)):
        Library(folders.serato_dir).remove_track_files([present, missing], delete_files=True, missing_ok=False)

    assert present.exists(), "the other file kept"
    assert file_writes == [], "nothing saved"
    assert home_relpath(present) in track_paths(DatabaseV2(folders.db_file)), "db unchanged"


def test_remove_track_files_skips_a_file_it_cant_stat(folders: LibraryFolders):
    too_long = folders.music_path(TOO_LONG_NAME)
    folders.add_to_database(too_long)

    result = Library(folders.serato_dir).remove_track_files([too_long], delete_files=True)

    assert result.files_deleted == [], "none deleted, as for a missing file"
    assert home_relpath(too_long) not in track_paths(DatabaseV2(folders.db_file)), "removed from the db"


def test_batch_writes_each_changed_file_once(folders: LibraryFolders, file_writes: list[str]):
    first, second, removed = map(folders.make_track, ["First.mp3", "Second.mp3", "Removed.mp3"])
    folders.add_to_database(first, second, removed)
    folders.make_crate("With", [first, second])
    folders.make_crate("Without", [removed])
    file_writes.clear()

    library = Library(folders.serato_dir)
    new_first, new_second = map(folders.music_path, ["New First.mp3", "New Second.mp3"])
    with library.batch():
        library.rename_track_file(first, new_first)
        library.rename_track_file(second, new_second)
        removed_result = library.remove_track_files([removed], delete_files=True)

        assert file_writes == [], "nothing written yet"
        # though they aren't written until the block ends
        assert sorted(removed_result.library_files_changed) == file_paths_named(
            library, [DatabaseV2.FILENAME, "Without.crate"]
        ), "lists the files it changed"
        assert new_first.exists(), "track file renamed right away"
        assert not removed.exists(), "track file deleted right away"

    assert sorted(file_writes) == sorted([DatabaseV2.FILENAME, "With.crate", "Without.crate"]), "each once"
    new_paths = list(map(home_relpath, [new_first, new_second]))
    db_paths = track_paths(library.database)
    for path in new_paths:
        assert path in db_paths, "db path updated"
    assert home_relpath(removed) not in db_paths, "track removed from db"
    # by name: crates are listed in directory order, which isn't sorted on every filesystem
    crate = next(c for c in library.crates if c.filepath.name == "With.crate")
    assert track_paths(crate) == new_paths, "crate paths updated"


def test_batch_saves_when_the_block_raises(folders: LibraryFolders, file_writes: list[str]):
    src, dest = folders.make_track("Old.mp3"), folders.music_path("New.mp3")
    folders.add_to_database(src)
    file_writes.clear()

    library = Library(folders.serato_dir)

    def rename_then_fail():
        with library.batch():
            library.rename_track_file(src, dest)
            raise RuntimeError("stopped partway")

    with pytest.raises(RuntimeError, match="stopped partway"):  # the exception still propagates
        rename_then_fail()

    assert file_writes == [DatabaseV2.FILENAME]
    assert home_relpath(dest) in track_paths(library.database), "points at renamed file"


def test_nested_batch_saves_when_the_outermost_ends(folders: LibraryFolders, file_writes: list[str]):
    first, second = folders.make_track("First.mp3"), folders.make_track("Second.mp3")
    folders.add_to_database(first, second)
    file_writes.clear()

    library = Library(folders.serato_dir)
    with library.batch():
        with library.batch():
            library.rename_track_file(first, folders.music_path("New First.mp3"))
        assert file_writes == [], "inner batch doesn't save"
        library.rename_track_file(second, folders.music_path("New Second.mp3"))

    assert file_writes == [DatabaseV2.FILENAME], "outer batch saves once"


def test_save_writes_direct_changes_serializing_each_parsed_file_once(folders: LibraryFolders, file_writes: list[str]):
    track = folders.make_track("Track.mp3")
    folders.add_to_database(track)
    folders.make_crate("Crate", [track])
    file_writes.clear()

    library = Library(folders.serato_dir)
    set_genre(library.database, track)
    _ = library.crates
    with mock.patch.object(SeratoBinFile, "to_bytes", autospec=True, side_effect=SeratoBinFile.to_bytes) as to_bytes:
        assert library.save() == [library.database.filepath], "returns the files written"

    # the changed database and the unchanged crate, serialized once each
    assert sorted(c.args[0].filepath.name for c in to_bytes.call_args_list) == sorted(
        [DatabaseV2.FILENAME, "Crate.crate"]
    )
    assert file_writes == [DatabaseV2.FILENAME], "only the changed database written"
    assert folders.db_values(DatabaseV2.Fields.GENRE)[home_relpath(track)] == "House"


def test_save_writes_a_passed_database_before_it_is_read(folders: LibraryFolders, file_writes: list[str]):
    track = folders.make_track("Track.mp3")
    folders.add_to_database(track)
    database = DatabaseV2(folders.db_file)
    set_genre(database, track)
    file_writes.clear()

    library = Library(folders.serato_dir, database=database)
    assert library.save() == [database.filepath]

    assert "database" not in vars(library), "save doesn't read library.database"
    assert file_writes == [DatabaseV2.FILENAME]
    assert folders.db_values(DatabaseV2.Fields.GENRE)[home_relpath(track)] == "House"


def test_save_skips_unchanged_and_unparsed_files(folders: LibraryFolders, file_writes: list[str]):
    folders.make_crate("Crate", [folders.make_track("Track.mp3")])
    file_writes.clear()

    library = Library(folders.serato_dir)
    assert library.save() == [], "nothing parsed"
    assert "database" not in vars(library), "save doesn't parse anything"

    _ = library.database, library.crates
    assert library.save() == [], "nothing changed"
    assert file_writes == []


def test_library_checks_for_serato_once_however_many_files_it_loads_or_saves(
    folders: LibraryFolders, serato_running: mock.Mock
):
    track = folders.make_track("Track.mp3")
    folders.add_to_database(track)
    crates = [folders.make_crate(name, [track]) for name in ("A", "B")]
    serato_running.reset_mock()  # for the setup's saves
    library = Library(folders.serato_dir)
    assert len(library.crates) == len(crates)
    assert serato_running.call_count == 1, "once for every crate it loads"
    _ = library.database
    library.save()
    assert serato_running.call_count == 2, "the database, and nothing to save"

    set_genre(library.database, track)
    for crate in library.crates:
        crate.add_tracks([folders.make_track("Other.mp3")])
    serato_running.reset_mock()
    serato_running.return_value = True
    with pytest.warns(SeratoRunningWarning, match="didn't save") as caught:
        assert library.save() == [], "none written"
    assert len(caught) == 3, "a warning for each file it didn't save"
    serato_running.return_value = False
    assert len(library.save()) == 3, "their changes kept, to save once Serato is closed"
    assert serato_running.call_count == 2, "once per save"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda library, track: library.rename_track_file(track, track.with_name("New.mp3")), id="rename"),
        pytest.param(lambda library, track: library.remove_track_files([track], delete_files=True), id="remove"),
        pytest.param(lambda library, track: library.set_db_track_tags(track, color=TrackColors.RED), id="set tags"),
        pytest.param(lambda library, track: library.delete_analysis([track]), id="delete analysis"),
    ],
)
def test_changing_track_files_raises_while_serato_is_open_changing_nothing(
    folders: LibraryFolders, file_writes: list[str], serato_running: mock.Mock, change
):
    track = copy_mp3(folders.music_dir)
    folders.add_to_database(track)
    before = track.read_bytes()
    file_writes.clear()
    serato_running.reset_mock()
    library = Library(folders.serato_dir)

    serato_running.return_value = True
    with pytest.raises(SeratoRunningError):
        change(library, track)
    assert track.read_bytes() == before, "the track file as it was"
    assert file_writes == []

    serato_running.return_value = False
    change(library, track)
    assert serato_running.call_count == 2, "checked once per call, not again at its saves"


def test_batch_checks_for_serato_once(folders: LibraryFolders, serato_running: mock.Mock):
    first, second = folders.make_track("First.mp3"), folders.make_track("Second.mp3")
    folders.add_to_database(first, second)
    serato_running.reset_mock()
    library = Library(folders.serato_dir)
    with library.batch():
        library.rename_track_file(first, folders.music_path("New First.mp3"))
        library.rename_track_file(second, folders.music_path("New Second.mp3"))
    assert serato_running.call_count == 1, "for both renames and the save"


def test_allow_serato_running_saves_anyway(folders: LibraryFolders, serato_running: mock.Mock):
    src, dest = folders.make_track("Old.mp3"), folders.music_path("New.mp3")
    folders.add_to_database(src)
    serato_running.return_value = True
    with allow_serato_running():
        Library(folders.serato_dir).rename_track_file(src, dest)
    serato_running.return_value = False
    assert home_relpath(dest) in track_paths(DatabaseV2(folders.db_file))


def test_set_db_track_tags(folders: LibraryFolders, file_writes: list[str]):
    track, other = copy_mp3(folders.music_dir, "Colored.mp3"), copy_mp3(folders.music_dir, "Other.mp3")
    folders.add_to_database(track, other)
    file_writes.clear()

    result = Library(folders.serato_dir).set_db_track_tags(track, color=TrackColors.PURPLE, beatgrid_locked=True)

    assert result.database_changed
    assert result.files_written == [track]
    assert file_writes == [DatabaseV2.FILENAME], "database saved once"
    tags = TrackCuesV2(track)
    assert tags.get_track_color() == TrackColors.PURPLE.value, "color set in tags"
    assert tags.is_beatgrid_locked() is True, "lock set in tags"
    colors, locks = folders.db_values(DatabaseV2.Fields.COLOR), folders.db_values(DatabaseV2.Fields.BEATGRID_LOCKED)
    assert colors[home_relpath(track)] == PURPLE_IN_DB, "color set in db, as 0xRRGGBB"
    assert locks[home_relpath(track)] is True, "lock set in db"
    assert home_relpath(other) not in colors, "other track's color left alone"
    assert home_relpath(other) not in locks, "other track's lock left alone"
    assert TrackCuesV2(other).get_track_color() == FIXTURE_COLOR, "other track's file left alone"


# key: (value, ID3 frame, database field); the frame holds the value as text, and the database as it is
TEXT_FRAMES = {
    "title": ("A Title", "TIT2", DatabaseV2.Fields.TITLE),
    "artist": ("An Artist", "TPE1", DatabaseV2.Fields.ARTIST),
    "album": ("An Album", "TALB", DatabaseV2.Fields.ALBUM),
    "genre": ("A Genre", "TCON", DatabaseV2.Fields.GENRE),
    "key": ("8A", "TKEY", DatabaseV2.Fields.KEY),
    "grouping": ("TAGGED", "TIT1", DatabaseV2.Fields.GROUPING),
    "publisher": ("A Publisher", "TPUB", DatabaseV2.Fields.PUBLISHER),
    "composer": ("A Composer", "TCOM", DatabaseV2.Fields.COMPOSER),
    "year": ("2020", "TDRC", DatabaseV2.Fields.YEAR),
    "remixer": ("A Remixer", "TPE4", DatabaseV2.Fields.REMIXER),
    "track_number": (3, "TRCK", DatabaseV2.Fields.TRACK_NUMBER),
    "disc_number": (2, "TPOS", DatabaseV2.Fields.DISC_NUMBER),
}


def test_set_db_track_tags_text_frames(folders: LibraryFolders):
    track = copy_mp3(folders.music_dir, "Text.mp3")
    folders.add_to_database(track)

    Library(folders.serato_dir).set_db_tracks_tags(
        {track: {key: value for key, (value, _, _) in TEXT_FRAMES.items()}}  # pyright: ignore[reportArgumentType]
    )

    frames = TrackTextFrames(track)
    assert {key: frames.get(frame_id) for key, (_, frame_id, _) in TEXT_FRAMES.items()} == {
        key: str(value) for key, (value, _, _) in TEXT_FRAMES.items()
    }, "file"
    saved = folders.db_track(track)
    assert {key: saved.get_value(field) for key, (_, _, field) in TEXT_FRAMES.items()} == {
        key: value for key, (value, _, _) in TEXT_FRAMES.items()
    }, "database"


def test_set_db_track_tags_comment(folders: LibraryFolders):
    track = copy_mp3(folders.music_dir, "Comment.mp3")
    folders.add_to_database(track)
    library = Library(folders.serato_dir)

    library.set_db_track_tags(track, comment="A Comment")
    assert TrackTextFrames(track).get(TrackTextFrames.Fields.COMMENT) == "A Comment", "file"
    assert folders.db_values(DatabaseV2.Fields.COMMENT)[home_relpath(track)] == "A Comment", "database"

    library.set_db_track_tags(track, comment="")
    assert TrackTextFrames(track).get(TrackTextFrames.Fields.COMMENT) is None, "removed from the file"
    assert home_relpath(track) not in folders.db_values(DatabaseV2.Fields.COMMENT), "removed from the database"


def test_set_db_track_tags_in_a_batch_saves_the_database_when_it_ends(folders: LibraryFolders, file_writes: list[str]):
    track = copy_mp3(folders.music_dir, "Colored.mp3")
    folders.add_to_database(track)
    file_writes.clear()

    library = Library(folders.serato_dir)
    with library.batch():
        assert library.set_db_track_tags(track, color=TrackColors.PURPLE).database_changed
        assert file_writes == [], "database not written yet"
        assert TrackCuesV2(track).get_track_color() == TrackColors.PURPLE.value, "file tagged right away"

    assert file_writes == [DatabaseV2.FILENAME]
    assert folders.db_values(DatabaseV2.Fields.COLOR)[home_relpath(track)] == PURPLE_IN_DB


@pytest.mark.parametrize(
    "spelling, second_as_path",
    [([], True), (["."], True), (["."], False)],
    ids=["a str and a Path", "a str and a Path spelled otherwise", "two strs spelled otherwise"],
)
def test_set_db_tracks_tags_refuses_a_track_given_twice(
    folders: LibraryFolders, file_writes: list[str], spelling: list[str], second_as_path: bool
):
    track = copy_mp3(folders.music_dir, "Twice.mp3")
    folders.add_to_database(track)
    file_writes.clear()
    # two keys, since they don't hash alike, but one track; Path drops a `.` folder from its spelling
    as_str = os.path.join(folders.music_dir, *spelling, "Twice.mp3")
    second: StrPath = track if second_as_path else str(track)
    tracks: dict[StrPath, DbTrackTags] = {as_str: {"title": "One"}, second: {"title": "Two"}}

    before = track.read_bytes()

    with pytest.raises(ValueError, match="more than once"):
        Library(folders.serato_dir).set_db_tracks_tags(tracks)

    assert track.read_bytes() == before, "the file unchanged"
    assert file_writes == [], "the database unchanged"


def test_set_db_tracks_tags_sets_each_its_own_values(folders: LibraryFolders, file_writes: list[str]):
    red, blue = copy_mp3(folders.music_dir, "Red.mp3"), copy_mp3(folders.music_dir, "Blue.mp3")
    folders.add_to_database(red, blue)
    file_writes.clear()

    # typed as a caller's own dict would be, which pyright checks Mapping's key type against exactly
    tracks: dict[Path, DbTrackTags] = {
        red: {"color": TrackColors.RED, "title": "Red"},
        blue: {"color": TrackColors.BLUE1, "title": "Blue"},
    }
    with mock.patch("serato_tools.db_track_props.Track", wraps=Track) as opened:
        Library(folders.serato_dir).set_db_tracks_tags(tracks)

    assert sorted(call.args[0] for call in opened.call_args_list) == sorted([red, blue]), "each file opened once"
    assert file_writes == [DatabaseV2.FILENAME], "database saved once for every track"
    colors = folders.db_values(DatabaseV2.Fields.COLOR)
    assert colors[home_relpath(red)] == RED_IN_DB
    assert colors[home_relpath(blue)] == BLUE1_IN_DB
    assert TrackCuesV2(red).get_track_color() == TrackColors.RED.value
    assert TrackCuesV2(blue).get_track_color() == TrackColors.BLUE1.value


# passed to each file's save, not to the deprecated parameter on its edits
@pytest.mark.filterwarnings("error::DeprecationWarning")
@pytest.mark.parametrize(
    "delete_tags_v1", [pytest.param(True, id="delete_tags_v1=True"), pytest.param(False, id="delete_tags_v1=False")]
)
def test_set_db_track_tags_deletes_tags_v1_unless_told_not_to(folders: LibraryFolders, delete_tags_v1: bool):
    track = copy_mp3(folders.music_dir, "Track.mp3")
    folders.add_to_database(track)

    Library(folders.serato_dir).set_db_track_tags(track, color=TrackColors.RED, delete_tags_v1=delete_tags_v1)

    assert has_tags_v1(track) == (not delete_tags_v1)


def test_set_db_tracks_tags_writes_only_what_changed(folders: LibraryFolders, file_writes: list[str]):
    changed, unchanged = copy_mp3(folders.music_dir, "Changed.mp3"), copy_mp3(folders.music_dir, "Unchanged.mp3")
    folders.add_to_database(changed, unchanged)
    library = Library(folders.serato_dir)
    library.set_db_track_tags(unchanged, color=TrackColors.GREY)
    file_writes.clear()

    result = library.set_db_track_tags(unchanged, color=TrackColors.GREY)
    assert not result.database_changed
    assert result.files_written == [], "file not written"
    assert file_writes == [], "database not saved"

    result = library.set_db_tracks_tags(
        {changed: {"color": TrackColors.PURPLE}, unchanged: {"color": TrackColors.GREY}}
    )
    assert result.database_changed
    assert result.files_written == [changed], "lists only the file it wrote"


def test_set_db_track_tags_creates_a_missing_tag(folders: LibraryFolders):
    track = copy_mp3_without_cues(folders.music_dir, "New.mp3")
    folders.add_to_database(track)

    Library(folders.serato_dir).set_db_track_tags(track, color=TrackColors.RED, beatgrid_locked=True)

    tags = TrackCuesV2(track)
    assert tags.get_track_color() == TrackColors.RED.value, "color added to the file"
    assert tags.is_beatgrid_locked() is True, "lock added to the file"
    assert folders.db_values(DatabaseV2.Fields.COLOR)[home_relpath(track)] == RED_IN_DB


def _then_a_track_with(tags: dict[str, object]):
    """A batch of the first track's color, then a second track with `tags`."""
    return lambda folders, first: {first: {"color": TrackColors.RED}, copy_mp3(folders.music_dir, "Second.mp3"): tags}


@pytest.mark.parametrize(
    "tracks, error, message",
    [
        pytest.param(
            lambda _folders, first: {first: {"color": TrackColors.RED, "loudness": 5}},
            ValueError,
            "unknown track tags",
            id="an unknown key",
        ),
        pytest.param(
            lambda _folders, first: {first: {"color": TrackColors.RED}, "Second.flac": {"beatgrid_locked": True}},
            ValueError,
            "unsupported file type",
            id="a later track's file unreadable",
        ),
        pytest.param(
            _then_a_track_with({"track_number": -1}),
            ValueError,
            "holds a number from 0 to 4294967295, not -1",
            id="a later track's number the database can't hold",
        ),
        pytest.param(
            _then_a_track_with({"color": "red"}),
            DataTypeError,
            "must be TrackColors when field is color",
            id="a later track's color as text",
        ),
        pytest.param(
            _then_a_track_with({"beatgrid_locked": "yes"}),
            DataTypeError,
            "must be bool when field is beatgrid_locked",
            id="a later track's lock as text",
        ),
        pytest.param(
            _then_a_track_with({"title": 5}),
            DataTypeError,
            "must be str when field is title",
            id="a later track's title as a number",
        ),
        pytest.param(
            _then_a_track_with({"rating": 6}),
            ValueError,
            "0 to 5 stars",
            id="a later track's rating above 5 stars",
        ),
        pytest.param(
            _then_a_track_with({"rating_emoji": 1}),
            DataTypeError,
            "must be str when field is rating_emoji",
            id="a later track's emoji as a number",
        ),
        # a bool is an int, but True isn't a track number
        pytest.param(
            _then_a_track_with({"track_number": True}),
            DataTypeError,
            "must be int when field is track_number",
            id="a later track's number as a bool",
        ),
    ],
)
def test_set_db_tracks_tags_failing_changes_nothing(
    folders: LibraryFolders, file_writes: list[str], tracks, error: type[Exception], message: str
):
    first = copy_mp3(folders.music_dir, "First.mp3")
    folders.add_to_database(first)
    batch = tracks(folders, first)
    file_writes.clear()

    with pytest.raises(error, match=message):
        Library(folders.serato_dir).set_db_tracks_tags(batch)
    assert file_writes == [], "database not saved"
    assert TrackCuesV2(first).get_track_color() == FIXTURE_COLOR, "first file not changed"


def test_set_db_tracks_tags_with_no_values_doesnt_open_the_file(folders: LibraryFolders):
    # an unsupported file type would raise when opened
    result = Library(folders.serato_dir).set_db_tracks_tags({"Unopened.flac": {}})
    assert not result.database_changed
    assert result.files_written == []


def test_set_db_track_tags_track_not_in_database_warns(folders: LibraryFolders, caplog: pytest.LogCaptureFixture):
    track = copy_mp3(folders.music_dir, "Unknown.mp3")

    with caplog.at_level(logging.WARNING):
        result = Library(folders.serato_dir).set_db_track_tags(track, color=TrackColors.RED)

    assert not result.database_changed, "database unchanged"
    assert result.files_written == [track], "file still written"
    assert "isn't in the database" in caplog.text
    assert TrackCuesV2(track).get_track_color() == TrackColors.RED.value, "file still set"


@pytest.fixture
def root_sqlite(location_database: Path) -> RootSqlite:
    return RootSqlite(location_database)


def test_set_db_track_tags_rating(folders: LibraryFolders, root_sqlite: RootSqlite, file_writes: list[str]):
    track, other = copy_mp3(folders.music_dir, "Rated.mp3"), copy_mp3(folders.music_dir, "Other.mp3")
    folders.add_to_database(track, other)
    root_sqlite.add_track(home_relpath(track))
    root_sqlite.add_track(home_relpath(other))
    file_writes.clear()

    result = Library(folders.serato_dir).set_db_track_tags(track, rating=4, rating_emoji="🔥")

    assert result.sqlite_changed
    assert not result.database_changed, "database V2 has no field for either"
    assert file_writes == [], "database V2 not written"
    assert result.files_written == [track]
    rating = TrackRating(track)
    assert (rating.get_stars(), rating.get_emoji()) == (4, "🔥"), "file"
    assert root_sqlite.revision == 11, "raised, so Serato syncs master.sqlite"
    assert root_sqlite.track(home_relpath(track)) == {"rating": 0.8, "emoji": "🔥", "revision": 11}
    assert root_sqlite.track(home_relpath(other)) == {"rating": None, "emoji": "", "revision": 1}, "left alone"


def test_set_db_track_tags_rating_unchanged_leaves_the_revision(folders: LibraryFolders, root_sqlite: RootSqlite):
    track = copy_mp3(folders.music_dir, "Rated.mp3")
    folders.add_to_database(track)
    root_sqlite.add_track(home_relpath(track), rating=0.6, emoji="★")

    # 0 stars for a track never rated leaves it NULL, as the file is left without a rating
    result = Library(folders.serato_dir).set_db_tracks_tags({track: {"rating_emoji": "★"}})

    assert not result.sqlite_changed
    assert root_sqlite.revision == 10
    assert root_sqlite.track(home_relpath(track))["revision"] == 1


def test_set_db_track_tags_clearing_a_rating_never_set_leaves_it_null(folders: LibraryFolders, root_sqlite: RootSqlite):
    track = copy_mp3(folders.music_dir, "Unrated.mp3")
    folders.add_to_database(track)
    root_sqlite.add_track(home_relpath(track))

    result = Library(folders.serato_dir).set_db_track_tags(track, rating=0)

    assert not result.sqlite_changed
    assert root_sqlite.track(home_relpath(track))["rating"] is None


def test_set_db_track_tags_rating_without_serato_4_sets_only_the_file(folders: LibraryFolders, location_database: Path):
    track = copy_mp3(folders.music_dir, "Rated.mp3")
    folders.add_to_database(track)

    result = Library(folders.serato_dir).set_db_track_tags(track, rating=3)

    assert not result.sqlite_changed
    assert TrackRating(track).get_stars() == 3
    assert not location_database.exists(), "not made"


# a location database without the track
@pytest.mark.usefixtures("root_sqlite")
def test_set_db_track_tags_rating_of_a_track_serato_4_doesnt_hold_warns(
    folders: LibraryFolders, caplog: pytest.LogCaptureFixture
):
    track = copy_mp3(folders.music_dir, "Rated.mp3")
    # nor in database V2, which doesn't hold a rating, so isn't looked in

    with caplog.at_level(logging.WARNING):
        result = Library(folders.serato_dir).set_db_track_tags(track, rating=3)

    assert not result.sqlite_changed
    assert "isn't in Serato 4's library database" in caplog.text
    assert "isn't in the database" not in caplog.text
    assert TrackRating(track).get_stars() == 3, "file still set"


def test_set_db_track_tags_rating_refuses_an_untested_version_before_changing_anything(
    folders: LibraryFolders, location_database: Path
):
    track = copy_mp3(folders.music_dir, "Rated.mp3")
    folders.add_to_database(track)
    RootSqlite(location_database, version=203)

    with pytest.raises(ValueError, match="untested library database version 203"):
        Library(folders.serato_dir).set_db_track_tags(track, rating=3)
    assert TrackRating(track).get_stars() == 0, "file not changed"


def test_set_db_track_tags_without_track_tags_extra(folders: LibraryFolders):
    # a fresh interpreter, with mutagen blocked as if the track_tags extra weren't installed
    code = """if True:
        import sys
        sys.modules["mutagen"] = None
        from serato_tools.library import Library
        library = Library(sys.argv[1])
        library.database  # the rest of Library still works
        try:
            library.set_db_track_tags("track.mp3", beatgrid_locked=True)
        except ImportError as error:
            print(error)
    """
    result = subprocess.run(
        [sys.executable, "-c", code, folders.serato_dir], capture_output=True, text=True, check=True
    )
    assert 'pip install "serato-tools[track_tags]"' in result.stdout


ANALYZED: SeratoBinFile.EntryList = [(DatabaseV2.Fields.OVERVIEW_BUILT, True)]


def has_beatgrid(path: Path) -> bool:
    return f"GEOB:{GeobKeys.BEATGRID}" in Track(path).tagfile


# what the file keeps is Track.delete_analysis', and which tracks the database marks is DatabaseV2.set_unanalyzed's,
# both tested on their own, so these check only that delete_analysis does both, and what it adds: the lock and saving
def test_delete_analysis(folders: LibraryFolders, file_writes: list[str]):
    track = copy_mp3(folders.music_dir, "Replaced.mp3")
    folders.add_to_database(track, fields=ANALYZED)
    file_writes.clear()

    result = Library(folders.serato_dir).delete_analysis([track])

    assert result.database_changed
    assert result.files_written == [track]
    assert file_writes == [DatabaseV2.FILENAME], "database saved once"
    assert not has_beatgrid(track), "analysis deleted from the file"
    assert folders.db_track(track).get_value(DatabaseV2.Fields.OVERVIEW_BUILT) is False, "marked in the database"


def test_delete_analysis_with_a_locked_beatgrid_raises_and_changes_nothing(
    folders: LibraryFolders, file_writes: list[str]
):
    unlocked, locked = copy_mp3(folders.music_dir, "Unlocked.mp3"), copy_mp3(folders.music_dir, "Locked.mp3")
    folders.add_to_database(unlocked, locked, fields=ANALYZED)
    library = Library(folders.serato_dir)
    library.set_db_track_tags(locked, beatgrid_locked=True)
    file_writes.clear()

    with pytest.raises(ValueError, match="include_locked"):
        library.delete_analysis([unlocked, locked])

    assert has_beatgrid(unlocked), "the unlocked track's file left alone too"
    assert has_beatgrid(locked)
    assert file_writes == [], "database not saved"


def test_delete_analysis_include_locked_unlocks(folders: LibraryFolders):
    track = copy_mp3(folders.music_dir, "Locked.mp3")
    folders.add_to_database(track, fields=ANALYZED)
    library = Library(folders.serato_dir)
    library.set_db_track_tags(track, beatgrid_locked=True)

    library.delete_analysis([track], include_locked=True)

    assert TrackCuesV2(track).is_beatgrid_locked() is False, "unlocked in the file"
    assert folders.db_track(track).get_value(DatabaseV2.Fields.BEATGRID_LOCKED) is False, "unlocked in the database"


def test_delete_analysis_in_a_batch_saves_the_database_when_it_ends(folders: LibraryFolders, file_writes: list[str]):
    track = copy_mp3(folders.music_dir, "Replaced.mp3")
    folders.add_to_database(track, fields=ANALYZED)
    file_writes.clear()

    library = Library(folders.serato_dir)
    with library.batch():
        library.delete_analysis([track])
        assert file_writes == [], "database not written yet"

    assert file_writes == [DatabaseV2.FILENAME]


def test_methods_take_str_paths_and_return_paths(folders: LibraryFolders):
    track = copy_mp3(folders.music_dir, "Track.mp3")
    renamed = folders.music_path("Renamed.mp3")
    folders.add_to_database(track)
    library = Library(str(folders.serato_dir))
    assert library.serato_dir == folders.serato_dir

    assert library.set_db_track_tags(str(track), title="A Title").files_written == [track]
    assert library.delete_analysis([str(track)]).files_written == [track]
    result = library.rename_track_file(str(track), str(renamed))
    assert result.files_renamed == {track: renamed}
    assert result.library_files_changed == [folders.db_file]
    assert home_relpath(renamed) in track_paths(library.database), "renamed in the database"
    assert library.remove_track_files([str(renamed)], delete_files=True).files_deleted == [renamed]
