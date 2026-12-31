"""Serato 4's library database, `master.sqlite`: its tracks and crates, read-only.

Serato 4 keeps its library in SQLite, in its settings folder, and exports it to `database V2` and the crates, which hold
less: a track's rating and rating emoji, for one, are only here. This reads it as Serato last wrote it, never changing it.

Serato syncs `master.sqlite` from a database for each location (drive) it has tracks on, the home library's
`root.sqlite` beside it, by revision. `Library.set_db_track_tags` writes a track's rating and emoji there, the only
thing serato-tools writes to Serato 4's databases.
"""

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum, unique
from pathlib import Path
from typing import Self, overload

from serato_tools.crate import Crate
from serato_tools.shared.bin_file_base import DEFAULT_TRACK_ROOT, expect_type
from serato_tools.shared.serato_dir import get_settings_dir
from serato_tools.smart_crate import SmartCrate
from serato_tools.utils import StrPath
from serato_tools.utils.files import path_match_key
from serato_tools.utils.warn import warn_caller

# where Serato keeps its library databases
_DEFAULT_DIR = get_settings_dir() / "Library"
# the home library's location database, which Serato syncs master.sqlite's home library tracks from
_DEFAULT_LOCATION_FILE = _DEFAULT_DIR / "root.sqlite"

# how a value is stored in SQLite
type SqliteValue = str | int | float | bytes | None


def _connect(file: Path, mode: str) -> sqlite3.Connection:
    """Opens the database at `file`, `ro` or `rw`: neither makes the file if it's gone."""
    return sqlite3.connect(f"{file.resolve().as_uri()}?mode={mode}", uri=True)


# how a streaming track's path starts
_STREAMING_PATH_PREFIX = "streaming://"


class SqliteTrack:
    """A track in the library, read from its row of the `asset` table: read a column with `get_value`."""

    @unique
    class Fields(StrEnum):
        """The `asset` table's columns, each named as `DatabaseV2.Fields` names the field holding the same value.

        Booleans are stored as 0 or 1, and times as Unix timestamps.
        """

        ID = "id"
        # the location (`location` table) the track is on: the drive its path is relative to
        LOCATION_ID = "location_id"
        # relative to the root of the drive the track is on, as `DatabaseV2.Fields.FILE_PATH`
        FILE_PATH = "portable_id"
        FILE_NAME = "file_name"
        SIZE = "file_size"
        BITRATE = "file_bit_rate"
        SAMPLE_RATE = "file_sample_rate"
        # `audio` or `video`
        TYPE = "type"
        # the file's extension, such as `mp3`
        FILE_TYPE = "format"
        TITLE = "name"
        ARTIST = "artist"
        ALBUM = "album"
        GENRE = "genre"
        BPM = "bpm"
        KEY = "key"
        GROUPING = "grouping"
        PUBLISHER = "label"
        COMPOSER = "composer"
        YEAR = "year"
        COMMENT = "comments"
        COMMENT_LANGUAGE = "comment_language"
        COMMENT_DESCRIPTION = "comment_descriptor"
        REMIXER = "remixer"
        TRACK_NUMBER = "track_number"
        DISC_NUMBER = "part_of_set"
        LENGTH_SEC = "length_sec"
        LENGTH_MS = "length_ms"
        # the track color, as 0xRRGGBB: a `TrackColors` value's `as_int` (`serato_tools.shared.track_colors`)
        COLOR = "color"
        # 0 to 1, a fifth per star (`POPM` rating / 255 for one Serato didn't write); NULL for a track never rated
        RATING = "rating"
        # the emoji the rating shows, empty for one never chosen, and `★` once the star is chosen again
        RATING_EMOJI = "emoji"
        DATE_ADDED = "time_added"
        DATE_MODIFIED = "time_modified"
        PLAY_COUNT = "dj_play_count"
        RECENTLY_PLAYED = "dj_recently_played"
        BEATGRID_LOCKED = "is_beatgrid_locked"
        CORRUPT = "is_corrupt"
        CORRUPT_REASON = "corrupt_description"
        MISSING = "is_missing"
        READ_ONLY = "is_readonly"
        # a bitmap, by Serato's schema, of what's been analyzed, though it's the same whichever analysis settings are on
        # (manual_testing/results.md); not the value of the track's `TXXX:Serato Analysis Flags` frame
        ANALYSIS_FLAGS = "analysis_flags"
        # above 0 once the track has stems, which the Stems crate's rule goes by
        STEMS_ANALYZE_STATE = "stems_analyze_state"
        # Unnamed, since what they hold is only a guess: external_id, video_portable_id, third_party_type (a streaming
        # service?), is_stale, is_whitelabel, is_karaoke, architectures, type_specific_data

    def __init__(self, values: dict[str, SqliteValue], track_root: Path):
        self._values = values
        self._track_root = track_root

    def __repr__(self) -> str:
        return f"SqliteTrack({self.path!r})"

    @property
    def path(self) -> str:
        """The track's path as Serato stores it, relative to the root of the drive it's on: `FILE_PATH`'s value."""
        # NOT NULL
        return expect_type(self._values[self.Fields.FILE_PATH], str, self.Fields.FILE_PATH)

    @property
    def is_streaming(self) -> bool:
        """Whether the track is from a streaming service, such as Spotify, with no file."""
        # streaming://<service>/<the service's track id>
        return self.path.startswith(_STREAMING_PATH_PREFIX)

    @property
    def abspath(self) -> Path:
        """The track's file: its path, from the root of the drive it's on.

        Raises ValueError for a streaming track (`is_streaming`), which has no file.
        """
        if self.is_streaming:
            raise ValueError(f"a streaming track has no file: {self.path}")
        return self._track_root / self.path

    @overload
    def get_value(self, field: str) -> SqliteValue: ...

    @overload
    def get_value[T](self, field: str, value_type: type[T]) -> T | None: ...

    def get_value(self, field: str, value_type: type | None = None) -> object:
        """The column `field`'s value, None if it's NULL; given `value_type`, typed as it.

        Raises KeyError for a column the table doesn't have, and DataTypeError for a value that isn't a `value_type`.
        """
        value = self._values[field]
        if value is None or value_type is None:
            return value
        return expect_type(value, value_type, field)


