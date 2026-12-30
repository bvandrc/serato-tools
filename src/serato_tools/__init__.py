"""What most callers need of the library side, importable from here: `from serato_tools import Library`."""

# `as` marks each as exported, for type checkers and Ruff. `Track` and the tag classes aren't here, since they need
# mutagen, from the track_tags extra, which this file mustn't: importing any of the package's modules runs it
from serato_tools.crate import Crate as Crate
from serato_tools.database_v2 import DatabaseV2 as DatabaseV2
from serato_tools.library import Library as Library, split_crate_name as split_crate_name
from serato_tools.pref_files import CollapsedCrates as CollapsedCrates, CrateOrder as CrateOrder
from serato_tools.shared.bin_file_base import DataTypeError as DataTypeError
from serato_tools.shared.serato_dir import (
    DEFAULT_SERATO_DIR as DEFAULT_SERATO_DIR,
    SERATO_DIR_NAME as SERATO_DIR_NAME,
    containing_serato_dir as containing_serato_dir,
    find_serato_dir as find_serato_dir,
    is_serato_dir as is_serato_dir,
)
from serato_tools.shared.serato_process import (
    SeratoRunningError as SeratoRunningError,
    SeratoRunningWarning as SeratoRunningWarning,
    allow_serato_running as allow_serato_running,
    check_serato_closed as check_serato_closed,
    serato_is_running as serato_is_running,
)
from serato_tools.smart_crate import SmartCrate as SmartCrate
from serato_tools.usb_export import copy_crates_to_usb as copy_crates_to_usb
