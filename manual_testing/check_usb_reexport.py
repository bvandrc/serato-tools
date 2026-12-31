"""Checks that Serato shows a second `copy_crates_to_usb` export over a drive it has already opened, and nothing the
first export held that the second doesn't.

Serato may write files of its own to a drive's `_Serato_` folder once it has opened it, which the second export keeps, as
it replaces only the files it writes: Serato 4 keeps the drive's library in the drive's own location database
(`_Serato_/Library/location.sqlite`), which it makes the first time the drive is plugged in. The first export, inside a
root crate:
- Kept: Basic, and Removed from crate.
- Dropped: Dropped track.
- Old name: In renamed crate.

Then the second, with `delete_unused_tracks`:
- Kept: Basic, retitled "Basic, retitled" in the database, and Added.
- New name: In renamed crate.

The crates are from libraries of their own, built in the check's folder, so your own library isn't read or changed,
apart from Serato 4 listing the drive's location database in its own.

Run from the repo root: `python -m manual_testing.check_usb_reexport`. It asks for a blank drive's top-level folder,
such as `E:\\` or `/Volumes/USB`.
"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from serato_tools import SERATO_DIR_NAME, DatabaseV2, Library, SqliteTrack, copy_crates_to_usb

from manual_testing.helpers.drive import ask_for_drive
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track
from test.helpers.bin_files import LibraryFolders

TITLE = "USB export, again"
FOLDER = CHECKS_DIR / "usb-reexport"
ROOT_CRATE = "serato-tools checks"

BASIC = "Basic"
REMOVED = "Removed from crate"
DROPPED = "Dropped track"
RENAMED = "In renamed crate"
ADDED = "Added"
RETITLED = "Basic, retitled"

# each export's crates and their tracks, and the titles its database gives them, where they aren't their own
FIRST_CRATES = {"Kept": [BASIC, REMOVED], "Dropped": [DROPPED], "Old name": [RENAMED]}
SECOND_CRATES = {"Kept": [BASIC, ADDED], "New name": [RENAMED]}
SECOND_TITLES = {BASIC: RETITLED}


def export(
    drive: Path,
    name: str,
    crates: dict[str, list[str]],
    titles: dict[str, str],
    tracks: dict[str, Path],
    *,
    delete_unused_tracks: bool,
):
    """Builds a library of `crates` in the check's folder, and exports it to `drive`."""
    library_folders = LibraryFolders(FOLDER / name / SERATO_DIR_NAME, FOLDER / "Music")
    for title in {title for crate_tracks in crates.values() for title in crate_tracks}:
        library_folders.add_to_database(
            tracks[title],
            fields=[
                (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                (DatabaseV2.Fields.TITLE, titles.get(title, title)),
                (DatabaseV2.Fields.ARTIST, CHECKS_ARTIST),
            ],
        )
    crate_files = [library_folders.make_crate(crate, [tracks[t] for t in titles_]) for crate, titles_ in crates.items()]
    copy_crates_to_usb(
        crate_files,
        dest_drive_root=drive,
        dest_root_crate=ROOT_CRATE,
        delete_unused_tracks=delete_unused_tracks,
        library=Library(library_folders.serato_dir),
    )


def read_drive(drive: Path) -> list[str]:
    """What the drive's database V2, crates, and location database, if it has one, hold."""
    serato_dir = drive / SERATO_DIR_NAME
    database = DatabaseV2(serato_dir / DatabaseV2.FILENAME)
    title = DatabaseV2.Fields.TITLE
    titles = [
        track.get_value(title, str) if title in track.fields else track.relpath for track in database.get_tracks()
    ]
    crates = sorted(path.stem for path in (serato_dir / "Subcrates").glob("*.crate"))
    results = [f"database V2: {', '.join(titles)}", f"Crates: {', '.join(crates)}"]
    location_file = serato_dir / "Library" / "location.sqlite"
    if not location_file.is_file():
        return [*results, "No location database"]
    with closing(sqlite3.connect(f"{location_file.resolve().as_uri()}?mode=ro", uri=True)) as connection:
        path_column = SqliteTrack.Fields.FILE_PATH
        assets = [
            path
            for (path,) in connection.execute(f"SELECT {path_column} FROM asset ORDER BY {path_column}")  # noqa: S608  # the Fields' name
        ]
        containers = [name for (name,) in connection.execute("SELECT name FROM container WHERE type = 1 ORDER BY name")]
    return [
        *results,
        f"Location database tracks: {', '.join(assets)}",
        f"Location database crates: {', '.join(containers)}",
    ]


def check():
    drive = ask_for_drive()
    empty_dir(FOLDER)
    tracks = {
        title: make_track(FOLDER / "Music" / f"{title}.mp3", title)
        for title in (BASIC, REMOVED, DROPPED, RENAMED, ADDED)
    }
    results: list[str] = []
    try:
        wait_for_serato(running=False)
        export(drive, "first", FIRST_CRATES, {}, tracks, delete_unused_tracks=False)

        wait_for_serato(running=True)
        pause(
            f"In Serato, with the drive plugged in, open the drive's crate '{ROOT_CRATE}'. Load '{BASIC}' from its "
            "crate 'Kept', so Serato has used the drive's library, and wait a few seconds for Serato 4 to save it."
        )
        shown = ask(
            f"Does '{ROOT_CRATE}' hold the crates Kept (with '{BASIC}' and '{REMOVED}'), Dropped, and Old name?"
        )
        results.append(f"First export: {'shown' if shown else 'not shown'}")
        pause("Eject every track from the decks.")
        wait_for_serato(running=False)
        results += [f"After the first, {line}" for line in read_drive(drive)]

        export(drive, "second", SECOND_CRATES, SECOND_TITLES, tracks, delete_unused_tracks=True)

        wait_for_serato(running=True)
        pause(
            f"In Serato, with the drive plugged in, open the drive's crate '{ROOT_CRATE}', without loading any track."
        )
        questions = [
            f"Does '{ROOT_CRATE}' hold only Kept and New name, not Dropped or Old name?",
            f"Does Kept list only '{RETITLED}' and '{ADDED}', not '{REMOVED}'?",
            f"Does New name list '{RENAMED}'?",
            f"Does the drive's All... list only those 3, none missing (?), and not '{REMOVED}' or '{DROPPED}'?",
        ]
        results += [f"Second export: {question} {'yes' if ask(question) else 'no'}" for question in questions]
        wait_for_serato(running=False)
        results += [f"After the second, {line}" for line in read_drive(drive)]
    finally:
        # the drive holds all it needs
        shutil.rmtree(FOLDER)
    print_summary(TITLE, results)


if __name__ == "__main__":
    run(check)
