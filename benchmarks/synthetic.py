"""A synthetic Serato library as large as a big real one: a database and crates, written as Serato writes them.

The files are encoded here, from the format alone, rather than built through serato_tools, so the suite can time an
older release of the package against the same library.
"""

import os
import struct
from collections.abc import Sequence
from dataclasses import dataclass

# how many tracks the database holds: about the size of a large DJ library, where a pass over every track starts to cost
TRACK_COUNT = int(os.environ.get("SERATO_BENCHMARK_TRACKS", "10000"))
CRATE_COUNT = 100
# each crate holds this many tracks, overlapping the next crates', so most tracks are in several crates
CRATE_SIZE = 300

DATABASE_VERSION = "2.0/Serato Scratch LIVE Database"
CRATE_VERSION = "1.0/Serato ScratchLive Crate"
CRATE_COLUMNS = ("song", "playCount", "artist", "bpm", "key", "album", "length", "comment", "added")
GENRES = ("House", "Techno", "Drum & Bass", "Dubstep", "Hip-Hop", "Downtempo", "Disco", "Garage")
KEYS = ("1A", "2A", "3A", "4A", "5A", "6A", "7A", "8A", "9A", "10A", "11A", "12A", "1B", "2B", "3B", "4B")

type Value = str | bool | int | list[tuple[str, Value]]


def encode_entry(field: str, value: Value) -> bytes:
    """One entry of Serato's bin format: its 4-character field name, its length, then its value as the field's type."""
    # the value type is the field name's first letter, but the version, which is text
    kind = "t" if field == "vrsn" else field[0]
    if kind in ("o", "r"):
        assert isinstance(value, list)
        data = b"".join(encode_entry(f, v) for f, v in value)
    elif kind in ("p", "t"):
        assert isinstance(value, str)
        data = value.encode("utf-16-be")
    elif kind == "b":
        data = b"\x01" if value else b"\x00"
    elif kind in ("s", "u"):
        assert isinstance(value, int)
        data = struct.pack(">H" if kind == "s" else ">I", value)
    else:
        raise ValueError(f"no type for field {field}")
    return struct.pack(">4sI", field.encode("ascii"), len(data)) + data


def relative_path(path: str) -> str:
    """`path` as Serato stores a track's: from its drive's root, `/`-separated."""
    return os.path.splitdrive(path)[1].replace(os.sep, "/").lstrip("/")


def database_track(i: int, path: str) -> list[tuple[str, Value]]:
    """A database track entry with the fields Serato gives an analyzed track, varied by `i`."""
    genre = GENRES[i % len(GENRES)]
    added = 1_700_000_000 + i * 600
    return [
        ("ttyp", "mp3"),
        ("pfil", relative_path(path)),
        ("tsng", f"Track {i}"),
        ("tart", f"Artist {i % 1500}"),
        ("talb", f"Album {i % 3000}"),
        ("tgen", genre),
        ("tlen", f"0{3 + i % 5}:{i % 60:02}.{i % 100:02}"),
        ("tbit", "320.0kbps"),
        ("tsmp", "44.1k"),
        ("tsiz", f"{8 + i % 6}.{i % 10}MB"),
        ("tbpm", f"{70 + i % 110}.00"),
        ("tcom", f"Energy {i % 10} - {genre}"),
        ("tgrp", " "),
        ("tlbl", f"Label {i % 400}"),
        ("ttyr", str(1990 + i % 35)),
        ("tadd", str(added)),
        ("tkey", KEYS[i % len(KEYS)]),
        ("uadd", added),
        ("ulbl", 0x999999),
        ("utme", added - 10_000),
        ("utpc", i % 40),
        ("sbav", 0),
        ("bhrt", True),
        ("bmis", False),
        ("bply", i % 3 == 0),
        ("blop", False),
        ("bitu", False),
        ("bovc", True),
        ("bcrt", False),
        ("biro", False),
        ("bwlb", False),
        ("bwll", False),
        ("buns", False),
        ("bbgl", i % 7 == 0),
        ("bkrk", False),
        ("bstm", False),
    ]


def database_bytes(track_paths: Sequence[str]) -> bytes:
    """A `database V2` file holding a track for each of `track_paths`."""
    entries = [("vrsn", DATABASE_VERSION), *(("otrk", database_track(i, p)) for i, p in enumerate(track_paths))]
    return b"".join(encode_entry(f, v) for f, v in entries)


def crate_bytes(track_paths: Sequence[str]) -> bytes:
    """A `.crate` file of `track_paths`, with the sort and columns Serato gives a new crate."""
    entries: list[tuple[str, Value]] = [
        ("vrsn", CRATE_VERSION),
        ("osrt", [("tvcn", "key"), ("brev", False)]),
        *(("ovct", [("tvcn", column), ("tvcw", "0")]) for column in CRATE_COLUMNS),
        *(("otrk", [("ptrk", relative_path(p))]) for p in track_paths),
    ]
    return b"".join(encode_entry(f, v) for f, v in entries)


@dataclass(frozen=True)
class SyntheticLibrary:
    """A library folder (`_Serato_`) and the music folder its tracks' paths point into.

    The track files themselves aren't created, except by `make_track_files`.
    """

    serato_dir: str
    music_dir: str
    track_paths: tuple[str, ...]
    crate_files: tuple[str, ...]

    @property
    def database_file(self) -> str:
        return os.path.join(self.serato_dir, "database V2")

    def make_track_files(self):
        """Creates a small file for each track, for the operations that read or move the tracks themselves."""
        for path in self.track_paths:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(os.path.basename(path).encode())


def write_library(root: str, track_count: int = TRACK_COUNT) -> SyntheticLibrary:
    """Writes a library of `track_count` tracks, in genre folders, and `CRATE_COUNT` crates of them, under `root`."""
    serato_dir = os.path.join(root, "_Serato_")
    music_dir = os.path.join(root, "Music")
    track_paths = tuple(
        os.path.join(music_dir, GENRES[i % len(GENRES)], f"Artist {i % 1500} - Track {i}.mp3")
        for i in range(track_count)
    )
    subcrates_dir = os.path.join(serato_dir, "Subcrates")
    os.makedirs(subcrates_dir)
    with open(os.path.join(serato_dir, "database V2"), "wb") as f:
        f.write(database_bytes(track_paths))

    crate_files: list[str] = []
    step = max(1, track_count // CRATE_COUNT)
    for c in range(CRATE_COUNT):
        start = c * step
        tracks = [track_paths[(start + t) % track_count] for t in range(min(CRATE_SIZE, track_count))]
        # Serato names a subcrate's file with its parents' names, joined by %%
        crate_file = os.path.join(subcrates_dir, f"{GENRES[c % len(GENRES)]}%%Crate {c}.crate")
        with open(crate_file, "wb") as f:
            f.write(crate_bytes(tracks))
        crate_files.append(crate_file)

    return SyntheticLibrary(serato_dir, music_dir, track_paths, tuple(crate_files))
