"""Where Serato keeps a library, and finding one, and where it keeps its settings."""

import os
import platform
from pathlib import Path

from serato_tools.utils import StrPath
from serato_tools.utils.files import path_match_key

SERATO_DIR_NAME = "_Serato_"
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
DEFAULT_SERATO_DIR = Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME)  # noqa: PTH111


def get_settings_dir() -> Path:
    """Serato's settings folder, where Serato 4 also keeps its library database: `%LOCALAPPDATA%\\Serato` on Windows, and
    `~/Library/Application Support/Serato` on macOS (and any other OS, where Serato doesn't run)."""
    # expanduser for the same reason as DEFAULT_SERATO_DIR
    home = Path(os.path.expanduser("~"))  # noqa: PTH111
    if platform.system() == "Windows":
        return Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"), "Serato")
    return home / "Library" / "Application Support" / "Serato"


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


def containing_serato_dir(path: StrPath) -> Path | None:
    """The library folder (`_Serato_`) that `path` is either in or is, as an absolute path, or None if it's in none."""
    # abspath, since unlike Path.absolute it collapses "..", and unlike Path.resolve it doesn't follow symlinks
    path = Path(os.path.abspath(path))  # noqa: PTH100
    return next((p for p in (path, *path.parents) if is_serato_dir(p)), None)
