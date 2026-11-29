"""Creating the track files a benchmark reads or moves."""

from pathlib import Path


def make_file(path: str | Path, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
