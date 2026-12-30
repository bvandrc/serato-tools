"""What most callers need of the library side, importable from here: `from serato_tools import Library`."""

# `Track` and the tag classes aren't here, since they need mutagen, from the track_tags extra, which this file mustn't:
# importing any of the package's modules runs it
from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library, split_crate_name
from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.shared.bin_file_base import DataTypeError, DeeplyNestedListError
from serato_tools.shared.serato_dir import (
    DEFAULT_SERATO_DIR,
    SERATO_DIR_NAME,
    containing_serato_dir,
    find_serato_dir,
    is_serato_dir,
)
from serato_tools.shared.serato_process import (
    SeratoRunningError,
    SeratoRunningWarning,
    allow_serato_running,
    check_serato_closed,
    serato_is_running,
)
from serato_tools.smart_crate import SmartCrate
from serato_tools.usb_export import copy_crates_to_usb

# marks them as exported, for type checkers, which otherwise take an import here for this file's own use
__all__ = [
    "DEFAULT_SERATO_DIR",
    "SERATO_DIR_NAME",
    "CollapsedCrates",
    "Crate",
    "CrateOrder",
    "DataTypeError",
    "DatabaseV2",
    "DeeplyNestedListError",
    "Library",
    "SeratoRunningError",
    "SeratoRunningWarning",
    "SmartCrate",
    "allow_serato_running",
    "check_serato_closed",
    "containing_serato_dir",
    "copy_crates_to_usb",
    "find_serato_dir",
    "is_serato_dir",
    "serato_is_running",
    "split_crate_name",
]
