import argparse
import logging
import os
import unicodedata
import warnings
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from serato_tools import usb_export
from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library
from serato_tools.smart_crate import SmartCrate
from serato_tools.utils import StrPath, cli, files
from serato_tools.utils.serato_process import SeratoRunningWarning

from test.helpers.bin_files import LibraryFolders, home_relpath
from test.helpers.cli import cli_args
from test.helpers.files import copy_into, mock_files
from test.helpers.platforms import POSIX_ONLY, WINDOWS_ONLY

# the folder on the drive the tests export tracks to
DEST_TRACKS = "Tracks"
# Serato's crate order file, trimmed from a real library's: UTF-16-BE with \n line endings, and a smart crate's
# subcrates separated with ≫≫
ORDER_FILE = Path("test/data/neworder.pref")
# Serato's collapsed crates file, from a real library: Pop, Rap, Rock, etc. and Sets, a record each
COLLAPSED_FILE = Path("test/data/collapsed.pref")


def read_pref_file(path: Path) -> list[str]:
    """The order or collapsed file's lines, decoded as Serato writes it, so a byte out of place fails to decode."""
    return path.read_bytes().decode("utf-16-be").split("\n")


@dataclass
class Export(LibraryFolders):
    """A source library and music folder, and a drive to export them to."""

    drive: Path

    def __post_init__(self):
        super().__post_init__()
        mock_files({self.serato_dir / Crate.LIB_DIR: [], self.drive: []})

    @property
    def library(self) -> Library:
        """The source library, to export from."""
        return Library(self.serato_dir)

    def copy_to_drive(
        self,
        crate_files: Iterable[StrPath],
        tracks_dir: StrPath = DEST_TRACKS,
        *,
        dest_root_crate: str | None = None,
        delete_unused_tracks: bool = False,
    ):
        """Exports `crate_files` from the source library to the drive, with its tracks in `tracks_dir`."""
        usb_export.copy_crates_to_usb(
            library=self.library,
            crate_files=crate_files,
            dest_drive_root=self.drive,
            dest_tracks_relpath=tracks_dir,
            dest_root_crate=dest_root_crate,
            delete_unused_tracks=delete_unused_tracks,
        )

    def exported_database(self) -> DatabaseV2:
        return DatabaseV2(self.on_drive("_Serato_", DatabaseV2.FILENAME))

    def on_drive(self, *parts: StrPath) -> Path:
        return self.drive.joinpath(*parts)


@pytest.fixture
def export(tmp_path: Path) -> Export:
    """A library in tmp_path, which isn't a drive's root, so its track paths are stored as the home library's are."""
    return Export(
        serato_dir=tmp_path / "_Serato_",
        music_dir=tmp_path / "Music",
        drive=tmp_path / "Drive",
    )


@pytest.fixture
def external_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Export:
    """A library at the root of a drive of its own, Source, as Serato keeps one on an external drive."""
    # resolved, so the paths the library resolves its tracks to match the ones the test made them at
    source = tmp_path.resolve() / "Source"
    mounted = os.path.normcase(source)
    # os.path.ismount, which Path.is_mount calls
    monkeypatch.setattr(os.path, "ismount", lambda p: os.path.normcase(p) == mounted)
    return Export(serato_dir=source / "_Serato_", music_dir=source / "Music", drive=tmp_path.resolve() / "USB")


def test_copy_crates_to_usb(export: Export):
    a, b, not_exported = export.make_track("A.mp3", b"a"), export.make_track("B.mp3", b"b"), export.make_track("C.mp3")
    stems = export.make_track("B.serato-stems", b"stems")
    export.add_to_database(a, b, fields=[(DatabaseV2.Fields.PLAYED, True)])
    crates = [export.make_crate("House", [a, b]), export.make_crate("Deep", [b])]
    export.make_crate(os.path.join("Serato Stems", "Stems"), [b, not_exported])
    stale, history = mock_files(
        {export.on_drive("_Serato_"): [{str(Crate.LIB_DIR): ["Old.crate"], "History": ["history.database"]}]}
    )

    export.copy_to_drive(crates, dest_root_crate="Root")

    # as Serato stores paths on a drive: from its root
    on_drive = [f"{DEST_TRACKS}/A.mp3", f"{DEST_TRACKS}/B.mp3"]
    exported_crates = export.drive / "_Serato_" / Crate.LIB_DIR
    assert sorted(os.listdir(exported_crates)) == [
        "Root%%Deep.crate",
        "Root%%House.crate",
        "Serato Stems",
    ], "inside the root crate"
    assert Crate(exported_crates / "Root%%House.crate").get_track_relpaths() == on_drive
    assert Crate(exported_crates / "Root%%Deep.crate").get_track_relpaths() == on_drive[1:]
    stems_crate = Crate(Library(export.drive).stems_crate_file)
    assert stems_crate.get_track_relpaths() == on_drive[1:], "the stems crate, with only the exported tracks"

    db = export.exported_database()
    assert db.get_track_relpaths() == on_drive, "only the crates' tracks, at their new paths"
    assert all(t.get_value(DatabaseV2.Fields.PLAYED) is False for t in db.get_tracks()), "played reset"

    assert not stale.exists(), "the drive's old crates replaced"
    assert history.exists(), "the rest of the drive's _Serato_ folder kept"
    copied = {"A.mp3": a, "B.mp3": b, "B.serato-stems": stems}
    assert sorted(os.listdir(export.on_drive(DEST_TRACKS))) == sorted(copied), "only the exported crates' tracks"
    for name, src in copied.items():
        assert export.on_drive(DEST_TRACKS, name).read_bytes() == src.read_bytes(), f"{name} copied"


