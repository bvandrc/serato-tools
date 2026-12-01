"""A synthetic Serato library: the test database with many more tracks, and crates of them, built with the test suite's
helpers."""

from dataclasses import dataclass
from pathlib import Path

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2

from test.helpers.bin_files import TEST_DATABASE, LibraryFolders

# how many tracks the database holds: fewer than a large DJ library's 10,000 or more, since CodSpeed runs each benchmark
# under Valgrind, many times slower, and a run's time grows with this; an instruction count shows a slowdown at any size
TRACK_COUNT = 1000
CRATE_COUNT = 25
# each crate holds this many tracks, overlapping the next crates', so most tracks are in more than one crate
CRATE_SIZE = 100

GENRES = ("House", "Techno", "Drum & Bass", "Dubstep", "Hip-Hop", "Downtempo", "Disco", "Garage")


@dataclass(frozen=True)
class SyntheticLibrary:
    """A library folder (`_Serato_`) and the music folder its tracks' paths point into.

    The track files themselves aren't created, except by `make_track_files`. The paths of the tracks and crates are
    `str`, as serato_tools takes them, so a benchmark passes them as they are rather than converting them as it's timed.
    """

    serato_dir: Path
    music_dir: Path
    track_paths: tuple[str, ...]
    crate_files: tuple[Path, ...]

    @property
    def database_file(self) -> Path:
        return self.serato_dir / "database V2"

    def make_track_files(self):
        """Creates a small file for each track, for the operations that read or move the tracks themselves."""
        for path in map(Path, self.track_paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(path.name.encode())


def write_library(root: Path, track_count: int = TRACK_COUNT) -> SyntheticLibrary:
    """Writes a library of `track_count` tracks, in genre folders, and `CRATE_COUNT` crates of them, under `root`.

    Its database is the test database with the tracks added, each with the fields of the test database's first track.
    """
    serato_dir = root / "_Serato_"
    music_dir = root / "Music"
    folders = LibraryFolders(str(serato_dir), str(music_dir))
    track_paths = tuple(
        str(music_dir / GENRES[i % len(GENRES)] / f"Artist {i % 1500} - Track {i}.mp3") for i in range(track_count)
    )
    # every field of a track Serato has analyzed, as it wrote them, but the path, which each track has its own of
    template = next(DatabaseV2(TEST_DATABASE).get_tracks()).to_entries()
    folders.add_to_database(*track_paths, fields=[e for e in template if e[0] != DatabaseV2.Fields.FILE_PATH])

    step = max(1, track_count // CRATE_COUNT)
    crate_files = tuple(
        # Serato names a subcrate's file with its parents' names before it
        folders.make_crate(
            Crate.SUBCRATE_SEPARATOR.join([GENRES[c % len(GENRES)], f"Crate {c}"]),
            [track_paths[(c * step + t) % track_count] for t in range(min(CRATE_SIZE, track_count))],
        )
        for c in range(CRATE_COUNT)
    )
    return SyntheticLibrary(serato_dir, music_dir, track_paths, crate_files)
