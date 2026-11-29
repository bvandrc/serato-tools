"""What the benchmarks share that isn't a fixture."""

import os

# the rounds a benchmark runs when each needs its own untimed setup, such as a fresh copy of the library: enough for
# the fastest, which the regression check compares, to settle
ROUNDS = 5


def make_file(path: str, content: bytes = b""):
    """Creates the file at `path`, and its folder, replacing any file there."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(content)
