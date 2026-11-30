"""Checks what Serato does with a track path whose accents are composed (NFC) in one place and decomposed (NFD) in
another, which every match of a track path treats as one track.

macOS often gives a name decomposed, where the database usually holds it composed. NTFS doesn't normalize names, so on
Windows the two are different files. The tracks, in a folder of their own:
- A file named composed, listed in the database and a crate composed and decomposed.
- A file named decomposed, listed decomposed and composed.
- A file named decomposed that's not listed, for Serato to add when you drag the folder in.

Adds the entries to your own library's database and a crate, restoring the library at the end.

Run from the repo root: `python -m manual_testing.check_unicode_paths`.
"""

import unicodedata
from typing import Literal

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.utils.bin_file_base import SeratoBinFile

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track

type Form = Literal["NFC", "NFD"]

TITLE = "Unicode track paths"
FOLDER = CHECKS_DIR / "unicode-paths"
CRATE_NAME = "serato-tools unicode paths"
CRATE_PATH = Crate.DEFAULT_DIR / (CRATE_NAME + Crate.EXTENSION)

# each file's name, in the form it's named in, by its title, which its first hot cue has too
FILES: dict[str, str] = {
    "Named NFC": unicodedata.normalize("NFC", "Café, named NFC.mp3"),
    "Named NFD": unicodedata.normalize("NFD", "Café, named NFD.mp3"),
    "Named NFD, added by Serato": unicodedata.normalize("NFD", "Café, named NFD, added by Serato.mp3"),
}
# each entry in the database and the crate: its file's title, and the form its path is in
ENTRIES: list[tuple[str, Form]] = [
    ("Named NFC", "NFC"),
    ("Named NFC", "NFD"),
    ("Named NFD", "NFD"),
    ("Named NFD", "NFC"),
]


def form(text: str) -> str:
    """Which normalization `text` is in, or both, for text with no accents."""
    forms = [f for f in ("NFC", "NFD") if unicodedata.is_normalized(f, text)]
    return " and ".join(forms) or "neither"


def listed(file: SeratoBinFile) -> list[str]:
    """Each of `file`'s entries in the check's folder: its filename, its form, and its title, if any."""
    folder = SeratoBinFile.get_relative_path(FOLDER).upper()
    return [
        f"{t.relpath.rsplit('/', 1)[-1]} ({form(t.relpath)})"
        + (f': "{t.get_value(DatabaseV2.Fields.TITLE, str)}"' if DatabaseV2.Fields.TITLE in t.fields else "")
        for t in file.get_tracks()
        if t.relpath.upper().startswith(folder)
    ]


def check():
    empty_dir(FOLDER)
    for title, name in FILES.items():
        make_track(FOLDER / name, title)
    results = [f"Files in the folder: {', '.join(f'{p.name} ({form(p.name)})' for p in sorted(FOLDER.iterdir()))}"]

    paths = [
        unicodedata.normalize(path_form, SeratoBinFile.get_relative_path(FOLDER / FILES[title]))
        for title, path_form in ENTRIES
    ]
    database = DatabaseV2()
    for (title, path_form), path in zip(ENTRIES, paths, strict=True):
        # the database has no method that adds a track, and the crate's add_tracks skips a path it already lists
        database._entries.append(
            (
                DatabaseV2.Fields.TRACK,
                [
                    (DatabaseV2.Fields.FILE_PATH, path),
                    (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                    (DatabaseV2.Fields.TITLE, f"{title}, listed {path_form}"),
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