@dataclass(frozen=True)
class SqliteCrate:
    """A crate or smart crate in the library."""

    id: int
    name: str
    """The name Serato shows."""
    full_name: str
    """The name with its parents' before it, as `CrateOrder` lists it and its exported file is named: `Bass%%DnB`, and
    for a smart crate, `House≫≫Clubby` (even inside a regular crate). See `serato_tools.library.split_crate_name`."""
    is_smart: bool
    filename: str | None
    """The crate's exported file in `Subcrates` or `SmartCrates` (`Bass%%DnB.crate`), or None if Serato doesn't export
    it."""
    track_paths: list[str] = field(default_factory=list[str])
    """Its tracks' paths, in its order, as `SqliteTrack.path` gives them. A smart crate's are those its rules found
    when Serato last updated it."""
    rules: dict[str, object] | None = None
    """A smart crate's rules, from the JSON Serato stores them as, such as `{"conjunction": "AND", "rules": [{"type":
    "STRING", "attribute": "grouping", "operation": "CONTAINS", "value": "UNT", ...}], ...}`. None for a regular
    crate."""


class SqliteLibrary:
    """Serato 4's library database, `master.sqlite`, read into memory once, never changing it.

    `tracks` holds the tracks, `crates` the crates and smart crates of the Serato library, in the order Serato's sidebar
    shows them, and `stems_crate` the Stems crate. It's opened read-only, so it can be read while Serato is open, though
    Serato changes it as it's used.
    """

    DEFAULT_FILE = _DEFAULT_DIR / "master.sqlite"
    """The library on this computer."""
    TESTED_VERSIONS = frozenset({202})
    """The schema versions (`PRAGMA user_version`) checked against, of this database and a location's alike."""

    @unique
    class _Space(StrEnum):
        """A space a crate is in (the `space` table's `name`), of those read."""

        # the user's own crates
        LIBRARY = "Serato Library"
        # the Stems crate
        STEMS = "Stems"

    @unique
    class _ContainerType(IntEnum):
        """What a row of the `container` table is (its `type`)."""

        # the root of a space's crates, such as the Serato Library's
        SPACE_ROOT = 0
        CRATE = 1
        SMART_CRATE = 2

    # what Serato appends to a smart crate's name, followed by its location's UUID
    _SMART_CRATE_NAME_END = "\U00105e8a"

    def __init__(self, file: StrPath | None = None):
        """Reads the library database at `file`, this computer's by default.

        Raises FileNotFoundError if it doesn't exist. Warns for a schema version not in `TESTED_VERSIONS`, which it still
        reads, though some of it may be wrong, or raise sqlite3.OperationalError for a column or table it doesn't have.
        """
        self._filepath = Path(file) if file else self.DEFAULT_FILE
        if not self._filepath.is_file():
            raise FileNotFoundError(f"no Serato library database: {self._filepath}")
        with closing(_connect(self._filepath, "ro")) as connection:
            connection.row_factory = sqlite3.Row
            # one transaction, so every query reads the library as it was at the first, whatever Serato saves meanwhile
            connection.execute("BEGIN")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version not in self.TESTED_VERSIONS:
                # not an error, as it is for the files the package writes: nothing read here is written back
                warn_caller(
                    f"untested library database version {version}, so what's read from it may be wrong: {self._filepath}."
                    " Please open an issue at https://github.com/bvandrc/serato-tools/issues so it can be tested."
                )
            self._read(connection)

    @property
    def filepath(self) -> Path:
        """The path the database was read from."""
        return self._filepath

    def _read(self, connection: sqlite3.Connection):
        """Reads the tracks and crates."""
        # each location's drive: the home library's has no path
        roots = {
            row["id"]: Path(row["path"]) if row["path"] else DEFAULT_TRACK_ROOT
            for row in connection.execute("SELECT id, path FROM location")
        }
        fields = SqliteTrack.Fields
        columns = ", ".join(fields)
        self.tracks: list[SqliteTrack] = []
        tracks_by_id: dict[int, SqliteTrack] = {}
        for row in connection.execute(f"SELECT {columns} FROM asset ORDER BY {fields.ID}"):  # noqa: S608  # the Fields' names
            track = SqliteTrack(dict(row), roots.get(row[fields.LOCATION_ID], DEFAULT_TRACK_ROOT))
            self.tracks.append(track)
            tracks_by_id[row[fields.ID]] = track

        track_ids: dict[int, list[int]] = {}
        for row in connection.execute(
            "SELECT lc.container_id, ca.asset_id FROM container_asset ca"
            " JOIN location_container lc ON lc.id = ca.location_container_id ORDER BY ca.list_order"
        ):
            track_ids.setdefault(row["container_id"], []).append(row["asset_id"])
        rules = {
            row["container_id"]: json.loads(row["rules"])
            for row in connection.execute("SELECT container_id, rules FROM smart_crate_rules")
        }
        rows = connection.execute(
            "SELECT c.id, c.parent_id, c.name, c.type, s.name AS space, d.filename FROM container c"
            " LEFT JOIN space s ON s.id = c.space_id LEFT JOIN dj_container_metadata d ON d.container_id = c.id"
            " ORDER BY c.list_order"
        ).fetchall()
        children: dict[int | None, list[sqlite3.Row]] = {}
        for row in rows:
            children.setdefault(row["parent_id"], []).append(row)

        def build_crate(row: sqlite3.Row, parents: list[str]) -> SqliteCrate:
            is_smart = row["type"] == self._ContainerType.SMART_CRATE
            name = self._crate_name(row)
            separator = SmartCrate.SUBCRATE_SEPARATOR if is_smart else Crate.SUBCRATE_SEPARATOR
            return SqliteCrate(
                id=row["id"],
                name=name,
                full_name=separator.join([*parents, name]),
                is_smart=is_smart,
                filename=row["filename"],
                track_paths=[tracks_by_id[i].path for i in track_ids.get(row["id"], []) if i in tracks_by_id],
                rules=rules.get(row["id"]) if is_smart else None,
            )

        def build_crates_under(parent_id: int, parents: list[str]) -> list[SqliteCrate]:
            # each crate, then its subcrates, as the sidebar lists them
            crates: list[SqliteCrate] = []
            for row in children.get(parent_id, []):
                if row["type"] in (self._ContainerType.CRATE, self._ContainerType.SMART_CRATE):
                    crates.append(build_crate(row, parents))
                    crates += build_crates_under(row["id"], [*parents, self._crate_name(row)])
            return crates

        def space_crates(space: str) -> list[SqliteCrate]:
            # the crates under the space's root, none if it has none
            root = next(
                (row["id"] for row in rows if row["space"] == space and row["type"] == self._ContainerType.SPACE_ROOT),
                None,
            )
            return build_crates_under(root, []) if root is not None else []

        self.crates: list[SqliteCrate] = space_crates(self._Space.LIBRARY)
        self.stems_crate: SqliteCrate | None = next(iter(space_crates(self._Space.STEMS)), None)

    @classmethod
    def _crate_name(cls, row: sqlite3.Row) -> str:
        """The crate's name as Serato shows it, without what it appends to a smart crate's."""
        return str(row["name"]).split(cls._SMART_CRATE_NAME_END, 1)[0]


