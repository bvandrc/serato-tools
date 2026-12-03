"""Copies of fixtures, mock files, and writes as another program makes them."""

import os
import shutil
from pathlib import Path


def copy_into(folder: Path, src: Path, name: str | None = None) -> Path:
    """A copy of `src` in `folder`, as `name` (its own name by default)."""
    path = folder / (name or src.name)
    shutil.copy(src, path)
    return path


def write_later(path: Path, data: bytes):
    """Writes `data` to `path` with a modification time a second after its last, as another program writing it later
    would, rather than one a filesystem with coarse times might give an earlier write too."""
    mtime_ns = path.stat().st_mtime_ns + 10**9
    path.write_bytes(data)
    os.utime(path, ns=(mtime_ns, mtime_ns))


# a folder's contents: file names and dicts of subfolders, or just a dict of subfolders, each name to its own contents
type MockTree = dict[str, MockTree] | list[str | dict[str, MockTree]]


def mock_files(tree: dict[Path, MockTree]) -> list[Path]:
    """Creates the folders and empty files in `tree`, and returns the files' paths, in order.

    `tree` maps each folder's path to its contents: `{music: ["A.mp3", ".DS_Store", {"Subfolder": []}]}` is a folder
    at `music` holding two files and an empty folder. The folders are created if they don't exist.
    """
    paths: list[Path] = []
    for folder, contents in tree.items():
        if isinstance(contents, str):
            # a bare string would otherwise be read as a list of names, one file per character
            raise TypeError(f"{folder!r} holds {contents!r}: a folder's contents are a list or dict, not a name")
        folder.mkdir(parents=True, exist_ok=True)
        for entry in [contents] if isinstance(contents, dict) else contents:
            if isinstance(entry, dict):
                paths += mock_files({folder / name: subtree for name, subtree in entry.items()})
            else:
                path = folder / entry
                path.touch()
                paths.append(path)
    return paths
