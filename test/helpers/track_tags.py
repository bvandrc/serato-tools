"""The test mp3 and the GEOB tag fixtures, copies of the mp3 with tags removed, AIFFs with its tags or none, and
reading its tags.

Needs the track_tags extra (mutagen), so only tests of track tags import it.
"""

import contextlib
import struct
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

from mutagen.aiff import AIFF
from mutagen.id3 import ID3, Frame
from mutagen.mp3 import MP3

from serato_tools.track_autotags import TrackAutotags
from serato_tools.track_beatgrid import TrackBeatgrid
from serato_tools.track_cues_v1 import TrackCuesV1
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_waveform import TrackWaveform
from serato_tools.utils.bin_file_base import SeratoBinFile
from serato_tools.utils.track_tags import ID3File, SeratoGeobTag, del_geob, open_tagfile

from test.helpers.bin_files import LibraryFolders
from test.helpers.files import copy_into

TEST_MP3 = Path("test/data/test_mp3.mp3")


class DATA_FILES:
    """The fixtures holding the bytes of one tag each, as Serato wrote them."""

    CUES_V2 = Path("test/data/track_cues_v2.bin")
    CUES_V1 = Path("test/data/track_cues_v1.bin")
    BEATGRID = Path("test/data/track_beatgrid.bin")
    AUTOTAGS = Path("test/data/track_autotags.bin")
    WAVEFORM = Path("test/data/track_waveform.bin")


# each GEOB tag class, with the fixture of its tag's bytes
GEOB_DATA: dict[type[SeratoGeobTag], Path] = {
    TrackCuesV2: DATA_FILES.CUES_V2,
    TrackCuesV1: DATA_FILES.CUES_V1,
    TrackBeatgrid: DATA_FILES.BEATGRID,
    TrackAutotags: DATA_FILES.AUTOTAGS,
    TrackWaveform: DATA_FILES.WAVEFORM,
}

# the test mp3's first cue, 42 ms before its nearest beat
FIRST_CUE_POSITION = 45104
# where the test mp3's cues end up once snapped to its beats with a 1/16 tolerance
SNAPPED_CUE_POSITIONS = [45146, 67472, 112125, 134449, 156776, 201428]


def cues_v2_data(variant: str = "") -> bytes:
    """The bytes of the Serato Markers2 tag in test/data/track_cues_v2{variant}.bin, such as "_analyzed"."""
    return Path(f"test/data/track_cues_v2{variant}.bin").read_bytes()


def copy_mp3(folder: Path, name: str = "test.mp3") -> Path:
    """A copy of the test mp3, which has every Serato tag, as `name` in `folder`."""
    return copy_into(folder, TEST_MP3, name)


def library_mp3s(folders: LibraryFolders, *names: str, fields: SeratoBinFile.EntryList | None = None) -> list[Path]:
    """Copies of the test mp3 in `folders`' music folder, as `names`, each added to its database with `fields`."""
    tracks = [copy_mp3(folders.music_dir, name) for name in names]
    folders.add_to_database(*tracks, fields=fields)
    return tracks


def copy_mp3_without_cues(folder: Path, name: str = "no_cues.mp3") -> Path:
    """A copy of the test mp3 without its Serato Markers2 and Serato Markers_ tags, as `name` in `folder`."""
    return copy_mp3_without(folder, TrackCuesV2.GEOB_KEY, TrackCuesV1.GEOB_KEY, name=name)


def copy_mp3_without_id3(folder: Path, name: str = "no_id3.mp3") -> Path:
    """A copy of the test mp3 without an ID3 tag, as `name` in `folder`."""
    path = copy_mp3(folder, name)
    MP3(path).delete()
    return path


def untagged_aiff(folder: Path, name: str = "untagged.aif") -> Path:
    """A short silent AIFF with no tags at all, as `name` in `folder`."""
    frames = 100
    # 1 channel, `frames` sample frames, 16 bits, at 44100 Hz (an 80-bit float)
    comm = struct.pack(">hIh", 1, frames, 16) + bytes.fromhex("400eac44000000000000")
    ssnd = struct.pack(">II", 0, 0) + b"\x00" * (frames * 2)
    body = b"AIFF" + b"COMM" + struct.pack(">I", len(comm)) + comm + b"SSND" + struct.pack(">I", len(ssnd)) + ssnd
    path = folder / name
    path.write_bytes(b"FORM" + struct.pack(">I", len(body)) + body)
    return path


def aiff_with_the_mp3s_tags(folder: Path, name: str = "test.aif") -> Path:
    """A short silent AIFF, as `name` in `folder`, with every ID3 frame the test mp3 has."""
    path = untagged_aiff(folder, name)
    aiff = AIFF(path)
    aiff.add_tags()
    mp3_tags = MP3(TEST_MP3).tags
    assert aiff.tags is not None
    assert mp3_tags is not None
    for frame in mp3_tags.values():
        aiff.tags.add(frame)
    aiff.save()
    return path


def copy_mp3_with_empty_id3(folder: Path, name: str = "empty.mp3") -> Path:
    """A copy of the test mp3 whose ID3 tag has no frames, as for one whose tags were cleared, as `name` in `folder`."""
    path = copy_mp3_without_id3(folder, name)
    mp3 = MP3(path)
    mp3.add_tags()
    mp3.save()
    return path


def copy_mp3_without(folder: Path, *geob_keys: str, name: str = "stripped.mp3") -> Path:
    """A copy of the test mp3 without its `geob_keys` GEOB tags, and with every other, as `name` in `folder`."""
    path = copy_mp3(folder, name)
    tagfile = open_tagfile(path)
    for geob_key in geob_keys:
        del_geob(tagfile, geob_key)
    tagfile.save()
    return path


def add_id3_frames(path: Path, *frames: Frame):
    """Adds `frames` to the ID3 tag of the file at `path`, and saves it."""
    tags = ID3(path)
    for frame in frames:
        tags.add(frame)
    tags.save(path)


def has_geob(path: Path, geob_key: str) -> bool:
    """Whether the audio file at `path` has the GEOB tag `geob_key`."""
    return f"GEOB:{geob_key}" in open_tagfile(path)


def has_tags_v1(path: Path) -> bool:
    """Whether the audio file at `path` has a Serato Markers_ tag."""
    return has_geob(path, TrackCuesV1.GEOB_KEY)


def cue_positions(tags: TrackCuesV2) -> list[int]:
    """The position of each of `tags`' cues, in order."""
    return [cue.position for cue in tags._from_entries().cues]


@contextlib.contextmanager
def tagfile_saves(tagfile: ID3File | None) -> Iterator[mock.MagicMock]:
    """Counts the saves of `tagfile` during the block, in the mock it gives, while still saving it."""
    assert tagfile is not None, "a tag read from bytes has no file to save"
    with mock.patch.object(tagfile, "save", wraps=tagfile.save) as save:
        yield save
