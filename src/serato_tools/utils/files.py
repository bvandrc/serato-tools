"""Copying files to a drive only when they've changed, finding and clearing out the ones a folder no longer needs, and
comparing paths as a drive does.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import filecmp
import os
import shutil
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from serato_tools.utils import logger

# how far apart, in seconds, a file's and its copy's modification times can be: FAT32 stores them to 2 seconds
_COPY_MTIME_TOLERANCE = 2


def copy_if_changed(src_path: Path, dest_path: Path) -> bool:
    """Copies `src_path` to `dest_path`, unless it's there unchanged, and returns False if `src_path` doesn't exist.

    Reads neither file when they're the same size and were modified within 2 seconds of each other, as a copy made
    since `src_path` last changed is; otherwise compares their contents.
    """
    # each file stat'd once, rather than checking exists() before stat(), since this runs for every exported track and
    # a USB drive is slow to answer
    src_stat = _stat_or_none(src_path)
    if src_stat is None:
        return False
    dest_stat = _stat_or_none(dest_path)
    if (
        dest_stat is None
        or src_stat.st_size != dest_stat.st_size
        # copy2 gives the copy src's modification time, but FAT32 stores it to 2 seconds (exFAT to 10 ms), so it
        # rarely matches exactly, which made filecmp's quick check fail and read both files in full on every copy
        or (
            abs(src_stat.st_mtime - dest_stat.st_mtime) > _COPY_MTIME_TOLERANCE
            and not filecmp.cmp(src_path, dest_path, shallow=False)
        )
    ):
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info(f"copying {src_path}")
        shutil.copy2(src_path, dest_path)
    return True


def _stat_or_none(path: Path) -> os.stat_result | None:
    """The file's `stat()`, or None if it doesn't exist or can't be read, as `os.path.exists` treats it."""
    try:
        return path.stat()
    # not only FileNotFoundError: a folder it may not read, a path through a file, or a NUL in the path, which the
    # export skips as missing rather than stopping halfway through
    except (OSError, ValueError):
        return None


def drive_path_key(path: str | Path) -> str:
    """`path` as a drive compares paths, ignoring case and Unicode normalization, erring toward a match.

    Two paths a drive might hold as one file always match, but some it holds as two do too (`ß` matches `ss`), so it
    suits only a check where a false match is the safe mistake.
    """
    # a FAT32 or exFAT drive keeps a file's old name when it's overwritten under one differing in case, and macOS lists
    # an HFS+ drive's filenames decomposed (NFD), while paths from elsewhere are usually composed
    # TODO(casefold): keeps the Turkish dotless i apart from "I", which NTFS and exFAT may match, so files_not_in can
    # list a file the drive holds under the other spelling, and the export deletes it
    return unicodedata.normalize("NFC", str(path)).casefold()


def files_not_in(folder: Path, keep: Iterable[Path]) -> list[Path]:
    """The paths of the files under `folder` that aren't in `keep`.

    Paths are compared as a drive compares them, ignoring case and Unicode normalization, so a file in `keep` under a
    name differing only in those isn't listed.
    """
    # drive_path_key errs toward a match, so a file is at worst kept when it isn't needed, never deleted when it is
    keep_keys = {drive_path_key(path) for path in keep}
    return [
        path
        for dirpath, _, filenames in folder.walk()
        for filename in filenames
        if drive_path_key(path := dirpath / filename) not in keep_keys
    ]


def remove_empty_folders(folder: Path):
    """Removes every empty folder under `folder`, and any left empty by that, but not `folder` itself.

    A folder it can't remove is logged as an error and left, and the rest are still removed.
    """
    # bottom-up, so a folder holding only empty folders is empty by the time it's reached
    for dirpath, _, _ in folder.walk(top_down=False):
        if dirpath != folder and not any(dirpath.iterdir()):
            try:
                dirpath.rmdir()
            except OSError as e:
                logger.error(f"couldn't delete {dirpath}: {e}")


def is_inside_dir(path: Path, folder: Path) -> bool:
    """Whether `path` is inside `folder`, and not `folder` itself, once both are resolved to real paths."""
    path, folder = path.resolve(), folder.resolve()
    return path != folder and path.is_relative_to(folder)
