"""Warnings pointed at the caller's code, for something it passed or called that the package warns about.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import os
import warnings
from pathlib import Path

import serato_tools
from serato_tools.shared.serato_process import SeratoRunningError, SeratoRunningWarning, check_serato_closed

# the package's folder: a warning skips its frames, to point at the caller's code even when it came through another of
# the package's functions (Track.set_track_color calling TrackCuesV2's)
_PACKAGE_DIR = str(Path(serato_tools.__file__).parent) + os.sep


def warn_caller(message: str, category: type[Warning] = UserWarning):
    """Warns with `message`, pointed at the first frame outside the package: the code that called into it."""
    warnings.warn(message, category, skip_file_prefixes=(_PACKAGE_DIR,))


def warn_deprecated(message: str):
    """Warns that something the caller used is deprecated, as a `DeprecationWarning` pointed at its code."""
    warn_caller(message, DeprecationWarning)


def warn_if_serato_open_at_load(path: Path):
    """Warns, as a `SeratoRunningWarning`, if Serato is open while `path`, a file of its library, is loaded."""
    _warn_if_serato_open(
        f"loaded {path} while Serato is open, which saves its library when it closes: a save before then is skipped,"
        " and one after would write over what Serato saved, so close Serato and load it again to change it"
    )


def warn_if_serato_open_at_save(path: Path) -> bool:
    """Warns, as a `SeratoRunningWarning`, and returns True, if Serato is open, so `path`, a file of its library,
    mustn't be saved."""
    return _warn_if_serato_open(
        f"didn't save {path}, since Serato is open and saves its library over it when it closes: close Serato, then"
        " save again"
    )


def _warn_if_serato_open(message: str) -> bool:
    """Warns with `message`, as a `SeratoRunningWarning`, and returns True, if Serato is open (see
    `check_serato_closed`)."""
    try:
        check_serato_closed()
    except SeratoRunningError:
        warn_caller(message, SeratoRunningWarning)
        return True
    return False
