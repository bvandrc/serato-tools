"""The default Serato folder and the package's logger, shared by every module."""

import logging
import os
from pathlib import Path

logger = logging.getLogger("serato-tools")

SERATO_DIR_NAME = "_Serato_"
# TODO(breaking): change to a Path
# expanduser rather than Path.home, which raises when there's no home directory to find, failing every import
SERATO_DIR = str(Path(os.path.expanduser("~"), "Music", SERATO_DIR_NAME))  # noqa: PTH111
SERATO_DRIVE = Path(SERATO_DIR).drive
