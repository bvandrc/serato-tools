"""Where Serato keeps its library: the folder's name, the default library's and where its track paths are relative
to, and finding one given its drive."""

import os
from pathlib import Path

from serato_tools.utils import StrPath
from serato_tools.utils.files import path_match_key

SERATO_DIR_NAME = "_Serato_"
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
DEFAULT_SERATO_DIR = Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME)  # noqa: PTH111
# the folder the default library's track paths are relative to: the root of the drive it's on
DEFAULT_TRACK_PATH_ROOT = Path(DEFAULT_SERATO_DIR.drive, os.sep)


def is_serato_dir(path: StrPath) -> bool:
    """Whether `path` is named as a library folder is, `_Serato_`, in any case, as NTFS, FAT32, and exFAT match names."""
    return path_match_key(Path(path).name) == path_match_key(SERATO_DIR_NAME)


def find_serato_dir(path: StrPath) -> Path:
    """The library folder, `_Serato_`, that `path` names: either that folder itself, or the drive or folder it's in.

    Raises FileNotFoundError if there's no such folder.
    """
    serato_dir = Path(path)
    if not is_serato_dir(serato_dir):
        serato_dir /= SERATO_DIR_NAME
    if not serato_dir.is_dir():
        raise FileNotFoundError(f"no Serato library folder: {serato_dir}")
    return serato_dir
