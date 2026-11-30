"""Exports crates to a blank drive with `copy_crates_to_usb`, for Serato on another computer to check.

The crates are from a library of their own, built in the check's folder, so your own library isn't read or changed. One
export, inside a root crate, covers:
- Crates and subcrates, a smart crate, and a smart subcrate, which the export writes as regular crates.
- The library's crate order, which isn't alphabetical, and its collapsed crates: one parent collapsed, one expanded.
- Tracks that share a filename, in the same case and in others, which the export puts in subfolders. Among them are
  names with accents composed (NFC) and decomposed (NFD), and `Straße` beside `STRASSE`, which the export matches as
  one name (#283), though NTFS, FAT32, and exFAT keep them apart.
- One file listed under two spellings, which Serato keeps as two tracks, but the export copies and lists once (#300).

Run from the repo root: `python -m manual_testing.check_usb_export`. It asks for the drive's top-level folder, such as
`E:\\` or `/Volumes/USB`.
"""

import shutil
import unicodedata
from pathlib import Path

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library, split_crate_name
from serato_tools.pref_files import CollapsedCrates, CrateOrder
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
    "Accents, named NFC (folder A)": unicodedata.normalize("NFC", "Folder A/Café.mp3"),
    "Accents, named NFD (folder D)": unicodedata.normalize("NFD", "Folder D/Café.mp3"),
    "Sharp s (folder A)": "Folder A/Straße.mp3",
    "Double s (folder E)": "Folder E/STRASSE.mp3",
}
# one file, listed under its path and then with its filename in lower case, each with its own title
TWO_SPELLINGS = {
    "Spelled twice, first spelling": "Two spellings/Spelled Twice.mp3",
    "Spelled twice, second spelling": "Two spellings/spelled twice.mp3",
}

# the crate on the drive that every exported crate goes inside
ROOT_CRATE = "serato-tools checks"

# each crate, in the library's crate order, which isn't alphabetical, by its name as its file and the order file say
# it: a subcrate's after its parents', joined by %%, or ≫≫ for a smart crate. Each with its class and its tracks' titles
CRATES: dict[str, tuple[type[Crate] | type[SmartCrate], list[str]]] = {
    "Zebra": (Crate, ["Basic"]),
    "Parent": (Crate, []),
    "Parent%%Same names": (Crate, [t for t in TRACKS if t != "Basic"]),
    "Parent%%Two spellings": (Crate, list(TWO_SPELLINGS)),
    "Folded": (Crate, []),
    "Folded%%Inside": (Crate, ["Basic"]),
    "Folded≫≫Smart inside": (SmartCrate, ["Case (folder A)"]),
    "Alpha smart": (SmartCrate, ["Basic"]),
}
# collapsed in the library, where Parent is expanded
COLLAPSED = ["Folded"]

# every file the export should put on the drive, written out rather than worked out as the export does
EXPECTED_FILES = {
    # each track in the tracks folder, or a later one sharing a filename in a subfolder named after its own folder,
    # and the file with two spellings once
    "Tracks/Basic.mp3",
    "Tracks/Same Name.mp3",
    "Tracks/Folder B/Same Name.mp3",
    "Tracks/Case Name.mp3",
    "Tracks/Folder C/CASE NAME.mp3",
    unicodedata.normalize("NFC", "Tracks/Café.mp3"),
    unicodedata.normalize("NFD", "Tracks/Folder D/Café.mp3"),
    "Tracks/Straße.mp3",
    "Tracks/Folder E/STRASSE.mp3",
    "Tracks/Spelled Twice.mp3",
    # the library, every crate inside the root crate, a smart crate's ≫≫ written as %%
    "_Serato_/database V2",
    "_Serato_/neworder.pref",
    "_Serato_/collapsed.pref",
    "_Serato_/Subcrates/serato-tools checks%%Zebra.crate",
    "_Serato_/Subcrates/serato-tools checks%%Parent.crate",
    "_Serato_/Subcrates/serato-tools checks%%Parent%%Same names.crate",
    "_Serato_/Subcrates/serato-tools checks%%Parent%%Two spellings.crate",
    "_Serato_/Subcrates/serato-tools checks%%Folded.crate",
    "_Serato_/Subcrates/serato-tools checks%%Folded%%Inside.crate",
    "_Serato_/Subcrates/serato-tools checks%%Folded%%Smart inside.crate",
    "_Serato_/Subcrates/serato-tools checks%%Alpha smart.crate",
}


def write_pref_file(path: Path, lines: list[str]):
    """Writes a pref file as Serato does: UTF-16-BE, with \\n line endings."""
    path.write_bytes("".join(f"{line}\n" for line in lines).encode("utf-16-be"))


