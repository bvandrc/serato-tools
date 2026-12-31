"""Sets up crates for Serato to export to a blank drive itself, then reads what it wrote there, to compare with
`copy_crates_to_usb`'s export: which files, where it puts the tracks, how it stores their paths, and whether its files
are in the library's format (the versions serato-tools reads, and the same fields).

The tracks, in a folder you drag onto Serato's crate list, which makes a crate of them (Serato 4 one crate of all of them,
those in its folders too):
- Basic: in the folder itself.
- Same name, in Folder A and in Folder B: two files named the same, to see how Serato keeps them apart on the drive.
- Café, in Folder A: a name with an accent, to see which normalization Serato names it in on the drive.

Adds the tracks to your own library, restoring the library at the end. The drive keeps what Serato exported.

Run from the repo root: `python -m manual_testing.check_serato_usb_export`. It asks for the drive's top-level folder,
such as `E:\\` or `/Volumes/USB`.
"""

import struct
from pathlib import Path

from serato_tools import DEFAULT_SERATO_DIR, SERATO_DIR_NAME, Crate, DatabaseV2
from serato_tools.shared.bin_file_base import SeratoBinFile

from manual_testing.helpers.drive import ask_for_drive, drive_files
from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track, shown

TITLE = "Serato's USB export"
FOLDER = CHECKS_DIR / "serato-export"
# each track's path in the folder, by its title
TRACKS = {
    "Basic": "Basic.mp3",
    "Same name (folder A)": "Folder A/Same Name.mp3",
    "Same name (folder B)": "Folder B/Same Name.mp3",
    "Café": "Folder A/Café.mp3",
}
# the crate Serato makes from the folder, in your library, and the subcrate it may make for each folder in it
CRATE_PATHS = [
    Crate.DEFAULT_DIR / (name + Crate.EXTENSION)
    for name in (
        FOLDER.name,
        *{
            f"{FOLDER.name}{Crate.SUBCRATE_SEPARATOR}{Path(relpath).parent}"
            for relpath in TRACKS.values()
            if "/" in relpath
        },
    )
]


def raw_version(file: Path) -> str:
    """The version a bin file says it is, without parsing the rest, which refuses a version not tested."""
    data = file.read_bytes()
    field, length = struct.unpack(">4sI", data[:8])
    if field != SeratoBinFile.Fields.VERSION.encode():
        return f"no {SeratoBinFile.Fields.VERSION} first"
    return data[8 : 8 + length].decode("utf-16-be")


def fields_by_title(database: DatabaseV2) -> dict[str, list[str]]:
    """The fields each of the check's tracks has in `database`, by its title."""
    title_field = DatabaseV2.Fields.TITLE
    return {
        track.get_value(title_field, str): track.fields
        for track in database.get_tracks()
        if title_field in track.fields and track.get_value(title_field, str) in TRACKS
    }


def read_drive(drive: Path) -> list[str]:
    results = [f"Files on the drive: {', '.join(map(shown, drive_files(drive)))}"]

    serato_dir = drive / SERATO_DIR_NAME
    database_file = serato_dir / DatabaseV2.FILENAME
    bin_files = [database_file, *sorted((serato_dir / Crate.LIB_DIR).glob("*.crate"))]
    for file in bin_files:
        if not file.is_file():
            results.append(f"{file.relative_to(drive).as_posix()}: missing")
            continue
        version = raw_version(file)
        name = file.relative_to(drive).as_posix()
        cls = DatabaseV2 if file == database_file else Crate
        if version not in cls.TESTED_VERSIONS:
            results.append(f"{name}: version {version!r}, which serato-tools doesn't read")
            continue
        paths = cls(file).get_track_relpaths()
        results.append(f"{name}: version {version!r}, tracks {', '.join(map(shown, paths)) or 'none'}")

    if database_file.is_file() and raw_version(database_file) in DatabaseV2.TESTED_VERSIONS:
        on_drive = fields_by_title(DatabaseV2(database_file))
        at_home = fields_by_title(DatabaseV2(DEFAULT_SERATO_DIR / DatabaseV2.FILENAME))
        for title in TRACKS:
            if title not in on_drive:
                results.append(f"{title}: not in the drive's database V2")
                continue
            added = [f for f in on_drive[title] if f not in at_home.get(title, [])]
            dropped = [f for f in at_home.get(title, []) if f not in on_drive[title]]
            results.append(
                f"{title}'s fields, against your library's: added {', '.join(added) or 'none'}, "
                f"dropped {', '.join(dropped) or 'none'}"
            )
    return results


def check():
    drive = ask_for_drive()
    empty_dir(FOLDER)
    for title, relpath in TRACKS.items():
        make_track(FOLDER / relpath, title)

    wait_for_serato(running=True)
    pause(
        f"In Serato, drag the folder {FOLDER} onto the crate list, on the left, which adds its tracks to the library, "
        f"by '{CHECKS_ARTIST}', and makes a crate of them, '{FOLDER.name}'. "
        "Wait a few seconds for Serato 4 to save the library."
    )
    pause(
        f"Drag the crate '{FOLDER.name}' onto the drive ({drive}), in the crate list or the Files panel, so Serato "
        "exports it, its tracks with it. Wait until it has finished copying."
    )
    pause("Close Serato, leaving the drive plugged in, in case it writes the drive's files when it closes.")
    wait_for_serato(running=False)
    print_summary(TITLE, read_drive(drive))


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, *CRATE_PATHS]):
        run(check)
