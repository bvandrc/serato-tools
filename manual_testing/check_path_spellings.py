"""Checks what Serato does with a track listed in the database and a crate under more than one spelling of its path,
which every match of a track path in serato-tools treats as one track:
- The same path twice.
- The filename in another case. NTFS, FAT32, and exFAT open one file for both.
- Accents composed (NFC) and decomposed (NFD). macOS often gives a name decomposed, where the database usually holds it
  composed. NTFS doesn't normalize names, so on Windows the two are different files.

The tracks, in a folder of their own:
- A file with no accents, listed by its path twice, then with its filename in lower case.
- A file named composed, listed composed and decomposed.
- A file named decomposed, listed decomposed and composed.
- A file named decomposed that's not listed, for Serato to add when you drag the folder in.

Adds the entries to your own library's database and a crate, restoring the library at the end.

Run from the repo root: `python -m manual_testing.check_path_spellings`.
"""

import unicodedata
from pathlib import Path
from typing import Literal

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.utils.bin_file_base import SeratoBinFile

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track

type Spelling = Literal["as named", "in lower case", "NFC", "NFD"]

TITLE = "Track path spellings"
FOLDER = CHECKS_DIR / "path-spellings"
CRATE_NAME = "serato-tools path spellings"
CRATE_PATH = Path(Crate.DIR_PATH, CRATE_NAME + Crate.EXTENSION)

# each file's name, in the form it's named in, by its title, which its first hot cue has too
FILES: dict[str, str] = {
    "No accents": "No accents.mp3",
    "Named NFC": unicodedata.normalize("NFC", "Café, named NFC.mp3"),
    "Named NFD": unicodedata.normalize("NFD", "Café, named NFD.mp3"),
    "Named NFD, added by Serato": unicodedata.normalize("NFD", "Café, named NFD, added by Serato.mp3"),
}
# each entry in the database and the crate, in order: its file's title, and how its path is spelled
ENTRIES: list[tuple[str, Spelling]] = [
    ("No accents", "as named"),
    ("No accents", "as named"),
    ("No accents", "in lower case"),
    ("Named NFC", "NFC"),
    ("Named NFC", "NFD"),
    ("Named NFD", "NFD"),
    ("Named NFD", "NFC"),
]


def spelled(relpath: str, spelling: Spelling) -> str:
    """`relpath`, a path as the database stores it, spelled as `spelling` says."""
    if spelling == "as named":
        return relpath
    if spelling == "in lower case":
        folder, name = relpath.rsplit("/", 1)
        return f"{folder}/{name.lower()}"
    return unicodedata.normalize(spelling, relpath)


def shown(name: str) -> str:
    """`name`, saying which normalization it's in if it has accents, as both forms print the same."""
    if name.isascii():
        return name
    return f"{name} ({'NFC' if unicodedata.is_normalized('NFC', name) else 'NFD'})"


def listed(file: SeratoBinFile) -> list[str]:
    """Each of `file`'s entries in the check's folder, in order: its filename and its title, if any."""
    folder = file.get_relative_path(FOLDER).upper()
    return [
        shown(t.relpath.rsplit("/", 1)[-1])
        + (f': "{t.get_value(DatabaseV2.Fields.TITLE, str)}"' if DatabaseV2.Fields.TITLE in t.fields else "")
        for t in file.get_tracks()
        if t.relpath.upper().startswith(folder)
    ]


def check():
    empty_dir(FOLDER)
    for title, name in FILES.items():
        make_track(FOLDER / name, title)
    results = [f"Files in the folder: {', '.join(shown(p.name) for p in sorted(FOLDER.iterdir()))}"]

    database = DatabaseV2()
    paths = [spelled(database.get_relative_path(FOLDER / FILES[title]), spelling) for title, spelling in ENTRIES]
    for i, ((title, spelling), path) in enumerate(zip(ENTRIES, paths, strict=True), 1):
        # the database has no method that adds a track, and the crate's add_tracks skips a path it already lists
        database._entries.append(
            (
                DatabaseV2.Fields.TRACK,
                [
                    (DatabaseV2.Fields.FILE_PATH, path),
                    (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                    (DatabaseV2.Fields.TITLE, f"{title}, entry {i}, listed {spelling}"),
                    (DatabaseV2.Fields.ARTIST, CHECKS_ARTIST),
                ],
            )
        )
    database.save()

    crate = Crate.new(CRATE_PATH)
    crate._entries.extend((Crate.Fields.TRACK, [(Crate.Fields.TRACK_PATH, path)]) for path in paths)
    crate.save()

    results += [f"Database before: {'; '.join(listed(database))}", f"Crate before: {'; '.join(listed(crate))}"]

    wait_for_serato(running=True)
    pause(
        f"In Serato, drag the folder {FOLDER} into the library (onto All...), even though some of its tracks are"
        f' already there, so Serato adds "{FILES["Named NFD, added by Serato"]}" itself.'
    )
    pause(
        f'Then search the library for "{CHECKS_ARTIST}", and open the crate "{CRATE_NAME}". Take a screenshot of each,'
        " showing which rows are there and which are missing (?), to share with the summary. Loading a row shows which"
        " file it opened: its first hot cue is named after the file's title."
    )
    print("\nClose Serato, so it saves the database.")
    wait_for_serato(running=False)

    results += [
        f"Database after: {'; '.join(listed(DatabaseV2()))}",
        f"Crate after: {'; '.join(listed(Crate(CRATE_PATH)))}",
    ]
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, CRATE_PATH]):
        run(check)
