"""The test suite's audio and tag fixtures, and creating the track files a benchmark reads or moves."""

from pathlib import Path

# test/helpers/track_tags names these too, but importing it would import the internals of serato_tools it uses, which
# an older release that the workflow times as a baseline may not have
TEST_MP3 = Path("test/data/test_mp3.mp3")
TEST_CUES_V2 = Path("test/data/track_cues_v2.bin")


def make_file(path: str | Path, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
