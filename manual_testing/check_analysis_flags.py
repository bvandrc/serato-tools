"""Finds out how Serato 4 sets a track's `TXXX:Serato Analysis Flags` frame, and whether it goes by it to analyze the
track again (#425).

First, tracks Serato never analyzed, each analyzed with only one of Serato's analysis settings on, and some with every
setting on, one of which you then edit. What each frame holds shows which bit is which analysis, beside `analysis_flags`
in Serato 4's library database.

Then, with Serato closed, whether deleting the analysis, the flags, or both makes Serato analyze a track again on load:
- Two of the library's tracks with `Library.delete_analysis`, which keeps the flags: one as it is, one with its flags
  deleted too.
- Copies of an analyzed track, new to the library, so that only their tags say what's been analyzed.

A track that keeps its analysis has its `Serato Autotags` BPM set to one Serato wouldn't find, so that analyzing it again
shows.

Changes your own library's database and adds two crates, restoring the library at the end. Your analysis settings aren't
restored: the check asks you to change them, and to set them back.

Run from the repo root: `python -m manual_testing.check_analysis_flags`.
"""

import shutil
from pathlib import Path

from mutagen.mp3 import MP3

from serato_tools import Crate, GeobKeys, Library, SqliteLibrary, SqliteTrack, Track, TrackTextFrames
from serato_tools.shared.track_tags import ANALYSIS_FLAGS_KEY, del_tag

from manual_testing.backup_serato import make_never_analyzed
from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, empty_dir
from test.helpers.track_tags import TEST_MP3

TITLE = "Analysis flags"
FOLDER = CHECKS_DIR / "analysis-flags"
# dragged onto Serato's crate list, which makes a crate named for each
NEW_DIR = FOLDER / "analysis-flags-new"
COPIES_DIR = FOLDER / "analysis-flags-copies"
CRATE_PATHS = [Crate.DEFAULT_DIR / (folder.name + Crate.EXTENSION) for folder in (NEW_DIR, COPIES_DIR)]

# never loaded, then one for each setting you turn on alone, up to this many
NOT_LOADED = "Not loaded"
SETTING_TRACKS = [f"Setting {i}" for i in range(1, 9)]
# analyzed with every setting on
EDITED = "All, edited"
SOURCE = "All, copied"
DELETED = "All, analysis deleted"
DELETED_WITH_FLAGS = "All, analysis and flags deleted"
ALL_TRACKS = [EDITED, SOURCE, DELETED, DELETED_WITH_FLAGS]

COPY = "Copy"
COPY_NO_FLAGS = "Copy, flags deleted"
COPY_DELETED = "Copy, analysis deleted"
COPY_DELETED_WITH_FLAGS = "Copy, analysis and flags deleted"
COPIES = [COPY, COPY_NO_FLAGS, COPY_DELETED, COPY_DELETED_WITH_FLAGS]

# a BPM Serato's analysis wouldn't find in the test mp3
MARKER_BPM = 91.5


def new_track(title: str) -> Path:
    """Where the never-analyzed track titled `title` is."""
    return NEW_DIR / f"{title}.mp3"


def copied_track(title: str) -> Path:
    """Where the copy of the analyzed track titled `title` is."""
    return COPIES_DIR / f"{title}.mp3"


def set_title(path: Path, title: str):
    text_frames = TrackTextFrames(path)
    text_frames.set(TrackTextFrames.Fields.TITLE, title)
    text_frames.set(TrackTextFrames.Fields.ARTIST, CHECKS_ARTIST)
    text_frames.save()


def delete_flags(path: Path):
    tagfile = MP3(path)
    del_tag(tagfile, ANALYSIS_FLAGS_KEY)
    tagfile.save()


def make_copy(title: str):
    """Copies the track analyzed with every setting on, changing its analysis and flags as `title` says."""
    path = copied_track(title)
    shutil.copyfile(new_track(SOURCE), path)
    set_title(path, title)
    track = Track(path)
    if title in {COPY_DELETED, COPY_DELETED_WITH_FLAGS}:
        track.delete_analysis()
    elif track.autotags.bpm is not None:
        track.autotags.set(bpm=MARKER_BPM)
    track.save()
    if title in {COPY_NO_FLAGS, COPY_DELETED_WITH_FLAGS}:
        delete_flags(path)


def describe_flags(value: str) -> str:
    """The flags as stored, with the bits set, counted from 0, if they're a decimal number."""
    if not value.isdecimal():
        return repr(value)
    number = int(value)
    bits = [str(i) for i in range(number.bit_length()) if number >> i & 1]
    return f"{value} (bits {', '.join(bits) or 'none'})"


