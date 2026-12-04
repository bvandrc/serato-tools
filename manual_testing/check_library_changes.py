"""Checks that Serato shows the changes `Library` makes to the library with Serato closed, and keeps them.

The tracks, in a folder of their own, which you drag onto Serato's crate list, so Serato adds them to the library and
makes a crate of them itself:
- Tags: every value `set_db_track_tags` sets, in its file's tags and the database.
- Rename me: renamed by `rename_track_file`.
- Removed, file kept: removed from the library by `remove_track_files`, with `delete_files=False`.
- Removed, file deleted: removed by `remove_track_files`, with `delete_files=True`.

Serato itself has to add them: Serato 4 doesn't write `database V2` after importing a crate made elsewhere, so a crate
the check made would leave the tracks out of it, where `Library`'s methods look for them. The check stops before
changing anything unless the database and the crate Serato saved list all 4.

You say what Serato shows for each, then the check lists the tracks in the database and the crate Serato saves.

Changes your own library's database and adds a crate, restoring the library at the end.

Run from the repo root: `python -m manual_testing.check_library_changes`.
"""

from typing import cast

from serato_tools import Crate, DatabaseV2, Library, TrackColors, TrackTextFrames
from serato_tools.db_track_props import DbTrackTags
from serato_tools.shared.bin_file_base import SeratoBinFile

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask_or_note, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import (
    CHECKS_ARTIST,
    CHECKS_DIR,
    TEXT_VALUES,
    UTF_16_COMMENT,
    empty_dir,
    filenames_in,
    make_track,
)

TITLE = "Library's changes"
FOLDER = CHECKS_DIR / "library-changes"
# the name Serato gives the crate it makes from the folder
CRATE_NAME = FOLDER.name
CRATE_PATH = Crate.DEFAULT_DIR / (CRATE_NAME + Crate.EXTENSION)

TAGS = "Tags"
RENAMED = "Rename me"
KEPT = "Removed, file kept"
DELETED = "Removed, file deleted"
RENAMED_TO = "Renamed.mp3"
NEW_TITLE = "Tags, set by serato-tools"

NUMBERS = {TrackTextFrames.Fields.TRACK_NUMBER, TrackTextFrames.Fields.DISC_NUMBER}
# a value for each key of DbTrackTags, which Serato shows in the library's columns, but the rating and its emoji, which
# check_rating checks
DB_TAGS = cast(
    "DbTrackTags",
    {
        "color": TrackColors.PURPLE,
        "beatgrid_locked": True,
        "title": NEW_TITLE,
        "artist": f"{CHECKS_ARTIST}, edited",
        # named as DbTrackTags names them
        **{field.name.lower(): int(text) if field in NUMBERS else text for field, text in TEXT_VALUES.items()},
        "comment": UTF_16_COMMENT,
    },
)
assert DB_TAGS.keys() == DbTrackTags.__optional_keys__ - {"rating", "rating_emoji"}, "each key of DbTrackTags"


def filenames(file: SeratoBinFile) -> list[str]:
    """The filenames of `file`'s tracks in the check's folder, in order."""
    return filenames_in(file.get_track_relpaths(), file, FOLDER)


def listed(file: SeratoBinFile) -> str:
    """`file`'s tracks in the check's folder, to print."""
    return "; ".join(filenames(file)) or "none"


def ask_each(name: str, questions: list[str]) -> str:
    """Asks each of `questions` about a track, returning the answers."""
    print(f"\n{name}:")
    answers = [ask_or_note(f"  {question}?", f"yes, {question}", f"no, {question}") for question in questions]
    return f"{name}: " + "; ".join(answers)


def check():
    empty_dir(FOLDER)
    paths = {title: make_track(FOLDER / f"{title}.mp3", title) for title in (TAGS, RENAMED, KEPT, DELETED)}
    names = sorted(p.name for p in paths.values())

    wait_for_serato(running=True)
    pause(
        f"In Serato, drag the folder {FOLDER} onto the crate list, on the left, which adds its 4 tracks to the library"
        f" and makes a crate of them, '{CRATE_NAME}'. Wait a few seconds for Serato 4 to save the library."
    )
    wait_for_serato(running=False)
    if not CRATE_PATH.exists():
        raise SystemExit(f"Serato didn't save a crate '{CRATE_NAME}' ({CRATE_PATH}), so the check can't go on.")
    results = [
        f"Database Serato saved first: {listed(DatabaseV2())}",
        f"Crate Serato saved first: {listed(Crate(CRATE_PATH))}",
    ]
    for file in (DatabaseV2(), Crate(CRATE_PATH)):
        if sorted(filenames(file)) != names:
            print_summary(TITLE, results)
            raise SystemExit(f"{file.filepath.name} doesn't list the 4 tracks, so the check can't go on.")

    library = Library()
    with library.batch():
        library.set_db_track_tags(paths[TAGS], **DB_TAGS)
        library.rename_track_file(paths[RENAMED], FOLDER / RENAMED_TO)
        library.remove_track_files([paths[KEPT]], delete_files=False)
        library.remove_track_files([paths[DELETED]], delete_files=True)
    results += [f"Database as changed: {listed(DatabaseV2())}", f"Crate as changed: {listed(Crate(CRATE_PATH))}"]

    wait_for_serato(running=True)
    pause(
        f"serato-tools has changed the library. In Serato, search the library for '{CHECKS_ARTIST}', and open the crate"
        f" '{CRATE_NAME}'. Don't load any track yet."
    )
    tag_values = ", ".join(
        f"{key} {value.name if isinstance(value, TrackColors) else value}" for key, value in DB_TAGS.items()
    )
    results.append(
        ask_each(
            f"{TAGS} (now titled '{NEW_TITLE}')",
            [f"Does its row show, before loading it: {tag_values}", "Once loaded, does it still show them all"],
        )
    )
    results.append(
        ask_each(
            RENAMED,
            [
                f"Is it listed once in the library, and once in the crate, as the file '{RENAMED_TO}', not missing",
                "Does it load and play",
            ],
        )
    )
    results.append(ask_each(KEPT, ["Is it gone from the library and the crate"]))
    results.append(ask_each(DELETED, ["Is it gone from the library and the crate"]))
    pause("Eject every track from the decks.")
    wait_for_serato(running=False)

    results += [f"Database Serato saved: {listed(DatabaseV2())}", f"Crate Serato saved: {listed(Crate(CRATE_PATH))}"]
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, CRATE_PATH]):
        run(check)
