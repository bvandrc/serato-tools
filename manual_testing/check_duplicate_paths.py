"""Checks what Serato does with a track path listed more than once in the database or a crate, in the same case and in
another case.

`remove_duplicates`, `add_tracks`, and every match of a track path treat two paths that differ only in case as one track,
as NTFS, FAT32, and exFAT do.

Adds a track to your own library's database three times, and a crate listing it three times, restoring the library at
the end.

Run from the repo root: `python -m manual_testing.check_duplicate_paths`.
"""

from pathlib import Path

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.utils.bin_file_base import SeratoBinFile

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track

TITLE = "Duplicate track paths"
FOLDER = CHECKS_DIR / "duplicate-paths"
CRATE_NAME = "serato-tools duplicate paths"
CRATE_PATH = Crate.DEFAULT_DIR / (CRATE_NAME + Crate.EXTENSION)


def listed(file: SeratoBinFile, track: Path) -> str:
    """How often `file` lists `track`, in any case, with each path as stored and its title, if any."""
    relpath = SeratoBinFile.get_relative_path(track).upper()
    tracks = [t for t in file.get_tracks() if t.relpath.upper() == relpath]
    return f"{len(tracks)}: " + "; ".join(
        f"{t.relpath}"
        + (f' ("{t.get_value(DatabaseV2.Fields.TITLE, str)}")' if DatabaseV2.Fields.TITLE in t.fields else "")
        for t in tracks
    )


def check():
    empty_dir(FOLDER)
    track = make_track(FOLDER / "Duplicate path.mp3", "Duplicate path")
    relpath = SeratoBinFile.get_relative_path(track)
    # the same path twice, then with the file's name in another case
    paths = [relpath, relpath, f"{relpath.rsplit('/', 1)[0]}/{track.name.lower()}"]

    database = DatabaseV2()
    for i, path in enumerate(paths, 1):
        # the database has no method that adds a track, and the crate's add_tracks skips a path it already lists
        database._entries.append(
            (
                DatabaseV2.Fields.TRACK,
                [
                    (DatabaseV2.Fields.FILE_PATH, path),
                    (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                    (DatabaseV2.Fields.TITLE, f"Duplicate path, entry {i}"),
                    (DatabaseV2.Fields.ARTIST, CHECKS_ARTIST),
                ],
            )
        )
    database.save()

    crate = Crate.new(CRATE_PATH)
    crate._entries.extend((Crate.Fields.TRACK, [(Crate.Fields.TRACK_PATH, path)]) for path in paths)
    crate.save()

    written = {database.filepath: database.filepath.read_bytes(), CRATE_PATH: CRATE_PATH.read_bytes()}
    results = [f"Database before: {listed(database, track)}", f"Crate before: {listed(crate, track)}"]

    print(
        f'\nIn Serato, search the library for "{CHECKS_ARTIST}", then open the crate "{CRATE_NAME}", and note which'
        " entries each shows."
    )
    wait_for_serato(running=True)
    results += [
        f"Serato's library shows: {input('Which rows does the library show? ')}",
        f"Serato's crate shows: {input('Which rows does the crate show? ')}",
    ]
    print("\nClose Serato, so it saves the database.")
    wait_for_serato(running=False)

    database, crate = DatabaseV2(), Crate(CRATE_PATH)
    for name, file in (("Database", database), ("Crate", crate)):
        rewritten = (
            "rewritten by Serato" if file.filepath.read_bytes() != written[file.filepath] else "not rewritten by Serato"
        )
        results.append(f"{name} after ({rewritten}): {listed(file, track)}")
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, CRATE_PATH]):
        run(check)