@pytest.fixture
def fixture_crates(export: Export) -> list[Path]:
    """Crates named as in the order and collapsed fixtures: a regular one, a smart subcrate, and a regular subcrate."""
    a = export.make_track("A.mp3")
    copy_into(export.serato_dir, ORDER_FILE)
    copy_into(export.serato_dir, COLLAPSED_FILE)
    return [
        export.make_crate("House & Techno", [a]),
        export.make_crate("Bass≫≫Riddim≫≫Wonky Monxxy Riddim", [a], SmartCrate),
        export.make_crate("Sets%%Riddim TODO%%Riddim MIX", [a]),
    ]


@pytest.mark.parametrize("root", [None, "Root"])
def test_copy_crates_to_usb_copies_the_crate_order(export: Export, fixture_crates: list[Path], root: str | None):
    export.copy_to_drive(fixture_crates, dest_root_crate=root)

    prefix = f"{root}%%" if root else ""
    assert read_pref_file(export.on_drive("_Serato_", "neworder.pref")) == [
        "[begin record]",
        *([f"[crate]{root}"] if root else []),
        "[crate]Stems",
        f"[crate]{prefix}House & Techno",
        f"[crate]{prefix}Bass",
        f"[crate]{prefix}Bass%%Riddim",
        f"[crate]{prefix}Bass%%Riddim%%Wonky Monxxy Riddim",
        f"[crate]{prefix}Sets",
        f"[crate]{prefix}Sets%%Riddim TODO",
        f"[crate]{prefix}Sets%%Riddim TODO%%Riddim MIX",
        "[end record]",
        "",
    ], "only the exported crates and their parents, a smart crate named as the regular crate it's exported as"
    assert export.on_drive("_Serato_", Crate.LIB_DIR, f"{prefix}Bass%%Riddim%%Wonky Monxxy Riddim.crate").is_file(), (
        "the smart crate's file named as its line is"
    )


@pytest.mark.parametrize("root", [None, "Root"])
def test_copy_crates_to_usb_copies_the_collapsed_crates(export: Export, fixture_crates: list[Path], root: str | None):
    export.copy_to_drive(fixture_crates, dest_root_crate=root)

    prefix = f"{root}%%" if root else ""
    assert read_pref_file(export.on_drive("_Serato_", "collapsed.pref")) == [
        "[begin record]",
        f"[playlist]{prefix}Sets",
        "[end record]",
        "",
    ], "only an exported crate's record, without the record of one that isn't"


@pytest.mark.parametrize(
    "content", [pytest.param(None, id="none"), pytest.param("[crate]Sets\n", id="not as Serato writes it")]
)
def test_copy_crates_to_usb_skips_a_collapsed_file_it_cant_copy(
    export: Export, fixture_crates: list[Path], content: str | None
):
    collapsed = export.serato_dir / "collapsed.pref"
    collapsed.unlink()
    if content is not None:
        collapsed.write_bytes(content.encode("utf-16-be"))

    export.copy_to_drive(fixture_crates)

    assert not export.on_drive("_Serato_", "collapsed.pref").exists(), "the rest of the export still done"
    assert export.on_drive("_Serato_", "neworder.pref").exists()


