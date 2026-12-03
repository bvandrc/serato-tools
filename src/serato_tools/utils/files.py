"""Copying files to a drive only when they've changed, finding and clearing out the ones a folder no longer needs,
comparing paths as filesystems do, and finding the spelling a drive lists a path under.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import filecmp
import os
import shutil
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from serato_tools.utils import StrPath, logger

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


def path_match_key(path: str | Path) -> str:
    """`path` as filesystems compare paths, ignoring case and Unicode normalization, for matching it against others.

    Some names a filesystem holds as two files match too (`ß` matches `ss`), as with any `upper()` match (#283).
    """
    # a FAT32 or exFAT drive keeps a file's old name when it's overwritten under one differing in case, and macOS lists
    # an HFS+ drive's filenames decomposed (NFD), while paths from elsewhere are usually composed
    path = str(path)
    # normalizing can't change an ASCII path, which most are, and skipping it made this a third faster
    return (path if path.isascii() else unicodedata.normalize("NFC", path)).upper()


class SpellingFinder:
    """Finds the spelling a drive lists a path under, listing each folder once however many paths in it are found."""

    def __init__(self):
        # each folder's names under their path_match_key, or None for one that can't be listed, by the folder's path
        self._folders: dict[str, dict[str, list[str]] | None] = {}

    def find(self, folder: str, relpath: str) -> str | None:
        """`relpath`, a `/`-separated path inside `folder`, with each name in it spelled as its folder lists it: in the
        case and Unicode normalization the drive holds it in.

        A name the folder lists exactly is kept. Returns None if a name isn't listed in any spelling, or if, on a
        case-sensitive drive, more than one name matches it and none exactly.
        """
        names: list[str] = []
        # str paths and os.listdir rather than Path, as StemsFinder lists folders, since this runs for every track
        for name in relpath.split("/"):
            spelled = name
            if name not in {"", ".", ".."}:
                listed = self._listing(folder)
                spellings = listed.get(path_match_key(name)) if listed is not None else None
                if not spellings:
                    return None
                if name not in spellings:
                    if len(spellings) > 1:
                        return None
                    spelled = spellings[0]
            names.append(spelled)
            # as listed, so the next folder's listing is cached under one spelling of its path
            folder = os.path.join(folder, spelled)  # noqa: PTH118  # a track path as Serato stores it stays a str
        return "/".join(names)

    def _listing(self, folder: str) -> dict[str, list[str]] | None:
        if folder not in self._folders:
            try:
                names = os.listdir(folder)  # noqa: PTH208  # far cheaper than iterdir's Path per name
            # a folder it may not read, or a path through a file, which then can't be found
            except OSError:
                self._folders[folder] = None
            else:
                by_key: dict[str, list[str]] = {}
                for listed in names:
                    by_key.setdefault(path_match_key(listed), []).append(listed)
                self._folders[folder] = by_key
        return self._folders[folder]


def dir_prefix(folder: StrPath) -> str:
    """`folder` as the start of each path inside it, for `startswith` to match a path against.

    It's normalized and `normcase`d (on Windows, lowercased with `\\` separators), so match it against a path made the
    same way. Its trailing separator keeps `/Volumes/USB` from matching `/Volumes/USB2/...`.
    """
    return os.path.normcase(os.path.join(os.path.normpath(folder), ""))  # noqa: PTH118


def is_definite_abspath(path: str) -> bool:
    """Whether `path` is absolute wherever it's used: on Windows, only with a drive or UNC share, since `\\Music\\...`
    is on whichever drive is current."""
    return bool(os.path.splitdrive(path)[0]) if os.name == "nt" else os.path.isabs(path)  # noqa: PTH117


def files_not_in(folder: Path, keep: Iterable[Path]) -> list[Path]:
    """The paths of the files under `folder` that aren't in `keep`.

    Paths are compared as a drive compares them, ignoring case and Unicode normalization, so a file in `keep` under a
    name differing only in those isn't listed.
    """
    # path_match_key errs toward a match, so a file is at worst kept when it isn't needed, never deleted when it is
    keep_keys = set(map(path_match_key, keep))
    return [
        path
        for dirpath, _, filenames in folder.walk()
        for filename in filenames
        if path_match_key(path := dirpath / filename) not in keep_keys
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
