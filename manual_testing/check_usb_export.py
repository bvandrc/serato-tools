"""Exports crates to a blank drive with `copy_crates_to_usb`, for Serato on another computer to check.

The crates are from a library of their own, built in the check's folder, so your own library isn't read or changed. One
export, inside a root crate, covers:
- Crates and subcrates, a smart crate, and a smart subcrate, which the export writes as regular crates.
- The library's crate order, which isn't alphabetical.
- Tracks that share a filename, in the same case and in others, which the export puts in subfolders.
- An earlier export's library on the drive, which the export replaces, keeping the rest of the drive's `_Serato_`
  folder, such as its History.

Run from the repo root: `python -m manual_testing.check_usb_export`. It asks for the drive's top-level folder, such as
`E:\\` or `/Volumes/USB`.
"""

import re
import shutil
from pathlib import Path

from serato_tools import usb_export
from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.smart_crate import SmartCrate
from serato_tools.usb_export import copy_crates_to_usb

from manual_testing.helpers.prompts import Tree, print_summary, print_tree, run
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir, make_track
from test.helpers.bin_files import LibraryFolders

TITLE = "USB export"

# what a blank drive may already hold, put there by the OS
SYSTEM_ENTRIES = {"System Volume Information", "$RECYCLE.BIN", ".Spotlight-V100", ".fseventsd", ".Trashes", ".DS_Store"}

# each track's path in the music folder, by its title
TRACKS = {
    "Basic": "Basic/Basic.mp3",
    "Same name (folder A)": "Folder A/Same Name.mp3",
    "Same name (folder B)": "Folder B/Same Name.mp3",
    "Case (folder A)": "Folder A/Case Name.mp3",
    "Case (folder C)": "Folder C/CASE NAME.mp3",
}

# the crate on the drive that every exported crate goes inside
ROOT_CRATE = "serato-tools checks"

# each crate, in the library's crate order, which isn't alphabetical, by its name as its file and the order file say
# it: a subcrate's after its parents', joined by %%, or ≫≫ for a smart crate. Each with its class and its tracks' titles
CRATES: dict[str, tuple[type[Crate] | type[SmartCrate], list[str]]] = {
    "Zebra": (Crate, ["Basic"]),
    "Parent": (Crate, []),
    "Parent%%Same names": (Crate, [t for t in TRACKS if t != "Basic"]),
    "Second parent": (Crate, []),
    "Second parent%%Inside": (Crate, ["Basic"]),
    "Second parent≫≫Smart inside": (SmartCrate, ["Case (folder A)"]),
    "Alpha smart": (SmartCrate, ["Basic"]),
}

# what an earlier export left on the drive, by its path on the drive: its library, which this one replaces, and a file
# standing in for the History Serato keeps of sets played from the drive, which it keeps
EARLIER_EXPORT = {
    "crate": "_Serato_/Subcrates/Earlier export.crate",
    "collapsed crates": "_Serato_/collapsed.pref",
    "History": "_Serato_/History/serato-tools check.txt",
}

# every file the export should leave on the drive, written out rather than worked out as the export does
EXPECTED_FILES = {
    # each track in the tracks folder, or a later one sharing a filename in a subfolder named after its own folder
    "Tracks/Basic.mp3",
    "Tracks/Same Name.mp3",
    "Tracks/Folder B/Same Name.mp3",
    "Tracks/Case Name.mp3",
    "Tracks/Folder C/CASE NAME.mp3",
    # the library, every crate inside the root crate, a smart crate's ≫≫ written as %%
    "_Serato_/database V2",
    "_Serato_/neworder.pref",
    "_Serato_/Subcrates/serato-tools checks%%Zebra.crate",
    "_Serato_/Subcrates/serato-tools checks%%Parent.crate",
    "_Serato_/Subcrates/serato-tools checks%%Parent%%Same names.crate",
    "_Serato_/Subcrates/serato-tools checks%%Second parent.crate",
    "_Serato_/Subcrates/serato-tools checks%%Second parent%%Inside.crate",
    "_Serato_/Subcrates/serato-tools checks%%Second parent%%Smart inside.crate",
    "_Serato_/Subcrates/serato-tools checks%%Alpha smart.crate",
    # kept from the earlier export
    EARLIER_EXPORT["History"],
}


def write_pref_file(path: Path, lines: list[str]):
    """Writes a pref file as Serato does: UTF-16-BE, with \\n line endings."""
    path.write_bytes("".join(f"{line}\n" for line in lines).encode("utf-16-be"))


