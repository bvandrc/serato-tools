"""Pointing the USB export at a test's library folder."""

from pathlib import Path

import pytest

from serato_tools import usb_export
from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.utils import StrPath


def export_from(serato_dir: StrPath, monkeypatch: pytest.MonkeyPatch):
    """Makes the USB export read its local library from `serato_dir`, rather than from the default library folder.

    Undone at the end of the test, as `monkeypatch` undoes everything it set.
    """
    folder = Path(serato_dir)
    # the export builds these from the default library folder at import
    for name, value in [
        ("LOCAL_SERATO_DIR", str(folder)),
        ("LOCAL_SERATO_DATABASE_PATH", folder / DatabaseV2.FILENAME),
        ("LOCAL_SERATO_STEMS_CRATE_PATH", folder / Crate.SERATO_STEMS_CRATE_PATH),
        ("LOCAL_SERATO_DRIVE", folder.drive),
    ]:
        monkeypatch.setattr(usb_export, name, value)