def describe(path: Path, database_flags: dict[str, int]) -> str:
    """The track's flags, in its file and Serato 4's library database, and the analysis its tags hold."""
    tagfile = MP3(path)
    frame = tagfile.get(ANALYSIS_FLAGS_KEY)
    in_file = describe_flags(str(frame.text[0])) if frame is not None else "none"
    flags = database_flags.get(path.stem)
    in_database = describe_flags(str(flags)) if flags is not None else "not in it"
    track = Track(tagfile)
    beatgrid = "with markers" if track.beatgrid.entries else "no markers"
    details = {GeobKeys.AUTOTAGS: f"BPM {track.autotags.bpm}", GeobKeys.BEATGRID: beatgrid}
    tags = [f"{key} ({details[key]})" if key in details else str(key) for key in GeobKeys if f"GEOB:{key}" in tagfile]
    return f"flags {in_file}, in the database {in_database}; tags: {', '.join(tags) or 'none'}"


def read_database_flags() -> dict[str, int]:
    """Each of the check's tracks' `analysis_flags` in Serato 4's library database, by its title, or none for Serato 3."""
    if not SqliteLibrary.DEFAULT_FILE.is_file():
        return {}
    flags: dict[str, int] = {}
    for track in SqliteLibrary().tracks:
        # by its filename, since Windows can name the temp folder another way than Serato stores it
        if FOLDER.name in track.path and (value := track.get_value(SqliteTrack.Fields.ANALYSIS_FLAGS, int)) is not None:
            flags[Path(track.path).stem] = value
    return flags


def analyze_new_tracks() -> dict[str, str]:
    """Has you analyze the new tracks, returning the setting each `Setting` track was analyzed with, by its title."""
    wait_for_serato(running=True)
    pause(
        "In Serato's settings, note which analysis settings are on, to set them back at the end. Then turn every one of"
        " them off, such as analyzing on import, the beatgrid, BPM, key, autogain, and stems."
    )
    pause(
        f"Drag the folder {NEW_DIR} onto the crate list, on the left, which adds its tracks to the library and makes a"
        f" crate of them, '{NEW_DIR.name}'. Load its tracks only when asked."
    )
    settings = {SETTING_TRACKS[0]: "every setting off"}
    pause(
        f"With every analysis setting off, load '{SETTING_TRACKS[0]}', wait until its waveform is built, and eject it."
    )
    for title in SETTING_TRACKS[1:]:
        setting = input(
            "\nAn analysis setting to turn on alone, as Serato names it (Enter if there are no more): "
        ).strip()
        if not setting:
            break
        settings[title] = setting
        pause(f"Turn on only '{setting}'. Load '{title}', wait until Serato has analyzed it, and eject it.")
    pause("Turn on every analysis setting except analyzing on import, and leave them on until the check ends.")
    for title in ALL_TRACKS:
        pause(f"Load '{title}', wait until Serato has analyzed it, and eject it.")
    pause(f"Load '{EDITED}' again, set a hot cue, move its beatgrid, and eject it.")
    wait_for_serato(running=False)
    return settings


def check():
    empty_dir(FOLDER)
    NEW_DIR.mkdir()
    COPIES_DIR.mkdir()
    for title in [NOT_LOADED, *SETTING_TRACKS, *ALL_TRACKS]:
        make_never_analyzed(TEST_MP3, new_track(title))
        set_title(new_track(title), title)

    settings = analyze_new_tracks()
    database_flags = read_database_flags()
    results = [
        f"Analyzed, {settings.get(title, title)}: {describe(new_track(title), database_flags)}"
        for title in [NOT_LOADED, *settings, *ALL_TRACKS]
    ]

    # one at a time, so each says whether the database V2 Serato saved lists it
    library = Library()
    for title in (DELETED, DELETED_WITH_FLAGS):
        changed = library.delete_analysis([new_track(title)], include_locked=True).database_changed
        results.append(f"{title}, by Library.delete_analysis: database V2 {'changed' if changed else 'not changed'}")
    delete_flags(new_track(DELETED_WITH_FLAGS))
    for title in COPIES:
        make_copy(title)
    reloaded = [*map(new_track, (DELETED, DELETED_WITH_FLAGS)), *map(copied_track, COPIES)]
    results += [f"Before loading, {path.stem}: {describe(path, database_flags)}" for path in reloaded]

    wait_for_serato(running=True)
    pause(
        f"Drag the folder {COPIES_DIR} onto the crate list too, which makes a crate '{COPIES_DIR.name}'. Load its tracks"
        " only when asked."
    )
    for path in reloaded:
        pause(f"Load '{path.stem}', from the crate '{path.parent.name}', give Serato time to analyze it, and eject it.")
    pause("Set your analysis settings back as they were.")
    wait_for_serato(running=False)

    database_flags = read_database_flags()
    results += [f"After loading, {path.stem}: {describe(path, database_flags)}" for path in reloaded]
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER, *CRATE_PATHS]):
        run(check)
