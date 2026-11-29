"""The test suite's audio and tag fixtures, and creating the track files a benchmark reads or moves."""

import os

# test/helpers/track_tags names these too, but importing it would import the internals of serato_tools it uses, which
# an older release that the workflow times as a baseline may not have
TEST_MP3 = "test/data/test_mp3.mp3"
TEST_CUES_V2 = "test/data/track_cues_v2.bin"


def make_file(path: str, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)
