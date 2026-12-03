"""Copying files to a drive only when they've changed, finding and clearing out the ones a folder no longer needs,
telling whether something wrote a file since it was read, and comparing paths as filesystems do.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import filecmp
import hashlib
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


# a file's size and modification time in nanoseconds, which writing it changes; None for a file that doesn't exist
type FileStamp = tuple[int, int] | None


def _stamp(stat: os.stat_result) -> FileStamp:
    return stat.st_size, stat.st_mtime_ns


def file_stamp(path: Path) -> FileStamp:
    """`path`'s stamp now, or None if it doesn't exist."""
    try:
        return _stamp(path.stat())
    except FileNotFoundError:
        return None


def read_with_stamp(path: Path) -> tuple[bytes, FileStamp]:
    """`path`'s bytes, with its stamp as they were read."""
    with path.open("rb") as f:
        # stamped before reading, so a write during the read leaves a stamp older than the bytes, and written_since
        # compares the bytes rather than missing the write
        stamp = _stamp(os.fstat(f.fileno()))
        return f.read(), stamp


def content_hash(data: bytes) -> bytes:
    """A hash of `data`, to tell whether a file's bytes differ from others without keeping them."""
    return hashlib.sha256(data).digest()


def written_since(path: Path, stamp: FileStamp, data_hash: bytes | None) -> bool:
    """Whether something changed `path` since it had `stamp` and held the bytes `data_hash` is the `content_hash` of.

    Created or deleted since counts as changed. Reads the file only when its size is unchanged but its modification
    time isn't, to tell a write of new bytes from a rewrite of the same ones.
    """
    now = file_stamp(path)
    if now == stamp:
        return False
    if now is None or stamp is None or now[0] != stamp[0]:
        return True
    # rewritten, perhaps with the bytes it held, as a program saving data it didn't change does
    return content_hash(path.read_bytes()) != data_hash


def is_same_file(path: Path, other: Path) -> bool:
    """Whether `path` and `other` are one file, by any paths to it, or the same path to a file that doesn't exist."""
    # abspath, since unlike Path.absolute it collapses "..", and unlike Path.resolve it doesn't follow symlinks; Path
    # equality ignores case only on Windows, as os.path.normcase does
    if Path(os.path.abspath(path)) == Path(os.path.abspath(other)):  # noqa: PTH100
        return True
    # the same file by another name: a symlink or hard link, or another case on a case-insensitive filesystem
    try:
        return path.samefile(other)
    except OSError:  # either doesn't exist, so they can't be the same file
        return False


def path_match_key(path: str | Path) -> str:
    """`path` as filesystems compare paths, ignoring case and Unicode normalization, for matching it against others.

    Some names a filesystem holds as two files match too (`ß` matches `ss`), as with any `upper()` match (#283).
    """
    # a FAT32 or exFAT drive keeps a file's old name when it's overwritten under one differing in case, and macOS lists
    # an HFS+ drive's filenames decomposed (NFD), while paths from elsewhere are usually composed
    path = str(path)
    # normalizing can't change an ASCII path, which most are, and skipping it made this a third faster
    return (path if path.isascii() else unicodedata.normalize("NFC", path)).upper()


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
