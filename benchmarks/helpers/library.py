"""A synthetic Serato library as large as a big real one: a database and crates, built from the test suite's fixtures.

The files are copied together from the fixtures' bytes, rather than built through serato_tools, so the suite can time
an older release of the package against the same library.
"""

import os
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

# how many tracks the database holds: about the size of a large DJ library, where a pass over every track starts to cost
TRACK_COUNT = int(os.environ.get("SERATO_BENCHMARK_TRACKS", "10000"))
CRATE_COUNT = 100
# each crate holds this many tracks, overlapping the next crates', so most tracks are in several crates
CRATE_SIZE = 300

GENRES = ("House", "Techno", "Drum & Bass", "Dubstep", "Hip-Hop", "Downtempo", "Disco", "Garage")

# the test suite's fixtures, as Serato wrote them: the database's tracks are the templates for the library's, and the
# crate's version, sort, and columns head each of its crates
DATABASE_FIXTURE = Path("test/data/database_v2_test.bin")
CRATE_FIXTURE = Path("test/data/TestCrate.crate")

type Entry = tuple[bytes, bytes]


def split_entries(data: bytes) -> list[Entry]:
    """The entries in `data`, each as its 4-byte field name and its payload, still encoded."""
    entries: list[Entry] = []
    offset = 0
    while offset < len(data):
        field, length = struct.unpack_from(">4sI", data, offset)
        offset += 8
        entries.append((field, data[offset : offset + length]))
        offset += length
    return entries


def join_entries(entries: Sequence[Entry]) -> bytes:
    """`entries` encoded, each after its header: its field name and its payload's length."""
    return b"".join(struct.pack(">4sI", field, len(payload)) + payload for field, payload in entries)


def relative_path(path: str) -> str:
    """`path` as Serato stores a track's: from its drive's root, `/`-separated."""
    full = Path(path)
    return full.relative_to(full.anchor).as_posix()


def read_fixture(path: Path) -> tuple[list[Entry], list[bytes]]:
    """A fixture's entries other than its tracks, and each track's payload."""
    entries = split_entries(path.read_bytes())
    return [e for e in entries if e[0] != b"otrk"], [payload for field, payload in entries if field == b"otrk"]


def database_bytes(track_paths: Sequence[str]) -> bytes:
    """A `database V2` file holding a track for each of `track_paths`, each a copy of one of the fixture's tracks."""
    header, templates = read_fixture(DATABASE_FIXTURE)
    template_fields = [split_entries(t) for t in templates]
    tracks: list[Entry] = []
    for i, path in enumerate(track_paths):
        # the fixture's track with this one's path; every other field as Serato wrote it
        fields = [
            (field, relative_path(path).encode("utf-16-be") if field == b"pfil" else payload)
            for field, payload in template_fields[i % len(template_fields)]
        ]
        tracks.append((b"otrk", join_entries(fields)))
    return join_entries([*header, *tracks])


def crate_bytes(track_paths: Sequence[str]) -> bytes:
    """A `.crate` file of `track_paths`, with the fixture's version, sort, and columns."""
    header, _ = read_fixture(CRATE_FIXTURE)
    tracks = [(b"otrk", join_entries([(b"ptrk", relative_path(p).encode("utf-16-be"))])) for p in track_paths]
    return join_entries([*header, *tracks])


@dataclass(frozen=True)
class SyntheticLibrary:
    """A library folder (`_Serato_`) and the music folder its tracks' paths point into.

    The track files themselves aren't created, except by `make_track_files`. The paths of the tracks and crates are
    `str`, as serato_tools takes them, so a benchmark passes them as they are rather than converting them as it's timed.
    """

    serato_dir: Path
    music_dir: Path
    track_paths: tuple[str, ...]
    crate_files: tuple[str, ...]

    @property
    def database_file(self) -> str:
        return str(self.serato_dir / "database V2")

    def make_track_files(self):
        """Creates a small file for each track, for the operations that read or move the tracks themselves."""
        for path in map(Path, self.track_paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(path.name.encode())


def write_library(root: Path, track_count: int = TRACK_COUNT) -> SyntheticLibrary:
    """Writes a library of `track_count` tracks, in genre folders, and `CRATE_COUNT` crates of them, under `root`."""
    serato_dir = root / "_Serato_"
    music_dir = root / "Music"
    track_paths = tuple(
        str(music_dir / GENRES[i % len(GENRES)] / f"Artist {i % 1500} - Track {i}.mp3") for i in range(track_count)
    )
    subcrates_dir = serato_dir / "Subcrates"
    subcrates_dir.mkdir(parents=True)
    (serato_dir / "database V2").write_bytes(database_bytes(track_paths))

    crate_files: list[str] = []
    step = max(1, track_count // CRATE_COUNT)
    for c in range(CRATE_COUNT):
        start = c * step
        tracks = [track_paths[(start + t) % track_count] for t in range(min(CRATE_SIZE, track_count))]
        # Serato names a subcrate's file with its parents' names, joined by %%
        crate_file = subcrates_dir / f"{GENRES[c % len(GENRES)]}%%Crate {c}.crate"
        crate_file.write_bytes(crate_bytes(tracks))
        crate_files.append(str(crate_file))

    return SyntheticLibrary(serato_dir, music_dir, track_paths, tuple(crate_files))