def test_copy_crates_to_usb_copies_only_changed_files(export: Export):
    a, b = export.make_track("A.mp3", b"a"), export.make_track("B.mp3", b"b")
    crates = [export.make_crate("House", [a, b])]
    export.copy_to_drive(crates)

    with (
        mock.patch.object(files.shutil, "copy2", wraps=files.shutil.copy2) as copy2,
        mock.patch.object(files.os, "stat", wraps=os.stat) as stat,
    ):
        export.copy_to_drive(crates)
        assert copy2.call_count == 0, "nothing changed, so nothing copied"
        # os.stat, which os.path.exists calls too: a call to the drive for each copy, which an export makes per track
        statted = Counter(
            os.path.normcase(os.path.normpath(path))
            for path in (call.args[0] for call in stat.call_args_list)
            if isinstance(path, str | os.PathLike)
        )
        each_file = [a, b, export.on_drive(DEST_TRACKS, "A.mp3"), export.on_drive(DEST_TRACKS, "B.mp3")]
        assert [statted[os.path.normcase(f)] for f in each_file] == [1, 1, 1, 1], "each track and its copy statted once"

        export.make_track("B.mp3", b"b changed")
        export.copy_to_drive(crates)
    assert [os.path.basename(c.args[0]) for c in copy2.call_args_list] == ["B.mp3"]
    assert export.on_drive(DEST_TRACKS, "B.mp3").read_bytes() == b"b changed"


@pytest.mark.parametrize(
    "mtime_offset, content, compared, copied",
    [
        # FAT32 stores modification times to 2 seconds, so a copy's is rarely exactly the track's
        pytest.param(1.5, b"a", False, False, id="copy's time rounded by the drive"),
        pytest.param(60, b"a", True, False, id="same contents, older copy"),
        pytest.param(60, b"x", True, True, id="same size, changed"),
    ],
)
def test_copy_crates_to_usb_compares_a_copy_only_when_needed(
    export: Export, mtime_offset: float, content: bytes, compared: bool, copied: bool
):
    a = export.make_track("A.mp3", b"a")
    crates = [export.make_crate("House", [a])]
    export.copy_to_drive(crates)
    copy = export.on_drive(DEST_TRACKS, "A.mp3")
    copy.write_bytes(content)
    os.utime(copy, (a.stat().st_atime, a.stat().st_mtime - mtime_offset))

    with (
        mock.patch.object(files.filecmp, "cmp", wraps=files.filecmp.cmp) as cmp,
        mock.patch.object(files.shutil, "copy2", wraps=files.shutil.copy2) as copy2,
    ):
        export.copy_to_drive(crates)

    assert cmp.called == compared, "contents read only when the times are further apart than the drive rounds them"
    assert copy2.called == copied
    assert copy.read_bytes() == (b"a" if copied else content)


def test_copy_crates_to_usb_logs_a_missing_file(export: Export, caplog: pytest.LogCaptureFixture):
    a, gone = export.make_track("A.mp3", b"a"), export.music_dir / "Gone.mp3"
    crates = [export.make_crate("House", [a, gone])]

    with caplog.at_level(logging.ERROR):
        export.copy_to_drive(crates)

    assert f"does not exist - {gone}" in caplog.text
    assert export.on_drive(DEST_TRACKS, "A.mp3").read_bytes() == b"a", "the other track still copied"


def test_copy_crates_to_usb_skips_a_track_it_cant_read(
    export: Export, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
):
    a, unreadable = export.make_track("A.mp3", b"a"), export.make_track("Unreadable.mp3", b"u")
    crates = [export.make_crate("House", [a, unreadable])]
    real_stat = os.stat

    def stat_unless_unreadable(path: str | os.PathLike[str], **kwargs: bool) -> os.stat_result:
        # as for a folder the export may not read, such as one macOS keeps private
        if Path(path) == unreadable:
            raise PermissionError(f"not permitted: {path}")
        return real_stat(path, **kwargs)

    monkeypatch.setattr(files.os, "stat", stat_unless_unreadable)
    with caplog.at_level(logging.ERROR):
        export.copy_to_drive(crates)

    assert f"does not exist - {unreadable}" in caplog.text, "skipped as missing"
    assert export.on_drive(DEST_TRACKS, "A.mp3").read_bytes() == b"a", "the export finished"


def test_copy_crates_to_usb_logs_a_stems_file_gone_before_its_copied(export: Export, caplog: pytest.LogCaptureFixture):
    a = export.make_track("A.mp3", b"a")
    # found, then moved away by another program before it's copied
    gone = export.music_path("A.serato-stems")

    with (
        caplog.at_level(logging.ERROR),
        mock.patch.object(usb_export.StemsFinder, "find", return_value=[gone]),
    ):
        export.copy_to_drive([export.make_crate("House", [a])])

    assert f"does not exist - {gone}" in caplog.text
    assert export.on_drive(DEST_TRACKS, "A.mp3").read_bytes() == b"a", "the track still copied"


