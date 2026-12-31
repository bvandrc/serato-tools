import sqlite3
from contextlib import closing
from pathlib import Path
from textwrap import dedent

import pytest

from serato_tools import DataTypeError, SqliteLibrary, SqliteTrack, sqlite_library
from serato_tools.shared.bin_file_base import DEFAULT_TRACK_ROOT
from serato_tools.sqlite_library import SqliteCrate, main

from test.helpers.cli import cli_output
from test.helpers.sqlite_library import MasterSqlite

F = SqliteTrack.Fields


@pytest.fixture
def master(tmp_path: Path) -> MasterSqlite:
    return MasterSqlite(tmp_path / "master.sqlite")


def test_reads_each_tracks_columns(master: MasterSqlite):
    master.add_track("Music/rated.mp3", name="Rated", rating=0.6, emoji="🔥", bpm=128.0, is_beatgrid_locked=1)
    master.add_track("Music/unrated.mp3")
    rated, unrated = SqliteLibrary(master.save()).tracks
    assert rated.path == "Music/rated.mp3"
    assert rated.abspath == DEFAULT_TRACK_ROOT / "Music" / "rated.mp3", "a home library track is on the system drive"
    assert rated.get_value(F.TITLE, str) == "Rated"
    assert rated.get_value(F.RATING, float) == 0.6
    assert rated.get_value(F.RATING_EMOJI, str) == "🔥"
    assert rated.get_value(F.BPM, float) == 128.0
    assert rated.get_value(F.BEATGRID_LOCKED, int) == 1
    assert unrated.get_value(F.RATING, float) is None, "NULL for a track never rated"
    assert unrated.get_value(F.RATING_EMOJI, str) == ""


def test_a_streaming_track_has_no_file(master: MasterSqlite):
    master.add_track("Music/a.mp3")
    master.add_track("streaming://spotify/106q4adDEY7C6uuthKmx1d", location_id=6, third_party_type=7)
    local, streaming = SqliteLibrary(master.save()).tracks
    assert not local.is_streaming
    assert streaming.is_streaming
    with pytest.raises(ValueError, match="streaming"):
        _ = streaming.abspath


def test_get_value_raises_for_a_value_of_another_type(master: MasterSqlite):
    master.add_track("Music/a.mp3", name="A")
    (track,) = SqliteLibrary(master.save()).tracks
    with pytest.raises(DataTypeError):
        track.get_value(F.TITLE, int)


def test_a_tracks_path_is_from_its_locations_drive(master: MasterSqlite, tmp_path: Path):
    drive = tmp_path / "USB"
    master.add_location(2, drive)
    master.add_track("Music/a.mp3", location_id=2)
    (track,) = SqliteLibrary(master.save()).tracks
    assert not track.is_disconnected
    assert track.abspath == drive / "Music" / "a.mp3"


def test_every_track_is_on_the_system_drive_while_no_location_says_its_drive(tmp_path: Path):
    # as Serato leaves it for a moment while opening or closing
    master = MasterSqlite(tmp_path / "master.sqlite", home_connected=False)
    master.add_track("Music/a.mp3")
    with pytest.warns(UserWarning, match="opening or closing"):
        (track,) = SqliteLibrary(master.save()).tracks
    assert track.abspath == DEFAULT_TRACK_ROOT / "Music" / "a.mp3"


def test_a_disconnected_drives_tracks_have_no_file_and_its_crates_are_hidden(master: MasterSqlite, tmp_path: Path):
    master.add_location(2, tmp_path / "USB", connected=False)
    home = master.add_track("Music/a.mp3")
    on_drive = master.add_track("Music/b.mp3", location_id=2)
    master.add_crate("Home", tracks=(home,))
    drive_only = master.add_crate("Drive's", tracks=(on_drive,), location_id=2)
    master.add_crate("Inside", parent=drive_only, location_id=2)
    master.add_crate("Mashups", smart=True, tracks=(home, on_drive), rules={})
    library = SqliteLibrary(master.save())
    _, track = library.tracks
    assert track.is_disconnected, "Serato keeps a drive's tracks once it's unplugged"
    with pytest.raises(ValueError, match="connected"):
        _ = track.abspath
    assert [(crate.name, crate.track_paths) for crate in library.crates] == [
        ("Home", ["Music/a.mp3"]),
        ("Mashups", ["Music/a.mp3"]),
    ], "a crate only the drive has, its subcrates, and the drive's tracks in any other are hidden, as Serato hides them"


