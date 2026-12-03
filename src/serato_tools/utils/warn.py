"""Warnings pointed at the caller's code, for something it passed or called that the package warns about.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import os
import warnings
from pathlib import Path

import serato_tools
from serato_tools.utils import FileChangedOnDiskWarning

# the package's folder: a warning skips its frames, to point at the caller's code even when it came through another of
# the package's functions (Track.set_track_color calling TrackCuesV2's)
_PACKAGE_DIR = str(Path(serato_tools.__file__).parent) + os.sep


def warn_caller(message: str, category: type[Warning] = UserWarning):
    """Warns with `message`, pointed at the first frame outside the package: the code that called into it."""
    warnings.warn(message, category, skip_file_prefixes=(_PACKAGE_DIR,))


def warn_deprecated(message: str):
    """Warns that something the caller used is deprecated, as a `DeprecationWarning` pointed at its code."""
    warn_caller(message, DeprecationWarning)


def warn_changed_on_disk(filepath: Path):
    """Warns that saving `filepath` overwrites changes written to it since it was loaded, as a FileChangedOnDiskWarning."""
    warn_caller(
        f"{filepath} changed on disk since it was loaded or last saved, perhaps by Serato, which saves its library when"
        " it closes: saving overwrites those changes. To keep them, close Serato and load the file again.",
        FileChangedOnDiskWarning,
    )