def test_copy_crates_to_usb_lists_each_track_folder_once(export: Export):
    tracks = [export.make_track(f"{name}.mp3", name.encode()) for name in "ABC"]

    with mock.patch("serato_tools.library.os.listdir", wraps=os.listdir) as listdir:
        export.copy_to_drive([export.make_crate("House", tracks)])

    listed = [os.path.normcase(os.path.normpath(call.args[0])) for call in listdir.call_args_list]
    assert listed.count(os.path.normcase(export.music_dir)) == 1, "listed once for its stems, for all three tracks"


def test_copy_crates_to_usb_raises_when_every_track_is_missing(export: Export):
    crates = [export.make_crate("House", [export.music_dir / "Gone.mp3"])]
    with pytest.raises(FileNotFoundError, match="none of the tracks were found"):
        export.copy_to_drive(crates)


def test_copy_crates_to_usb_works_while_serato_is_open(export: Export, serato_running: mock.Mock):
    a = export.make_track("A.mp3", b"a")
    export.add_to_database(a)
    crates = [export.make_crate("House", [a])]
    serato_running.reset_mock()  # for the setup's saves
    serato_running.return_value = True
    with warnings.catch_warnings():
        warnings.simplefilter("error", SeratoRunningWarning)
        export.copy_to_drive(crates)
    assert serato_running.call_count == 0, "Serato never writes to a drive, so it isn't checked"
    serato_running.return_value = False
    assert export.exported_database().get_track_relpaths() == [f"{DEST_TRACKS}/A.mp3"], "written to the drive"


def test_copy_crates_to_usb_takes_str_paths(export: Export):
    a = export.make_track("A.mp3", b"a")
    export.add_to_database(a)
    crate = export.make_crate("House", [a])
    usb_export.copy_crates_to_usb(
        library=export.library,
        crate_files=[str(crate)],
        dest_drive_root=str(export.drive),
        dest_tracks_relpath=DEST_TRACKS,
    )
    assert export.exported_database().get_track_relpaths() == [f"{DEST_TRACKS}/A.mp3"]


def test_copy_crates_to_usb_needs_the_drive_to_exist(export: Export):
    with pytest.raises(FileNotFoundError):
        usb_export.copy_crates_to_usb(
            library=export.library,
            crate_files=[],
            dest_drive_root=export.drive / "Missing",
            dest_tracks_relpath=DEST_TRACKS,
        )


@pytest.mark.parametrize(
    "bad_file, exported, error",
    [
        pytest.param(Crate.LIB_DIR / "Notes.txt", True, "not a crate file", id="not a crate"),
        pytest.param(Crate.LIB_DIR / "Broken.crate", True, "file ends partway", id="unreadable crate"),
        pytest.param(DatabaseV2.FILENAME, False, "file ends partway", id="unreadable database"),
        pytest.param(Library.STEMS_CRATE_RELPATH, False, "file ends partway", id="unreadable stems crate"),
    ],
)
def test_copy_crates_to_usb_writes_nothing_to_the_drive_for_a_file_it_cant_read(
    export: Export, bad_file: StrPath, exported: bool, error: str
):
    crates = [export.make_crate("House", [export.make_track("A.mp3", b"a")])]
    bad = export.serato_dir / bad_file
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"not a crate")
    mock_files({export.on_drive("_Serato_"): ["Old.txt"]})

    with pytest.raises(ValueError, match=error):
        export.copy_to_drive([*crates, bad] if exported else crates)

    assert os.listdir(export.on_drive("_Serato_")) == ["Old.txt"], "the drive's library left as it was"


def test_copy_crates_to_usb_skips_an_order_file_it_cant_read(export: Export, caplog: pytest.LogCaptureFixture):
    crates = [export.make_crate("House", [export.make_track("A.mp3", b"a")])]
    # an odd number of bytes, which isn't UTF-16
    (export.serato_dir / "neworder.pref").write_bytes(b"abc")

    with caplog.at_level(logging.WARNING):
        export.copy_to_drive(crates)

    assert "can't read neworder.pref" in caplog.text
    assert not export.on_drive("_Serato_", "neworder.pref").exists(), "Serato's default order on the drive"
    assert export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate").is_file(), "the crates still exported"
    assert export.on_drive(DEST_TRACKS, "A.mp3").read_bytes() == b"a", "the tracks still copied"


def test_copy_crates_to_usb_copies_each_tracks_own_stems(export: Export):
    # the old prefix match took "A Extended"'s for "A.mp3" too
    tracks = list(map(export.make_track, ["A.mp3", "A Extended.mp3", "D.mp3"]))
    stems = {
        name: export.make_track(name, name.encode())
        for name in [
            "A.1.2.serato-stems",
            "A.2.0.serato-stems",
            "A Extended.1.2.serato-stems",
            "D.serato-stems",
        ]
    }

    export.copy_to_drive([export.make_crate("House", tracks)])

    for name, src in stems.items():
        assert export.on_drive(DEST_TRACKS, name).read_bytes() == src.read_bytes(), f"{name} copied"


