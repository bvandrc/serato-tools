"""The checks' track files, and the folder they go in."""

import dataclasses
import shutil
import tempfile
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from serato_tools.shared.bin_file_base import SeratoBinFile
from serato_tools.track import Track

from test.helpers.track_tags import TEST_MP3

# each check's files go in a folder of their own here, emptied when the check runs again: on the system drive, as the
# library's tracks must be
CHECKS_DIR = Path(tempfile.gettempdir(), "serato-tools-checks")

# the artist every check's tracks have, to find them in Serato
CHECKS_ARTIST = "serato-tools checks"

# the test mp3 with only its first 5 seconds of audio, in whole frames, and without its Xing header, which gave the
# whole track's length, for a check where Serato processes all of a track, such as separating its stems
SHORT_MP3 = Path("manual_testing/data/test_mp3_5_seconds.mp3")


def empty_dir(path: Path):
    """Creates a check's folder at `path`, emptying it if it's left over from an earlier run."""
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)


def make_track(path: Path, title: str, source: Path = TEST_MP3) -> Path:
    """A copy of `source` at `path`, titled `title` in its tags, with its first hot cue named `title` too.

    The cue name is read from the file when Serato loads it, where the title may come from the database, so it says
    which file Serato loaded. Its `Serato Markers_` tag is deleted, so it can't hide `Serato Markers2` (#290).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, path)
    track = Track(path)
    track.text_frames.set(track.text_frames.Fields.TITLE, title)
    track.text_frames.set(track.text_frames.Fields.ARTIST, CHECKS_ARTIST)
    track.cues_v2.modify_entries(
        lambda info: dataclasses.replace(info, cues=[dataclasses.replace(info.cues[0], name=title), *info.cues[1:]])
    )
    track.save()
    return path


def shown(name: str) -> str:
    """`name`, saying which normalization it's in if it has accents, as both forms print the same."""
    if name.isascii():
        return name
    return f"{name} ({'NFC' if unicodedata.is_normalized('NFC', name) else 'NFD'})"


def filenames_in(relpaths: Iterable[str], file: SeratoBinFile, folder: Path) -> list[str]:
    """The filenames of the track paths in `relpaths`, as `file` stores them, that are in `folder`, in order."""
    prefix = file.get_relative_path(folder).upper() + "/"
    return [path.rsplit("/", 1)[-1] for path in relpaths if path.upper().startswith(prefix)]
