"""Creating the track files a benchmark reads or moves."""

from functools import cache
from pathlib import Path

from serato_tools.utils import StrPath

from test.helpers.track_tags import TEST_MP3


def make_file(path: StrPath, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@cache
def small_mp3() -> bytes:
    """The test mp3's tags and the first of its audio, which is all mutagen reads, so a copy per track stays small.

    Read once, then kept.
    """
    data = Path(TEST_MP3).read_bytes()
    # the ID3 header's tag size is 4 bytes of 7 bits each, after the 10-byte header
    tag_size = sum(b << (7 * (3 - i)) for i, b in enumerate(data[6:10]))
    return data[: 10 + tag_size + 64 * 1024]
