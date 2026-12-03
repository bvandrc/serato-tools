"""The package's logger, its path type, and the warning its saves give, shared by every module."""

import logging
import os
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger("serato-tools")

# a file or folder's path, as a str or a path object such as pathlib.Path; functions taking one return Paths
type StrPath = str | os.PathLike[str]


class FileChangedOnDiskWarning(UserWarning):
    """Warned by a save that overwrites changes written to the file since it was loaded or last saved.

    Serato writes its library when it closes, so a file loaded while Serato was open, then saved after it closed,
    overwrites what Serato saved. Turn the warning into an error to keep a save from writing over them:
    `warnings.simplefilter("error", FileChangedOnDiskWarning)` makes the save raise it before writing anything.
    """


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
