"""The default Serato folder, the package's logger, and its path type, shared by every module."""

import logging
import os
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger("serato-tools")

SERATO_DIR_NAME = "_Serato_"
# TODO(breaking): change to a Path
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
SERATO_DIR = str(Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME))  # noqa: PTH111
SERATO_DRIVE = Path(SERATO_DIR).drive

# a file or folder's path, as a str or a path object such as pathlib.Path; functions taking one return str paths
type StrPath = str | os.PathLike[str]


def str_path_keys[P: StrPath, V](mapping: Mapping[P, V]) -> dict[str, V]:
    """`mapping` keyed by each path as a `str`.

    Raises ValueError if two keys are the same path, given as a `str` and as a path object.
    """
    by_str = {os.fspath(path): value for path, value in mapping.items()}
    # a str and a path object for the same path are two keys of `mapping`, since they don't hash alike, but one here,
    # which would keep only the later one's value
    if len(by_str) < len(mapping):
        given = Counter(os.fspath(path) for path in mapping)
        twice = [path for path, count in given.items() if count > 1]
        raise ValueError(f"paths given more than once, as a str and as a path object: {twice}")
    return by_str
