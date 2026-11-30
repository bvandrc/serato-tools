"""The default Serato folder, the package's logger, its path type, and where a library's track paths are relative to,
shared by every module."""

import logging
import os
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger("serato-tools")

SERATO_DIR_NAME = "_Serato_"
# TODO(breaking): change to a Path
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
SERATO_DIR = str(Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME))  # noqa: PTH111
SERATO_DRIVE = Path(SERATO_DIR).drive
# the folder the default library's (SERATO_DIR's) track paths are relative to: the root of the drive it's on
SERATO_TRACK_PATH_ROOT = Path(SERATO_DRIVE, os.sep)

# a file or folder's path, as a str or a path object such as pathlib.Path; functions taking one return str paths
type StrPath = str | os.PathLike[str]


def str_path_keys[P: StrPath, V](mapping: Mapping[P, V]) -> dict[str, V]:
    """`mapping` keyed by each path as a `str`.

    Raises ValueError if a path object and another key are the same path, however each is spelled (`"./a.mp3"` and
    `Path("a.mp3")`). Makes a `Path` of each key, unless every key is a `str`.
    """
    by_str = {os.fspath(path): value for path, value in mapping.items()}
    if all(isinstance(path, str) for path in mapping):
        return by_str
    # a str and a path object for the same path are two keys of `mapping`, since they don't hash alike, but one track,
    # which would keep only the later one's values. Compared as Paths, since a path object's spelling may differ from
    # the str's (Path drops `./` and doubled separators). Two strs are left as they were before path objects were taken
    keys_by_path: dict[Path, list[P]] = defaultdict(list)
    for path in mapping:
        keys_by_path[Path(path)].append(path)
    if twice := [keys for keys in keys_by_path.values() if len(keys) > 1 and not all(isinstance(k, str) for k in keys)]:
        given = [[os.fspath(key) for key in keys] for keys in twice]
        raise ValueError(f"paths given more than once, as a path object and as another key: {given}")
    return by_str


def get_track_path_root(file: StrPath) -> Path:
    """The folder that the track paths in a Serato library file are relative to.

    Serato stores track paths relative to the root of the drive its `_Serato_` folder is on: `E:\\` or `/Volumes/<drive>`
    for a library on an external drive, or the system drive's root for the home library (`~/Music/_Serato_`). A file
    outside any `_Serato_` folder is taken as the home library's.
    """
    # abspath, since unlike Path.absolute it collapses "..", and unlike Path.resolve it doesn't follow symlinks
    path = Path(os.path.abspath(file))  # noqa: PTH100
    # upper(), as NTFS, FAT32, and exFAT match names ignoring case
    serato_dir = next((p for p in (path, *path.parents) if p.name.upper() == SERATO_DIR_NAME.upper()), None)
    if serato_dir is None:
        return SERATO_TRACK_PATH_ROOT
    # an external drive keeps its _Serato_ folder at the drive's root, while the home library keeps it in the user's
    # Music folder, so the folder holding _Serato_ is a mount point only for an external drive
    if serato_dir.parent.is_mount():
        return serato_dir.parent
    return Path(serato_dir.drive, os.sep)