# a track's new stars and emoji, as TrackRating sets them; None leaves one as it is
type _RatingChange = tuple[int | None, str | None]


class _LocationDatabase:
    """A location's database (the home library's `root.sqlite`), open to set its tracks' rating and emoji: the only
    thing serato-tools writes to Serato 4's databases. Use it in a `with` block, which closes it.

    Serato syncs `master.sqlite` from it when it next opens, since a change raises its revision, as Serato's own do.
    """

    def __init__(self, file: Path):
        """Opens `file`, raising ValueError for a schema version not in `SqliteLibrary.TESTED_VERSIONS`."""
        self._connection = _connect(file, "rw")
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in SqliteLibrary.TESTED_VERSIONS:
            self._connection.close()
            raise ValueError(f"untested library database version {version}: {file}")

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object):
        self._connection.close()

    @staticmethod
    def get_file(track_root: Path) -> Path | None:
        """The location database of a library whose tracks are relative to `track_root`, or None if there's none: the
        home library's, if Serato 4 made one, and none for a library on a drive, whose isn't known yet."""
        if track_root != DEFAULT_TRACK_ROOT or not _DEFAULT_LOCATION_FILE.is_file():
            return None
        return _DEFAULT_LOCATION_FILE

    def set_ratings(self, changes: dict[str, _RatingChange]) -> tuple[bool, set[str]]:
        """Sets each track's rating and emoji, keyed by its path's `path_match_key`, in one transaction. Returns whether
        any changed, and the keys of the tracks found.

        A rating is stored as a fifth per star, and clearing one never set leaves it NULL, as `TrackRating` leaves the
        file.
        """
        fields = SqliteTrack.Fields
        found: set[str] = set()
        updates: list[tuple[float | None, str, int]] = []
        for asset_id, path, rating, emoji in self._connection.execute(
            f"SELECT {fields.ID}, {fields.FILE_PATH}, {fields.RATING}, {fields.RATING_EMOJI} FROM asset"  # noqa: S608  # the Fields' names
        ):
            change = changes.get(key := path_match_key(path))
            if change is None:
                continue
            found.add(key)
            stars, new_emoji = change
            new_rating = rating if stars is None or (stars == 0 and rating is None) else stars / 5
            new_emoji = emoji if new_emoji is None else new_emoji
            if (new_rating, new_emoji) != (rating, emoji):
                updates.append((new_rating, new_emoji, asset_id))
        if updates:
            with self._connection:
                # above the revision master.sqlite last synced, so Serato syncs these tracks when it next opens
                (revision,) = self._connection.execute("SELECT revision FROM serato").fetchone()
                revision += 1
                self._connection.execute("UPDATE serato SET revision = ?", (revision,))
                self._connection.executemany(
                    f"UPDATE asset SET {fields.RATING} = ?, {fields.RATING_EMOJI} = ?, revision = ?"  # noqa: S608  # the Fields' names
                    f" WHERE {fields.ID} = ?",
                    [(rating, emoji, revision, asset_id) for rating, emoji, asset_id in updates],
                )
        return bool(updates), found