def test_copy_crates_to_usb_puts_tracks_sharing_a_filename_in_subfolders(export: Export):
    # FAT32 and exFAT drives ignore case, so "a.MP3" would overwrite "A.mp3"
    tracks = {
        f"{DEST_TRACKS}/A.mp3": export.make_track("M1/A.mp3", b"m1"),
        f"{DEST_TRACKS}/M2/A.mp3": export.make_track("M2/A.mp3", b"m2"),
        f"{DEST_TRACKS}/M3/a.MP3": export.make_track("M3/a.MP3", b"m3"),
        f"{DEST_TRACKS}/M2 (2)/A.mp3": export.make_track("Other/M2/A.mp3", b"other m2"),
    }
    export.make_track("M2/A.serato-stems", b"stems")
    # the database lists them in another order than the crate
    for i, track in reversed(list(enumerate(tracks.values()))):
        export.add_to_database(track, fields=[(DatabaseV2.Fields.GENRE, str(i))])

    export.copy_to_drive([export.make_crate("House", list(tracks.values()))])

    for on_drive, src in tracks.items():
        assert export.on_drive(on_drive).read_bytes() == src.read_bytes(), f"{on_drive} copied"
    assert export.on_drive(DEST_TRACKS, "M2", "A.serato-stems").read_bytes() == b"stems", "stems beside their track"
    exported_crate = Crate(export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate"))
    assert exported_crate.get_track_relpaths() == list(tracks), "the crate pointed at each"
    db_genres = {t.relpath: t.get_value(DatabaseV2.Fields.GENRE) for t in export.exported_database().get_tracks()}
    assert db_genres == {path: str(i) for i, path in enumerate(tracks)}, "each with its own database entry"


def test_copy_crates_to_usb_copies_a_track_listed_in_two_cases_once(export: Export):
    # Serato keeps paths differing only in case as two tracks, though a drive that ignores case opens one file for both
    track = export.make_track("Folder/A.mp3", b"a")
    other_case = export.music_path("FOLDER/a.mp3")
    for genre, path in (("first", track), ("second", other_case)):
        export.add_to_database(path, fields=[(DatabaseV2.Fields.GENRE, genre)])
    crate = Crate.new(export.serato_dir / Crate.LIB_DIR / "House.crate")
    # add_tracks skips a path the crate lists in another case
    crate._entries.extend(
        (Crate.Fields.TRACK, [(Crate.Fields.TRACK_PATH, home_relpath(path))]) for path in (track, other_case)
    )
    crate.save()

    with mock.patch.object(files.shutil, "copy2", wraps=files.shutil.copy2) as copy2:
        export.copy_to_drive([crate.filepath])

    assert copy2.call_count == 1, "copied once"
    assert os.listdir(export.on_drive(DEST_TRACKS)) == ["A.mp3"], "in one place, not in a subfolder too"
    exported_crate = Crate(export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate"))
    assert exported_crate.get_track_relpaths() == [f"{DEST_TRACKS}/A.mp3"], "the crate pointed at it once"
    db_genres = [(t.relpath, t.get_value(DatabaseV2.Fields.GENRE)) for t in export.exported_database().get_tracks()]
    assert db_genres == [(f"{DEST_TRACKS}/A.mp3", "first")], "the database too, keeping the first's entry"


@pytest.mark.parametrize("delete_unused_tracks", [False, True])
def test_copy_crates_to_usb_deletes_unused_tracks_only_when_asked(export: Export, delete_unused_tracks: bool):
    a, b = export.make_track("A.mp3", b"a"), export.make_track("Sub/A.mp3", b"sub a")
    stems = export.make_track("A.serato-stems", b"stems")
    house, deep = export.make_crate("House", [a]), export.make_crate("Deep", [b])
    export.copy_to_drive([house, deep])
    (other,) = mock_files({export.on_drive(DEST_TRACKS): ["Other.mp3"]})

    export.copy_to_drive([house], delete_unused_tracks=delete_unused_tracks)

    assert export.on_drive(DEST_TRACKS, "A.mp3").exists(), "an exported track kept"
    assert export.on_drive(DEST_TRACKS, "A.serato-stems").read_bytes() == stems.read_bytes(), "its stems kept"
    unused = [export.on_drive(DEST_TRACKS, "Sub", "A.mp3"), other]
    assert list(map(Path.exists, unused)) == [not delete_unused_tracks] * 2, "the rest deleted only when asked"
    assert export.on_drive(DEST_TRACKS, "Sub").is_dir() != delete_unused_tracks, "and an emptied folder"


def test_copy_crates_to_usb_puts_a_track_named_as_another_but_for_its_normalization_in_a_subfolder(export: Export):
    # macOS matches an accented letter with the letter and a combining accent, so one would overwrite the other
    composed, decomposed = "Caf\N{LATIN SMALL LETTER E WITH ACUTE}.mp3", "Cafe\N{COMBINING ACUTE ACCENT}.mp3"
    tracks = [export.make_track(f"M1/{composed}", b"m1"), export.make_track(f"M2/{decomposed}", b"m2")]

    export.copy_to_drive([export.make_crate("House", tracks)])

    assert export.on_drive(DEST_TRACKS, "M2", decomposed).read_bytes() == b"m2"


def test_copy_crates_to_usb_keeps_a_track_the_drive_kept_under_its_old_case(export: Export):
    # a FAT32 or exFAT drive keeps a file's name when it's overwritten under one in another case
    track = export.make_track("TRACK.mp3", b"a")
    (on_drive,) = mock_files({export.on_drive(DEST_TRACKS): ["track.mp3"]})

    export.copy_to_drive([export.make_crate("House", [track])], delete_unused_tracks=True)

    assert on_drive.exists(), "kept, as the drive holds the track there"


@pytest.mark.parametrize(
    "stems_names",
    [
        pytest.param(["B.serato-stems"], id="unversioned"),
        pytest.param(["B.1.2.serato-stems", "B.1.3.serato-stems"], id="two versions"),
    ],
)
def test_copy_crates_to_usb_keeps_a_missing_tracks_stems_on_the_drive(export: Export, stems_names: list[str]):
    a, b = export.make_track("A.mp3", b"a"), export.make_track("B.mp3", b"b")
    stems = [export.make_track(name, b"stems") for name in stems_names]
    crates = [export.make_crate("House", [a, b])]
    export.copy_to_drive(crates)
    # as when the library's music is on a drive that isn't plugged in
    for f in [b, *stems]:
        f.unlink()

    export.copy_to_drive(crates, delete_unused_tracks=True)

    assert sorted(os.listdir(export.on_drive(DEST_TRACKS))) == sorted(["A.mp3", "B.mp3", *stems_names]), (
        "kept with its track"
    )


@pytest.mark.parametrize(
    "tracks_dir, exported",
    [
        pytest.param("", True, id="drive root"),
        pytest.param(".", True, id="drive root as dot"),
        pytest.param(DEST_TRACKS, False, id="no track to export"),
    ],
)
def test_copy_crates_to_usb_refuses_to_delete_more_than_unused_tracks(export: Export, tracks_dir: str, exported: bool):
    crates = [export.make_crate("House", [export.make_track("A.mp3", b"a")])] if exported else []
    old_files = mock_files({export.drive: ["Notes.txt", {"_Serato_": ["Old.txt"], DEST_TRACKS: ["Old.mp3"]}]})

    with pytest.raises(ValueError, match="delete_unused_tracks"):
        export.copy_to_drive(crates, tracks_dir, delete_unused_tracks=True)

    assert all(map(Path.exists, old_files)), "nothing on the drive deleted"
    assert os.listdir(export.on_drive("_Serato_")) == ["Old.txt"], "nor anything written"


def test_copy_crates_to_usb_stores_an_absolute_tracks_folders_paths_relative_to_the_drive(export: Export):
    a = export.make_track("A.mp3")
    export.add_to_database(a)

    export.copy_to_drive([export.make_crate("House", [a])], export.on_drive("DJ", "Tracks"))

    assert export.on_drive("DJ", "Tracks", "A.mp3").is_file(), "copied"
    assert Crate(export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate")).get_track_relpaths() == ["DJ/Tracks/A.mp3"]
    assert export.exported_database().get_track_relpaths() == ["DJ/Tracks/A.mp3"]


@POSIX_ONLY
def test_copy_crates_to_usb_stores_a_tracks_folders_paths_relative_to_a_drive_given_through_a_symlink(export: Export):
    a = export.make_track("A.mp3")
    export.add_to_database(a)
    crate = export.make_crate("House", [a])
    link = export.drive.parent / "DriveLink"
    link.symlink_to(export.drive)

    # the drive given by the symlink, and its tracks folder by its real path
    usb_export.copy_crates_to_usb(
        library=export.library,
        crate_files=[crate],
        dest_drive_root=link,
        dest_tracks_relpath=export.on_drive("DJ", "Tracks"),
    )

    assert Crate(export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate")).get_track_relpaths() == ["DJ/Tracks/A.mp3"]


@pytest.mark.parametrize(
    "tracks_dir",
    [
        pytest.param(Path("..", "Elsewhere"), id="relative, above the drive"),
        pytest.param(None, id="absolute, beside the drive"),
        pytest.param("Z:\\Tracks", id="on another drive letter", marks=WINDOWS_ONLY),
    ],
)
def test_copy_crates_to_usb_refuses_a_tracks_folder_off_the_drive(export: Export, tracks_dir: StrPath | None):
    crates = [export.make_crate("House", [export.make_track("A.mp3", b"a")])]
    elsewhere = export.drive.parent / "Elsewhere"

    with pytest.raises(ValueError, match="has to be on the drive"):
        export.copy_to_drive(crates, tracks_dir if tracks_dir is not None else elsewhere)

    assert os.listdir(export.drive) == [], "nothing written to the drive"
    assert not elsewhere.exists(), "nor beside it"


def test_copy_crates_to_usb_keeps_a_track_the_drive_lists_decomposed(
    export: Export, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    track = export.make_track(unicodedata.normalize("NFC", "Caf\u00e9.mp3"), b"a")
    real_walk = Path.walk

    def walk_decomposed(top: Path, top_down: bool = True):
        # as macOS lists an HFS+ drive's filenames
        for dirpath, dirnames, filenames in real_walk(top, top_down=top_down):
            yield dirpath, dirnames, [unicodedata.normalize("NFD", f) for f in filenames]

    monkeypatch.setattr(Path, "walk", walk_decomposed)
    with caplog.at_level(logging.INFO):
        export.copy_to_drive([export.make_crate("House", [track])], delete_unused_tracks=True)

    assert "delet" not in caplog.text, "the track it just copied isn't deleted"


def test_copy_crates_to_usb_deletes_the_other_unused_tracks_when_one_cant_be(
    export: Export, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    crates = [export.make_crate("House", [export.make_track("A.mp3", b"a")])]
    locked, unused = mock_files({export.on_drive(DEST_TRACKS): ["Locked.mp3", "Unused.mp3"]})
    real_unlink = Path.unlink

    def unlink_unless_locked(path: Path, missing_ok: bool = False):
        if path == locked:
            raise PermissionError("read-only")
        real_unlink(path, missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink_unless_locked)
    with caplog.at_level(logging.ERROR):
        export.copy_to_drive(crates, delete_unused_tracks=True)

    assert f"couldn't delete {locked}" in caplog.text
    assert locked.exists(), "left"
    assert not unused.exists(), "the other still deleted"


def test_copy_crates_to_usb_keeps_the_date_added(export: Export):
    a = export.make_track("A.mp3")
    added = [(DatabaseV2.Fields.DATE_ADDED_U, 1700000000), (DatabaseV2.Fields.DATE_ADDED_T, "1700000000")]
    export.add_to_database(a, fields=added)

    export.copy_to_drive([export.make_crate("House", [a])])

    (track,) = export.exported_database().get_tracks()
    assert [track.get_value(field) for field, _ in added] == [value for _, value in added], (
        "the date the track was added to the library, which Serato's own sync resets to the export's"
    )


def test_copy_crates_to_usb_writes_a_smart_crate_as_a_regular_crate(export: Export):
    a = export.make_track("A.mp3")
    smart_crate = export.make_crate("Parent≫≫Dubstep", [a], SmartCrate)

    export.copy_to_drive([smart_crate])

    # a smart crate's subcrate separator in its filename is ≫≫, a regular crate's %%
    exported = Crate(export.on_drive("_Serato_", Crate.LIB_DIR, "Parent%%Dubstep.crate"))
    assert exported._version == Crate.DEFAULT_ENTRIES[0][1], "a regular crate, which Crate opens"
    assert exported.get_track_relpaths() == [f"{DEST_TRACKS}/A.mp3"]


def test_copy_crates_to_usb_from_a_library_on_an_external_drive(external_export: Export):
    a, b = external_export.make_track("A.mp3", b"a"), external_export.make_track("B.mp3", b"b")
    external_export.add_to_database(a, b)
    house = external_export.make_crate("House", [a, b])
    assert Crate(house).get_track_relpaths() == ["Music/A.mp3", "Music/B.mp3"], "stored relative to its drive"

    external_export.copy_to_drive([house])

    on_drive = [f"{DEST_TRACKS}/A.mp3", f"{DEST_TRACKS}/B.mp3"]
    assert Crate(external_export.on_drive("_Serato_", Crate.LIB_DIR, "House.crate")).get_track_relpaths() == on_drive
    assert sorted(external_export.exported_database().get_track_relpaths()) == on_drive, "only the copied tracks"
    assert external_export.on_drive(DEST_TRACKS, "A.mp3").read_bytes() == b"a", "found on the source drive"
    assert external_export.on_drive(DEST_TRACKS, "B.mp3").read_bytes() == b"b", "found on the source drive"


def test_copy_crates_to_usb_leaves_the_library_as_it_was(export: Export):
    crate = export.make_crate("House", [export.make_track("A.mp3")])
    export.add_to_database(export.music_path("A.mp3"))
    saved = {file: file.read_bytes() for file in (export.db_file, crate)}
    library = export.library
    # parsed before the export, as a caller's Library may already hold them
    database, crates = library.database, library.crates

    usb_export.copy_crates_to_usb(
        library=library, crate_files=[crate], dest_drive_root=export.drive, dest_tracks_relpath=DEST_TRACKS
    )

    assert not database.has_changed, "the Library's database still points at the source tracks"
    assert not any(c.has_changed for c in crates), "the Library's crates still point at the source tracks"
    assert {file: file.read_bytes() for file in saved} == saved, "the library's files as they were"


@pytest.fixture
def source_library(tmp_path: Path) -> tuple[Path, Path]:
    """A drive holding a library to export from, with a crate, House, and its _Serato_ folder."""
    drive = tmp_path.resolve()
    serato_dir = drive / "_Serato_"
    mock_files({serato_dir: [{str(Crate.LIB_DIR): ["House.crate"]}]})
    return drive, serato_dir


def run_cli(*args: StrPath, system: str = "Darwin") -> Mapping[str, Any]:
    """Runs serato_usb_export with `args` as if on `system`, and returns the keyword arguments it exports with."""
    with (
        cli_args("serato_usb_export", "--crates", "*", *args),
        mock.patch.object(cli.platform, "system", return_value=system),
        mock.patch.object(usb_export, "copy_crates_to_usb") as copy_crates_to_usb,
    ):
        usb_export.main()
    return copy_crates_to_usb.call_args.kwargs


@pytest.mark.parametrize(
    "drive, system, dest",
    [
        pytest.param("E", "Windows", "E:\\", id="drive letter becomes drive root"),
        pytest.param("/Volumes/USB", "Darwin", "/Volumes/USB", id="drive folder kept"),
    ],
)
def test_cli_exports_to_the_drive(source_library: tuple[Path, Path], drive: str, system: str, dest: str):
    _, serato_dir = source_library
    exported = run_cli("--drive", drive, "--source", serato_dir, system=system)
    # compared as Paths, since the drive's separators are the OS's
    assert Path(exported["dest_drive_root"]) == Path(dest)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(lambda _drive, serato_dir: serato_dir, id="its _Serato_ folder"),
        pytest.param(lambda drive, _serato_dir: drive, id="the drive it's on"),
    ],
)
def test_cli_exports_from_the_source_library(source_library: tuple[Path, Path], source: Callable[[Path, Path], Path]):
    drive, serato_dir = source_library
    exported = run_cli("--drive", "/Volumes/USB", "--source", source(drive, serato_dir))
    assert exported["library"].serato_dir == serato_dir
    assert exported["crate_files"] == [serato_dir / Crate.LIB_DIR / "House.crate"], "crates found in it"


def test_cli_source_defaults_to_the_home_library(source_library: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch):
    _, serato_dir = source_library
    monkeypatch.setattr(usb_export, "DEFAULT_SERATO_DIR", serato_dir)
    assert run_cli("--drive", "/Volumes/USB")["library"].serato_dir == serato_dir


def test_cli_source_folder_without_a_library_is_an_error(source_library: tuple[Path, Path]):
    drive, _ = source_library
    # cli_args drops stderr, so the message is read from the call that prints it
    with (
        mock.patch.object(argparse.ArgumentParser, "error", autospec=True, side_effect=SystemExit(2)) as error,
        pytest.raises(SystemExit),
    ):
        run_cli("--drive", "/Volumes/USB", "--source", drive / "Nope")
    assert "no Serato library folder" in error.call_args.args[1]


@pytest.mark.parametrize(
    "flag, delete", [pytest.param([], False, id="off"), pytest.param(["--delete_unused_tracks"], True, id="on")]
)
def test_cli_deletes_unused_tracks_only_when_asked(source_library: tuple[Path, Path], flag: list[str], delete: bool):
    _, serato_dir = source_library
    assert run_cli("--drive", "/Volumes/USB", "--source", serato_dir, *flag)["delete_unused_tracks"] is delete
