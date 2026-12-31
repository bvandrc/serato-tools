"""What most callers need of the package, importable from here: `from serato_tools import Library`."""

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
from serato_tools.shared.serato_install import SeratoInstall, get_installed_seratos
from serato_tools.shared.serato_process import (
    SeratoRunningError,
    SeratoRunningWarning,
    allow_serato_running,
    check_serato_closed,
    get_running_seratos,
    serato_is_running,
)
from serato_tools.shared.track_colors import TrackColors
from serato_tools.shared.track_tags import GeobKeys, MissingTagError, NoBeatgridError, NoCuesError, NoWaveformError
from serato_tools.smart_crate import SmartCrate
from serato_tools.sqlite_library import SqliteLibrary, SqliteTrack
from serato_tools.track import Track
from serato_tools.track_autotags import TrackAutotags
from serato_tools.track_beatgrid import TrackBeatgrid
from serato_tools.track_cues_v1 import TrackCuesV1
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_gain import TrackGain
from serato_tools.track_rating import TrackRating
from serato_tools.track_text_frames import TrackTextFrames
from serato_tools.track_waveform import TrackWaveform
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
    "GeobKeys",
    "Library",
    "MissingTagError",
    "NoBeatgridError",
    "NoCuesError",
    "NoWaveformError",
    "SeratoInstall",
    "SeratoRunningError",
    "SeratoRunningWarning",
    "SmartCrate",
    "SqliteLibrary",
    "SqliteTrack",
    "Track",
    "TrackAutotags",
    "TrackBeatgrid",
    "TrackColors",
    "TrackCuesV1",
    "TrackCuesV2",
    "TrackGain",
    "TrackRating",
    "TrackTextFrames",
    "TrackWaveform",
    "allow_serato_running",
    "check_serato_closed",
    "containing_serato_dir",
    "copy_crates_to_usb",
    "find_serato_dir",
    "get_installed_seratos",
    "get_running_seratos",
    "is_serato_dir",
    "serato_is_running",
    "split_crate_name",
]
