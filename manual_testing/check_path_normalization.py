"""Checks that serato-tools finds a track given its path with the accents spelled the other way, which 6.0.4 fixes.

A name with accents can be spelled two ways in Unicode: composed (NFC, one character per accented letter) or decomposed
(NFD, the letter and then its accent). macOS often gives a path decomposed, where Serato usually stores it composed.
Before 6.0.4, serato-tools matched a track's path only whatever its case, so a path spelled the other way found nothing.

The tracks, each named composed, in a folder of their own that you add to Serato. Then, with Serato closed,
serato-tools changes them, each given its path decomposed:
- "Comment set": its comment set in the database, through `DatabaseV2.modify` limited to its path.
- "Removed": removed from the database, through `DatabaseV2.remove_tracks`.
- "Added to a crate twice": added to a new crate by its composed path, then again by its decomposed one, through
  `Crate.add_tracks`, which should skip the second as the same track.

Then you check in Serato that it shows those changes. Adds the tracks to your own library, and a crate, restoring the
library at the end.

Run from the repo root: `python -m manual_testing.check_path_normalization`.
"""

import unicodedata
from pathlib import Path
from typing import Literal

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track

TITLE = "Track paths in the other Unicode normalization"
FOLDER = CHECKS_DIR / "path-normalization"
CRATE_NAME = "serato-tools path normalization"
CRATE_PATH = Path(Crate.DIR_PATH, CRATE_NAME + Crate.EXTENSION)
COMMENT = "set by serato-tools"

COMMENT_SET = "Comment set"
REMOVED = "Removed"
ADDED_TWICE = "Added to a crate twice"
TITLES = (COMMENT_SET, REMOVED, ADDED_TWICE)


def track_file(title: str, form: Literal["NFC", "NFD"] = "NFC") -> str:
    """The track's path, its accents spelled in `form`: NFC as it's named on disk, or NFD as macOS may give it."""
    return unicodedata.normalize(form, str(FOLDER / f"Café, {title}.mp3"))


def database_entries(title: str) -> list[str]:
    """The track's entries in the saved database: their stored paths, and the comment each has."""
    entries = []
    database = DatabaseV2()
    relpath = database.get_relative_path(track_file(title))
    for track in database.get_tracks():
        # matched exactly, as Serato matches a path
        if track.relpath == relpath:
            comment = track.get_value(DatabaseV2.Fields.COMMENT) if DatabaseV2.Fields.COMMENT in track.fields else None
            entries.append(f"comment {comment!r}")
    return entries


def check():
    empty_dir(FOLDER)
    for title in TITLES:
        make_track(Path(track_file(title)), title)
    # the names as the filesystem holds them, which Serato stores
    named = sorted(p.name for p in FOLDER.iterdir())

    wait_for_serato(running=True)
    pause(
        f'In Serato, drag the folder {FOLDER} into the library (onto All...), and search for "{CHECKS_ARTIST}", which'
        f" should show its {len(TITLES)} tracks."
    )
    print("\nClose Serato, so it saves the database.")
    wait_for_serato(running=False)

    if missing := [t for t in TITLES if not database_entries(t)]:
        raise SystemExit(f"Serato didn't add these, under their composed paths: {', '.join(missing)}. Run it again.")

    # each change given the track's path decomposed, where the database holds it composed
    database = DatabaseV2()
    database.modify(
        [{"field": DatabaseV2.Fields.COMMENT, "files": [track_file(COMMENT_SET, "NFD")], "func": lambda *_: COMMENT}]
    )
    database.remove_tracks([track_file(REMOVED, "NFD")])
    database.save()

    crate = Crate.new(str(CRATE_PATH))
    crate.add_tracks([track_file(ADDED_TWICE)])
    crate.add_tracks([track_file(ADDED_TWICE, "NFD")])
    crate.save()

    results = [
        f"Names on disk: {', '.join(named)}",
        f"{COMMENT_SET}, in the database: {', '.join(database_entries(COMMENT_SET))}",
        f"{REMOVED}, in the database: {', '.join(database_entries(REMOVED)) or 'gone'}",
        f"{ADDED_TWICE}, in the crate: {len(Crate(str(CRATE_PATH)).get_track_paths())} entries",
    ]

    wait_for_serato(running=True)
    questions = {
        f'Search "{CHECKS_ARTIST}": does "{COMMENT_SET}" show the comment "{COMMENT}"?': "comment shown",
        f'Search "{CHECKS_ARTIST}": is "{REMOVED}" gone from the library?': "gone from the library",
        f'Open the crate "{CRATE_NAME}": does it list "{ADDED_TWICE}" once, with no missing (?) row?': "listed once",
    }
    results += [f"In Serato, {result}: {'yes' if ask(question) else 'no'}" for question, result in questions.items()]
    print("\nClose Serato.")
    wait_for_serato(running=False)
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, CRATE_PATH]):
        run(check)
