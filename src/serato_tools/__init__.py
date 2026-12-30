"""Everything most callers need, importable from here: `from serato_tools import Library`."""

import importlib
from typing import TYPE_CHECKING

# each module's names exported here. Each is imported only once it's asked for, by `__getattr__`, so importing the
# package loads none of them, and works without the track_tags extra, which some need
_EXPORTS = {
    "library": ("Library", "split_crate_name"),
    "database_v2": ("DatabaseV2",),
    "crate": ("Crate",),
    "smart_crate": ("SmartCrate",),
    "pref_files": ("CollapsedCrates", "CrateOrder"),
    "usb_export": ("copy_crates_to_usb",),
    "track": ("Track",),
    "track_autotags": ("TrackAutotags",),
    "track_beatgrid": ("TrackBeatgrid",),
    "track_cues_v1": ("TrackCuesV1",),
    "track_cues_v2": ("TrackCuesV2",),
    "track_gain": ("TrackGain",),
    "track_text_frames": ("TrackTextFrames",),
    "track_waveform": ("TrackWaveform",),
    "shared.bin_file_base": ("DataTypeError",),
    "shared.serato_dir": (
        "DEFAULT_SERATO_DIR",
        "SERATO_DIR_NAME",
        "containing_serato_dir",
        "find_serato_dir",
        "is_serato_dir",
    ),
    "shared.serato_process": (
        "SeratoRunningError",
        "SeratoRunningWarning",
        "allow_serato_running",
        "check_serato_closed",
        "serato_is_running",
    ),
    "shared.track_tags": ("MissingTagError", "NoBeatgridError", "NoCuesError", "NoWaveformError"),
}
_MODULES = {name: module for module, names in _EXPORTS.items() for name in names}

# the same names, for type checkers and editors, which don't run `__getattr__`; `as` marks each as exported
if TYPE_CHECKING:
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
    from serato_tools.shared.track_tags import (
        MissingTagError as MissingTagError,
        NoBeatgridError as NoBeatgridError,
        NoCuesError as NoCuesError,
        NoWaveformError as NoWaveformError,
    )
    from serato_tools.smart_crate import SmartCrate as SmartCrate
    from serato_tools.track import Track as Track
    from serato_tools.track_autotags import TrackAutotags as TrackAutotags
    from serato_tools.track_beatgrid import TrackBeatgrid as TrackBeatgrid
    from serato_tools.track_cues_v1 import TrackCuesV1 as TrackCuesV1
    from serato_tools.track_cues_v2 import TrackCuesV2 as TrackCuesV2
    from serato_tools.track_gain import TrackGain as TrackGain
    from serato_tools.track_text_frames import TrackTextFrames as TrackTextFrames
    from serato_tools.track_waveform import TrackWaveform as TrackWaveform
    from serato_tools.usb_export import copy_crates_to_usb as copy_crates_to_usb


def __getattr__(name: str) -> object:
    if name not in _MODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    try:
        value = getattr(importlib.import_module(f"{__name__}.{_MODULES[name]}"), name)
    except ModuleNotFoundError as error:
        if (error.name or "").split(".")[0] != "mutagen":
            raise
        raise ImportError(f'{name} needs the track_tags extra: pip install "serato-tools[track_tags]"') from error
    # kept, so that it's only looked up once
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted({*globals(), *_MODULES})
