"""Comparing paths as a drive does.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import unicodedata
from pathlib import Path


def path_match_key(path: str | Path) -> str:
    """`path` as a drive compares paths, ignoring case and Unicode normalization.

    Some names a drive holds as two files match too (`ß` matches `ss`), as with any `upper()` match (#283).
    """
    # a FAT32 or exFAT drive keeps a file's old name when it's overwritten under one differing in case, and macOS lists
    # an HFS+ drive's filenames decomposed (NFD), while paths from elsewhere are usually composed
    path = str(path)
    # normalizing can't change an ASCII path, which most are, and skipping it made this a third faster
    return (path if path.isascii() else unicodedata.normalize("NFC", path)).upper()