def build_library(library_folders: LibraryFolders) -> list[Path]:
    """Builds the library's tracks, database, crates, and pref files; returns the crate files to export."""
    paths = {title: library_folders.music_path(relpath) for title, relpath in {**TRACKS, **TWO_SPELLINGS}.items()}
    for title in TRACKS:
        make_track(Path(paths[title]), title)
    # one file for both spellings
    make_track(Path(paths["Spelled twice, first spelling"]), "Spelled twice")
    for title, path in paths.items():
        library_folders.add_to_database(
            path,
            fields=[
                (DatabaseV2.Fields.FILE_TYPE, "mp3"),
                (DatabaseV2.Fields.TITLE, title),
                (DatabaseV2.Fields.ARTIST, CHECKS_ARTIST),
            ],
        )

    crate_files: list[Path] = []
    for name, (crate_class, titles) in CRATES.items():
        crate_file = library_folders.make_crate(name, [paths[t] for t in titles], crate_class)
        if name == "Parent%%Two spellings":
            # add_tracks skipped the second spelling, as a path the crate lists in another case
            crate = Crate(crate_file)
            second = Crate.get_relative_path(paths["Spelled twice, second spelling"])
            crate._entries.append((Crate.Fields.TRACK, [(Crate.Fields.TRACK_PATH, second)]))
            crate.save()
        crate_files.append(crate_file)

    serato_dir = Path(library_folders.serato_dir)
    write_pref_file(
        serato_dir / CrateOrder.FILENAME, ["[begin record]", *(f"[crate]{name}" for name in CRATES), "[end record]"]
    )
    write_pref_file(
        serato_dir / CollapsedCrates.FILENAME,
        [line for name in COLLAPSED for line in ("[begin record]", f"[playlist]{name}", "[end record]")],
    )
    return crate_files


def files_on_drive(drive: Path) -> list[str]:
    """Whether the drive holds the files expected, named exactly, and nothing else but what the OS puts there."""
    found = {
        path.relative_to(drive).as_posix()
        for path in drive.rglob("*")
        if path.is_file() and path.relative_to(drive).parts[0] not in SYSTEM_ENTRIES
    }
    missing, unexpected = sorted(EXPECTED_FILES - found), sorted(found - EXPECTED_FILES)
    if not (missing or unexpected):
        return [f"All {len(EXPECTED_FILES)} files expected, where expected, and no others"]
    return [*(f"Missing: {shown(path)}" for path in missing), *(f"Unexpected: {shown(path)}" for path in unexpected)]


def shown(path: str) -> str:
    """`path`, saying which normalization it's in if it has accents, as both forms print the same."""
    if path.isascii():
        return path
    return f"{path} ({'NFC' if unicodedata.is_normalized('NFC', path) else 'NFD'})"


def crate_tree() -> Tree:
    """The crates Serato should show inside the root crate, in order, each labeled with its tracks' titles."""
    names = {name: tuple(split_crate_name(name)) for name in CRATES}
    # each crate's children, by its name's parts, the root crate's by none
    subtrees: dict[tuple[str, ...], dict[str, Tree]] = {(): {}}
    for name, parts in names.items():
        crate_class, titles = CRATES[name]
        notes: list[str] = []
        if any(other[:-1] == parts for other in names.values()):
            notes.append("collapsed" if name in COLLAPSED else "expanded")
        else:
            notes.append("no subcrates")
        if crate_class is SmartCrate:
            notes.append("a regular crate, not smart")
        if name == "Parent%%Two spellings":
            titles = [f"{titles[0]} (once, not twice)"]
        label = parts[-1] + (f" [{', '.join(notes)}]" if notes else "") + (f": {', '.join(titles)}" if titles else "")
        subtrees[parts] = subtrees[parts[:-1]][label] = {}
    return subtrees[()]


def checklist() -> list[str]:
    """What to check in Serato on another computer, besides the crate tree."""
    return [
        f'The drive shows one top-level crate, "{ROOT_CRATE}", holding the crates in the tree\'s order (not alphabetical), expanded or collapsed as marked, each listing the tracks shown',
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
        copy_crates_to_usb(
            crate_files, dest_drive_root=drive, dest_root_crate=ROOT_CRATE, library=Library(library_folders.serato_dir)
        )
    finally:
        # the drive holds all it needs
        shutil.rmtree(folder)

    print_summary(f"{TITLE}: files on the drive", files_on_drive(drive))
    print_summary(f"{TITLE}: check in Serato on another computer, with the drive plugged in", checklist())
    print_tree(ROOT_CRATE, crate_tree())


if __name__ == "__main__":
    run(check)
