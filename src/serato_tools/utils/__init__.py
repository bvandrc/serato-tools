"""The default Serato folder, the package's logger, its path type, where the default library's track paths are relative
to, and what names a library folder, shared by every module."""

import logging
import os
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger("serato-tools")

SERATO_DIR_NAME = "_Serato_"
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
DEFAULT_SERATO_DIR = Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME)  # noqa: PTH111
# the folder the default library's (DEFAULT_SERATO_DIR's) track paths are relative to: the root of the drive it's on
DEFAULT_TRACK_PATH_ROOT = Path(DEFAULT_SERATO_DIR.drive, os.sep)

# a file or folder's path, as a str or a path object such as pathlib.Path; functions taking one return Paths
type StrPath = str | os.PathLike[str]


def is_serato_dir(path: StrPath) -> bool:
    """Whether `path` is named as a library folder is, `_Serato_`, in any case, as NTFS, FAT32, and exFAT match names."""
    # upper() alone matches as utils.files' path_match_key would, which this module can't import: Unicode normalization,
    # the rest of what it does, can't change an ASCII name
    return Path(path).name.upper() == SERATO_DIR_NAME.upper()


def path_keys[P: StrPath, V](mapping: Mapping[P, V]) -> dict[Path, V]:
    """`mapping` keyed by each path as a `Path`.

    Raises ValueError if two keys are the same path, however each is spelled (`"./a.mp3"` and `Path("a.mp3")`), since
    as `Path`s they'd be one key, keeping only the later one's value.
    """
    # keys that don't hash alike (a str and a path object, or two spellings) can still be one path, so each is made a Path
    by_path: dict[Path, V] = {}
    keys_by_path: dict[Path, list[P]] = defaultdict(list)
    for key, value in mapping.items():
        path = Path(key)
        keys_by_path[path].append(key)
        by_path[path] = value
    if twice := [keys for keys in keys_by_path.values() if len(keys) > 1]:
        given = [[os.fspath(key) for key in keys] for keys in twice]
        raise ValueError(f"paths given more than once: {given}")
    return by_path
