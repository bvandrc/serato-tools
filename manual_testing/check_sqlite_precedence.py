"""Checks which Serato 4 takes when a track's value is changed in `database V2` and in its SQLite library, for deciding
whether serato-tools should write the SQLite library rather than `database V2` (#369).

serato-tools changes a track's grouping, with Serato closed, in `database V2` or in the home library's location
database (`root.sqlite`), raising its revision there, as `Library.set_db_track_tags` does for a rating. In two rounds,
since Serato 4 imports `database V2` on opening only when it changed:
1. `database V2` unchanged:
   - Only SQLite: set only in `root.sqlite`. Does Serato show it, and export it to `database V2` after a change made in
     Serato?
2. `database V2` changed:
   - Both: set in each, differently. Which does Serato show?
   - Only SQLite, database V2 changed: set only in `root.sqlite`, while another track's change makes Serato import
     `database V2`. Does the import write over it?
   - Only database V2: set only in `database V2`, to compare with, as step 4 found Serato shows it.

Adds the tracks to your own library, restoring the library, Serato 4's databases included, at the end.

Run from the repo root: `python -m manual_testing.check_sqlite_precedence`.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from serato_tools import DatabaseV2, SqliteLibrary, SqliteTrack
from serato_tools.utils.files import path_match_key

from manual_testing.helpers.library import SQLITE_DIR, reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track

TITLE = "SQLite library and database V2"
FOLDER = CHECKS_DIR / "sqlite-precedence"
ROOT_SQLITE = SQLITE_DIR / "root.sqlite"

ONLY_SQLITE = "Only SQLite"
BOTH = "Both"
ONLY_SQLITE_IMPORTED = "Only SQLite, database V2 changed"
ONLY_DATABASE_V2 = "Only database V2"
TITLES = [ONLY_SQLITE, BOTH, ONLY_SQLITE_IMPORTED, ONLY_DATABASE_V2]

IN_SQLITE = "set in root.sqlite"
IN_DATABASE_V2 = "set in database V2"


def set_database_v2_grouping(paths: list[Path], grouping: str):
    database = DatabaseV2()
    database.modify([{"field": DatabaseV2.Fields.GROUPING, "func": lambda _, __: grouping, "files": paths}])
    database.save()


def set_sqlite_groupings(groupings: dict[Path, str]):
    """Sets each track's grouping in `root.sqlite`, raising its revision, as `Library.set_db_track_tags` does a rating,
    so Serato syncs it into `master.sqlite` when it opens."""
    database = DatabaseV2()
    keys = {path_match_key(database.get_relative_path(path)): grouping for path, grouping in groupings.items()}
    with closing(sqlite3.connect(f"{ROOT_SQLITE.as_uri()}?mode=rw", uri=True)) as connection, connection:
        updates = [
            (keys[key], asset_id)
            for asset_id, path in connection.execute("SELECT id, portable_id FROM asset")
            if (key := path_match_key(path)) in keys
        ]
        if len(updates) != len(keys):
            raise SystemExit("root.sqlite doesn't hold every track, so the check can't go on.")
        (revision,) = connection.execute("SELECT revision FROM serato").fetchone()
        revision += 1
        connection.execute("UPDATE serato SET revision = ?", (revision,))
        connection.executemany(
            "UPDATE asset SET grouping = ?, revision = ? WHERE id = ?",
            [(grouping, revision, asset_id) for grouping, asset_id in updates],
        )


def saved_groupings(tracks: dict[str, Path]) -> list[str]:
    """Each track's grouping in `database V2` and in `master.sqlite`, as Serato last saved them."""
    database = DatabaseV2()
    keys = {path_match_key(database.get_relative_path(path)): title for title, path in tracks.items()}
    in_database: dict[str, str] = {}
    for track in database.get_tracks():
        if (title := keys.get(path_match_key(track.relpath))) is not None:
            field = DatabaseV2.Fields.GROUPING
            in_database[title] = track.get_value(field, str) if field in track.fields else ""
    in_sqlite: dict[str, str] = {}
    for track in SqliteLibrary().tracks:
        path = track.get_value(SqliteTrack.Fields.FILE_PATH, str)
        if path is not None and (title := keys.get(path_match_key(path))) is not None:
            in_sqlite[title] = track.get_value(SqliteTrack.Fields.GROUPING, str) or ""
    return [
        f"{title}: database V2 {in_database.get(title, 'not listed')!r}, master.sqlite {in_sqlite.get(title, 'not listed')!r}"
        for title in tracks
    ]


def ask_grouping(title: str) -> str:
    shown = input(f'  What grouping does "{title}" show (blank for none)? ').strip()
    return f"{title}: shows {shown!r}"


def check():
    empty_dir(FOLDER)
    tracks = {title: make_track(FOLDER / f"{title}.mp3", title) for title in TITLES}
    results: list[str] = []

    wait_for_serato(running=True)
    pause(
        f"In Serato, drag the folder {FOLDER} into the library (onto All...), without loading its tracks. Show the "
        "grouping column, if it isn't already (right-click a column header). Wait a few seconds for Serato to save "
        "the library."
    )
    wait_for_serato(running=False)
    database = DatabaseV2()
    listed = set(map(path_match_key, database.get_track_relpaths()))
    if not all(path_match_key(database.get_relative_path(path)) in listed for path in tracks.values()):
        print_summary(TITLE, saved_groupings(tracks))
        raise SystemExit("database V2 doesn't list the 4 tracks, so the check can't go on.")

    # round 1: database V2 unchanged, so Serato doesn't import it
    set_sqlite_groupings({tracks[ONLY_SQLITE]: IN_SQLITE})
    wait_for_serato(running=True)
    pause(f'In Serato, without loading any track, search the library for "{CHECKS_ARTIST}".')
    results.append(f"Round 1, {ask_grouping(ONLY_SQLITE)}")
    pause(
        f'Set the track color of "{ONLY_SQLITE}" (right-click it), which makes Serato export database V2, and wait a '
        "few seconds."
    )
    wait_for_serato(running=False)
    results += [f"Round 1, saved: {line}" for line in saved_groupings(tracks)]

    # round 2: database V2 changed, so Serato imports it
    set_database_v2_grouping([tracks[BOTH], tracks[ONLY_DATABASE_V2]], IN_DATABASE_V2)
    set_sqlite_groupings({tracks[BOTH]: IN_SQLITE, tracks[ONLY_SQLITE_IMPORTED]: IN_SQLITE})
    wait_for_serato(running=True)
    pause(f'In Serato, without loading any track, search the library for "{CHECKS_ARTIST}".')
    results += [f"Round 2, {ask_grouping(title)}" for title in (BOTH, ONLY_SQLITE_IMPORTED, ONLY_DATABASE_V2)]
    if ask(f'Set the track color of "{BOTH}" too, then wait a few seconds. Does any grouping change?'):
        results += [f"Round 2, after a change in Serato, {ask_grouping(title)}" for title in TITLES]
    wait_for_serato(running=False)
    results += [f"Round 2, saved: {line}" for line in saved_groupings(tracks)]
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