def main():
    """The `serato_sqlite_library` CLI: prints the library's crates, every track, a crate's tracks, or a track's
    columns."""
    # ruff: disable[PLC0415, T201]
    import sys

    from serato_tools.library import split_crate_name
    from serato_tools.utils.cli import ArgumentParser

    @dataclass
    class Args:
        file: Path | None
        tracks: bool
        crate: str | None
        track: str | None

    parser = ArgumentParser()
    parser.add_argument(
        "file", nargs="?", type=Path, default=None, help=f"The library database. Default: {SqliteLibrary.DEFAULT_FILE}"
    )
    parser.add_argument("--tracks", action="store_true", help="List every track's path, as Serato stores it")
    parser.add_argument("--crate", help="List a crate's tracks, by its name with its parents' (Bass%%%%DnB)")
    parser.add_argument("--track", help="Print each column of a track, by its path as Serato stores it")
    args = Args(**vars(parser.parse_args()))

    def crate_label(crate: SqliteCrate) -> str:
        return f"{crate.name}{' (smart)' if crate.is_smart else ''}"

    library = SqliteLibrary(args.file)
    if args.tracks:
        print(*(track.path for track in library.tracks), sep="\n")
    elif args.crate is not None:
        crates = [*library.crates, *filter(None, [library.stems_crate])]
        named = [c for c in crates if split_crate_name(c.full_name) == split_crate_name(args.crate)]
        if not named:
            sys.exit(f"no crate named {args.crate}")
        if len(named) == 1:
            print(*named[0].track_paths, sep="\n")
        else:
            # a crate and a smart crate can share a name, so each under a heading saying which it is
            sections = ["\n  ".join([f"{crate_label(c)}:", *c.track_paths]) for c in named]
            print(*sections, sep="\n\n")
    elif args.track is not None:
        track = next((t for t in library.tracks if t.path == args.track.lstrip("/\\")), None)
        if track is None:
            sys.exit(f"no track at {args.track}")
        print(*(f"{field.name}: {track.get_value(field)!r}" for field in SqliteTrack.Fields), sep="\n")
    else:
        # each crate under its parent, as the sidebar shows them
        for crate in library.crates:
            depth = len(split_crate_name(crate.full_name)) - 1
            print(f"{'  ' * depth}{crate_label(crate)}: {len(crate.track_paths)} tracks")
        if library.stems_crate is not None:
            print(f"\n{crate_label(library.stems_crate)}: {len(library.stems_crate.track_paths)} tracks")
        print(f"\n{len(library.tracks)} tracks")
    # ruff: enable[PLC0415, T201]


if __name__ == "__main__":
    main()