def build_library(library_folders: LibraryFolders) -> list[str]:
    """Builds the library's tracks, database, crates, and crate order; returns the crate files to export."""
    paths = {title: library_folders.music_path(relpath) for title, relpath in TRACKS.items()}
    for title, path in paths.items():
        make_track(Path(path), title)
        library_folders.add_to_database(
            path,
            fields=[
                (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                (DatabaseV2.Fields.TITLE, title),
                (DatabaseV2.Fields.ARTIST, CHECKS_ARTIST),
            ],
        )

    crate_files = [
        library_folders.make_crate(name, [paths[t] for t in titles], crate_class)
        for name, (crate_class, titles) in CRATES.items()
    ]
    write_pref_file(
        Path(library_folders.serato_dir, "neworder.pref"),
        ["[begin record]", *(f"[crate]{name}" for name in CRATES), "[end record]"],
    )
    return crate_files


def write_earlier_export(drive: Path):
    """Leaves on the drive what an earlier export would have: a crate, collapsed crates, and History."""
    earlier_crate = Crate.new(str(drive / EARLIER_EXPORT["crate"]))
    Path(earlier_crate.filepath).parent.mkdir(parents=True)
    earlier_crate.save()
    write_pref_file(drive / EARLIER_EXPORT["collapsed crates"], ["[begin record]", "[playlist]Earlier export"])
    history = drive / EARLIER_EXPORT["History"]
    history.parent.mkdir(parents=True)
    history.write_text("Stands in for the History Serato keeps of sets played from the drive.\n")


def files_on_drive(drive: Path) -> list[str]:
    """Whether the drive holds the files expected, named exactly, and nothing else but what the OS puts there."""
    found = {
        path.relative_to(drive).as_posix()
        for path in drive.rglob("*")
        if path.is_file() and path.relative_to(drive).parts[0] not in SYSTEM_ENTRIES
    }
    missing, unexpected = sorted(EXPECTED_FILES - found), sorted(found - EXPECTED_FILES)
    if not (missing or unexpected):
        return [
            f"All {len(EXPECTED_FILES)} files expected, where expected, and no others",
            "The earlier export's crate and collapsed crates replaced, and its History kept",
        ]
    return [*(f"Missing: {path}" for path in missing), *(f"Unexpected: {path}" for path in unexpected)]


def crate_tree() -> Tree:
    """The crates Serato should show inside the root crate, in order, each labeled with its tracks' titles."""
    names = {name: tuple(re.split("%%|≫≫", name)) for name in CRATES}
    # each crate's children, by its name's parts, the root crate's by none
    subtrees: dict[tuple[str, ...], dict[str, Tree]] = {(): {}}
    for name, parts in names.items():
        crate_class, titles = CRATES[name]
        note = " [a regular crate, not smart]" if crate_class is SmartCrate else ""
        label = parts[-1] + note + (f": {', '.join(titles)}" if titles else "")
        subtrees[parts] = subtrees[parts[:-1]][label] = {}
    return subtrees[()]


def checklist() -> list[str]:
    """What to check in Serato on another computer, besides the crate tree."""
    return [
        f'The drive shows one top-level crate, "{ROOT_CRATE}", holding the crates in the tree\'s order (not alphabetical), each listing the tracks shown',
        'The drive shows no crate "Earlier export"',
        "Every track loads and plays, and none shows as missing",
        "Each loaded track's first hot cue has the track's title as its name, so it's the right file",
    ]


def ask_for_drive() -> Path:
    """Asks for a blank drive's top-level folder until it's given one."""
    while True:
        # without the quotes a path copied from Explorer or Finder may have
        drive = Path(input("\nThe blank drive's top-level folder, such as E:\\ or /Volumes/USB: ").strip().strip("'\""))
        if not drive.is_dir():
            print(f"Not a folder: {drive}")
        elif other := sorted(p.name for p in drive.iterdir() if p.name not in SYSTEM_ENTRIES):
            print(f"The drive isn't blank, it holds: {', '.join(other)}")
        else:
            return drive


def check():
    drive = ask_for_drive()

    folder = CHECKS_DIR / "usb-export"
    empty_dir(folder)
    try:
        library_folders = LibraryFolders(str(folder / "_Serato_"), str(folder / "Music"))
        crate_files = build_library(library_folders)
        write_earlier_export(drive)
        # 6.x's export reads the home library's database, stems crate, and crate order, so it's pointed at this one
        usb_export.LOCAL_SERATO_DIR = library_folders.serato_dir
        copy_crates_to_usb(crate_files, str(drive), "Tracks", root_crate=ROOT_CRATE)
    finally:
        # the drive holds all it needs
        shutil.rmtree(folder)

    print_summary(f"{TITLE}: files on the drive", files_on_drive(drive))
    print_summary(f"{TITLE}: check in Serato on another computer, with the drive plugged in", checklist())
    print_tree(ROOT_CRATE, crate_tree())


if __name__ == "__main__":
    run(check)
