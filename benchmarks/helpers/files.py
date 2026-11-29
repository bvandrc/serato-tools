"""Creating the track files a benchmark reads or moves."""

import os


def make_file(path: str, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)
