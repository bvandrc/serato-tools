# This is from this repo: https://github.com/sharst/seratopy
"""Serato crate files (`.crate`), and the `serato_crate` CLI for listing their tracks and fixing missing ones."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from serato_tools.utils import SERATO_DIR
from serato_tools.utils.crate_base import CrateBase


class Crate(CrateBase):
    """A Serato crate file (`.crate`): a list of track paths, along with the crate's column and sort settings."""

    TESTED_VERSIONS = frozenset({"1.0/Serato ScratchLive Crate"})
    EXTENSION = ".crate"
    DIR = "Subcrates"
    SUBCRATE_SEPARATOR = "%%"
    # TODO(breaking): change these to Paths
    DIR_PATH = str(Path(SERATO_DIR, DIR))
    SERATO_STEMS_CRATE_PATH = str(Path(DIR, "Serato Stems", "Stems.crate"))
    SERATO_STEMS_CRATE_NAME = "Stems"
    """The name Serato's pref files list the Stems crate (`SERATO_STEMS_CRATE_PATH`) by, which Serato shows above the
    other crates wherever the crate order lists it."""

    DEFAULT_ENTRIES: ClassVar[CrateBase.EntryList] = [
        (CrateBase.Fields.VERSION, "1.0/Serato ScratchLive Crate"),
        *CrateBase.DEFAULT_VIEW_ENTRIES,
    ]


def main():
    """The `serato_crate` CLI: prints crates, lists their tracks, or finds tracks whose files are missing."""
    # ruff: disable[PLC0415, T201]
    import argparse

    @dataclass
    class Args:
        file_or_dir: Path | None
        all: bool
        list_tracks: bool
        filenames_only: bool
        find_missing: bool

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "file_or_dir", nargs="?", type=Path, help="Set the crate file, or a directory to do all files in it"
    )
    parser.add_argument("--all", action="store_true", help="Perform actions on all crates.")
    parser.add_argument("-l", "--list_tracks", action="store_true", help="Only list tracks")
    parser.add_argument("-f", "--filenames_only", action="store_true", help="Only list track filenames")
    parser.add_argument("--find_missing", action="store_true", help="List files that do not exist")
    args = Args(**vars(parser.parse_args()))

    if args.all:
        args.file_or_dir = Path(Crate.DIR_PATH)

    if args.file_or_dir is None:
        print(f"must pass a file or dir, or --all!\nfiles in {Crate.DIR_PATH}:")
        print("\n".join(map(str, Crate.get_crate_paths())))
        sys.exit()

    for crate_path in Crate.get_crate_paths(args.file_or_dir):
        crate = Crate(crate_path)
        if args.find_missing:
            crate.find_missing()
        elif args.list_tracks or args.filenames_only:
            crate.print_track_paths(filenames_only=args.filenames_only)
        else:
            print(crate)
    # ruff: enable[PLC0415, T201]


if __name__ == "__main__":
    main()
