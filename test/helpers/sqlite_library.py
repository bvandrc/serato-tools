"""Serato 4's library database, built from Serato's own schema, for tests of `SqliteLibrary`.

Run it (`python -m test.helpers.sqlite_library [master.sqlite]`) to write that schema again from a real library's
database, this computer's by default, such as for a new schema version.
"""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from serato_tools import SqliteLibrary, SqliteTrack

Fields = SqliteTrack.Fields

# the tables SqliteLibrary reads, as Serato creates them, written by `write_schema`
SCHEMA_FILE = Path("test/data/master_sqlite_schema.sql")
# those tables, in the order the schema file lists them
SCHEMA_TABLES = (
    "location",
    "connection",
    "space",
    "asset",
    "container",
    "location_container",
    "container_asset",
    "smart_crate_rules",
    "dj_container_metadata",
)
# the home library's location, whose tracks are on the system drive
HOME_LOCATION = 1


class MasterSqlite:
    """A `master.sqlite` being built at `filepath`: add tracks and crates, then `save()` to write it.

    It starts with the home library's location, connected unless `home_connected` is False, and the spaces Serato makes
    crates in, each with its root.
    """

    def __init__(self, filepath: Path, version: int = 202, *, home_connected: bool = True):
        self.filepath = filepath
        self._db = sqlite3.connect(filepath)
        self._db.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        self._db.execute(f"PRAGMA user_version = {version}")
        self.add_location(HOME_LOCATION, None, connected=home_connected)
        # the root of every space, then each space's, as Serato numbers them
        self._db.execute("INSERT INTO container (id, parent_id, name, type, list_order) VALUES (0, NULL, 'root', 0, 0)")
        self.space_roots: dict[str, int] = {}
        for space_id, space in ((4, "Prepare"), (5, "Serato Library"), (9, "Stems")):
            self._db.execute("INSERT INTO space (id, name) VALUES (?, ?)", (space_id, space))
            self._db.execute(
                "INSERT INTO container (id, parent_id, name, type, list_order, space_id) VALUES (?, 0, ?, 0, ?, ?)",
                (space_id, f"{space} root", space_id, space_id),
            )
            self.space_roots[space] = space_id
        self._next_order = 100

    def add_location(self, location_id: int, drive: Path | None, *, connected: bool = True):
        """Adds a location: a drive the library has tracks on, at `drive`, or the home library's for None.

        As Serato does, it leaves `location.path` NULL, and records the location database it opened for a connected one
        (`connection`).
        """
        self._db.execute("INSERT INTO location (id, path) VALUES (?, NULL)", (location_id,))
        if connected:
            database = (
                self.filepath.parent / "root.sqlite"
                if drive is None
                else drive / "_Serato_" / "Library" / "location.sqlite"
            )
            self._db.execute(
                "INSERT INTO connection (location_id, database_uri) VALUES (?, ?)", (location_id, str(database))
            )

    def add_track(self, path: str, location_id: int = HOME_LOCATION, **columns: object) -> int:
        """Adds a track at `path`, relative to its location's drive, with any other `asset` columns; returns its id."""
        values = {"external_id": 0, Fields.LOCATION_ID: location_id, Fields.FILE_PATH: path, **columns}
        cursor = self._db.execute(
            f"INSERT INTO asset ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",  # noqa: S608
            list(values.values()),
        )
        return int(cursor.lastrowid or 0)

    def add_crate(
        self,
        name: str,
        *,
        parent: int | None = None,
        smart: bool = False,
        tracks: tuple[int, ...] = (),
        filename: str | None = None,
        rules: dict[str, object] | None = None,
        space: str = "Serato Library",
        location_id: int = HOME_LOCATION,
    ) -> int:
        """Adds a crate, or a smart crate, after the others, in `parent` (a crate's id) or its space's root, holding
        `tracks` (their ids) in order, on the location `location_id`; returns its id."""
        if smart:
            # as Serato names a smart crate: its name, a private-use character, and its location's UUID
            name += "\U00105e8a9e5d00b9fe68459ba7c550cf9c5086c3"
        cursor = self._db.execute(
            "INSERT INTO container (parent_id, name, type, list_order, space_id) VALUES (?, ?, ?, ?, ?)",
            (self.space_roots[space] if parent is None else parent, name, 2 if smart else 1, self._order(), 0),
        )
        crate_id = int(cursor.lastrowid or 0)
        cursor = self._db.execute(
            "INSERT INTO location_container (container_id, location_id) VALUES (?, ?)", (crate_id, location_id)
        )
        location_crate_id = int(cursor.lastrowid or 0)
        for track_id in tracks:
            self._db.execute(
                "INSERT INTO container_asset (asset_id, location_container_id, space_asset_id, list_order)"
                " VALUES (?, ?, 0, ?)",
                (track_id, location_crate_id, self._order()),
            )
        if filename is not None:
            self._db.execute(
                "INSERT INTO dj_container_metadata (container_id, filename) VALUES (?, ?)", (crate_id, filename)
            )
        if rules is not None:
            self._db.execute(
                "INSERT INTO smart_crate_rules (container_id, version, rules) VALUES (?, 1, ?)",
                (crate_id, json.dumps(rules)),
            )
        return crate_id

    def save(self) -> Path:
        """Writes the database, and returns its path."""
        self._db.commit()
        self._db.close()
        return self.filepath

    def _order(self) -> int:
        """The next `list_order`, after every one so far."""
        self._next_order += 1
        return self._next_order


def write_schema(master_file: Path):
    """Writes `SCHEMA_FILE` from the real library database `master_file`: each of `SCHEMA_TABLES` as Serato created it.

    Only the tables' definitions, none of their rows, so it holds nothing of the library's.
    """
    # mode=ro: never changes the library
    with closing(sqlite3.connect(f"{master_file.resolve().as_uri()}?mode=ro", uri=True)) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        statements: list[str] = []
        for table in SCHEMA_TABLES:
            row = db.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
            if row is None:
                raise ValueError(f"no {table} table in {master_file}")
            statements.append(f"{row[0]};")
    header = (
        f"-- The tables of Serato DJ Pro 4's master.sqlite (schema version {version}) that SqliteLibrary reads, as Serato\n"
        "-- created them (sqlite_master), for the tests to build a library from. Written by test/helpers/sqlite_library.py.\n"
    )
    SCHEMA_FILE.write_bytes((header + "\n" + "\n\n".join(statements) + "\n").encode("utf-8"))


if __name__ == "__main__":
    write_schema(Path(sys.argv[1]) if len(sys.argv) > 1 else SqliteLibrary.DEFAULT_FILE)
