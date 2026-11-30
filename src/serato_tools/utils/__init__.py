"""The default Serato folder, whether Serato is open, the package's logger, and its path type, shared by every module."""

import logging
import os
import platform
import subprocess
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path

logger = logging.getLogger("serato-tools")

SERATO_DIR_NAME = "_Serato_"
# TODO(breaking): change to a Path
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
SERATO_DIR = str(Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME))  # noqa: PTH111
SERATO_DRIVE = Path(SERATO_DIR).drive


def serato_is_running() -> bool:
    """Whether Serato DJ Pro or Lite is open, which saves its library when it closes, over any changes saved meanwhile.

    Lists the running processes, taking about 50 ms on Windows. Always False on other OSes than Windows and macOS, where
    Serato doesn't run. Raises `OSError` or `subprocess.CalledProcessError` if the processes can't be listed.
    """
    # each found on PATH, as on every Windows and macOS install
    match platform.system():
        case "Windows":
            command = ["tasklist", "/FO", "CSV", "/NH"]
        case "Darwin":
            command = ["ps", "-A", "-o", "comm="]
        case _:
            return False
    # errors="replace": tasklist writes in the console's code page, which may not be the locale's that text=True decodes
    # with, and a garbled character elsewhere can't change whether "serato dj" is in the list
    processes = subprocess.run(command, capture_output=True, text=True, errors="replace", check=True).stdout
    # an executable's name on Windows ("Serato DJ Pro.exe"), and its path on macOS (".../MacOS/Serato DJ Lite")
    return "serato dj" in processes.casefold()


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