def test_reads_the_crates_in_sidebar_order(master: MasterSqlite):
    a, b = master.add_track("Music/a.mp3"), master.add_track("Music/b.mp3")
    bass = master.add_crate("Bass", tracks=(b, a), filename="Bass.crate")
    master.add_crate("Mashups", smart=True, tracks=(a,), filename="Mashups.scrate", rules={"conjunction": "AND"})
    # added after Mashups, but listed with its parent
    master.add_crate("DnB", parent=bass, tracks=(a,), filename="Bass%%DnB.crate")
    master.add_crate("Rollers", parent=bass, smart=True, filename="Bass≫≫Rollers.scrate", rules={})
    master.add_crate("Prepare", space="Prepare", tracks=(a,))
    master.add_crate("Stems", space="Stems", smart=True, tracks=(b,), rules={})
    library = SqliteLibrary(master.save())
    assert library.crates == [
        SqliteCrate(bass, "Bass", "Bass", False, "Bass.crate", ["Music/b.mp3", "Music/a.mp3"]),
        SqliteCrate(bass + 2, "DnB", "Bass%%DnB", False, "Bass%%DnB.crate", ["Music/a.mp3"]),
        # a smart crate's name with its parents' joined as a smart crate's, though they're regular crates
        SqliteCrate(bass + 3, "Rollers", "Bass≫≫Rollers", True, "Bass≫≫Rollers.scrate", [], {}),
        SqliteCrate(bass + 1, "Mashups", "Mashups", True, "Mashups.scrate", ["Music/a.mp3"], {"conjunction": "AND"}),
    ], "each crate, then its subcrates, without Prepare's or the Stems crate"
    assert library.stems_crate == SqliteCrate(bass + 5, "Stems", "Stems", True, None, ["Music/b.mp3"], {})


def test_reads_the_library_as_it_was_when_serato_saves_meanwhile(master: MasterSqlite, monkeypatch: pytest.MonkeyPatch):
    master.add_crate("Bass", tracks=(master.add_track("Music/a.mp3"),))
    file = master.save()
    with closing(sqlite3.connect(file)) as serato:
        # as Serato keeps it, so that it can save while the library is read
        serato.execute("PRAGMA journal_mode = WAL")

        def save_then_make_track(*args, **kwargs) -> SqliteTrack:
            # between the tracks' query and the crates', renumbering the tracks, as a rebuilt library's are
            serato.execute("UPDATE asset SET id = id + 100")
            serato.execute("UPDATE container_asset SET asset_id = asset_id + 100")
            serato.commit()
            return SqliteTrack(*args, **kwargs)

        save_then_make_track.Fields = SqliteTrack.Fields  # pyright: ignore[reportFunctionMemberAccess]  # as the class
        monkeypatch.setattr(sqlite_library, "SqliteTrack", save_then_make_track)
        library = SqliteLibrary(file)
    assert [crate.track_paths for crate in library.crates] == [["Music/a.mp3"]]


def test_warns_for_an_untested_version_and_reads_it(tmp_path: Path):
    master = MasterSqlite(tmp_path / "master.sqlite", version=203)
    master.add_track("Music/a.mp3")
    with pytest.warns(UserWarning, match="untested library database version 203"):
        library = SqliteLibrary(master.save())
    assert [track.path for track in library.tracks] == ["Music/a.mp3"]


def test_raises_for_a_missing_database(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        SqliteLibrary(tmp_path / "master.sqlite")


@pytest.fixture
def cli_library(master: MasterSqlite) -> Path:
    """A library with a crate holding a subcrate, a smart crate, and a Stems crate, for the CLI."""
    a, b = master.add_track("Music/a.mp3", name="A", rating=0.6), master.add_track("Music/b.mp3")
    bass = master.add_crate("Bass", tracks=(a, b))
    master.add_crate("DnB", parent=bass, tracks=(b,))
    master.add_crate("Mashups", smart=True, tracks=(a,), rules={})
    master.add_crate("Stems", space="Stems", smart=True, tracks=(b,), rules={})
    return master.save()


def test_cli_prints_the_crates(cli_library: Path):
    assert cli_output(main, "serato_sqlite_library", cli_library) == dedent("""\
        Bass: 2 tracks
          DnB: 1 tracks
        Mashups (smart): 1 tracks

        Stems (smart): 1 tracks

        2 tracks
        """)


def test_cli_lists_every_track(cli_library: Path):
    assert cli_output(main, "serato_sqlite_library", cli_library, "--tracks").splitlines() == [
        "Music/a.mp3",
        "Music/b.mp3",
    ]


@pytest.mark.parametrize("name", ["Bass%%DnB", "Bass≫≫DnB"])
def test_cli_lists_a_crates_tracks(cli_library: Path, name: str):
    assert cli_output(main, "serato_sqlite_library", cli_library, "--crate", name).splitlines() == ["Music/b.mp3"]


def test_cli_lists_the_tracks_of_each_crate_sharing_a_name(master: MasterSqlite):
    a, b = master.add_track("Music/a.mp3"), master.add_track("Music/b.mp3")
    master.add_crate("Bass", tracks=(a,))
    master.add_crate("Bass", smart=True, tracks=(b,), rules={})
    assert cli_output(main, "serato_sqlite_library", master.save(), "--crate", "Bass") == dedent("""\
        Bass:
          Music/a.mp3

        Bass (smart):
          Music/b.mp3
        """)


def test_cli_prints_a_tracks_columns(cli_library: Path):
    lines = cli_output(main, "serato_sqlite_library", cli_library, "--track", "/Music/a.mp3").splitlines()
    assert "FILE_PATH: 'Music/a.mp3'" in lines
    assert "RATING: 0.6" in lines


@pytest.mark.parametrize("args", [["--crate", "Missing"], ["--track", "Music/missing.mp3"]])
def test_cli_exits_for_what_the_library_doesnt_have(cli_library: Path, args: list[str]):
    with pytest.raises(SystemExit, match="no "):
        cli_output(main, "serato_sqlite_library", cli_library, *args)
