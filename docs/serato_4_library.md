# Serato 4's library

Serato DJ Pro 4 keeps its library in SQLite databases, and still reads and writes `database V2` and the crates, which is how serato-tools' changes reach it. Found on Serato DJ Pro 4.0.10, Windows 11 ([the v4 findings](../manual_testing/serato_v4_findings.md)).

## The databases

- **`master.sqlite`,** in `%LOCALAPPDATA%\Serato\Library` (beside it, `-wal` and `-shm` files, as SQLite keeps it in WAL mode, and `Backups\`, a zip of each database). The computer's own: every location's tracks, plus the history, Prepare, collapsed crates, and list and search columns. `SqliteLibrary` reads it.
- **A location's database,** one per drive Serato has tracks on: the home library's `root.sqlite`, beside `master.sqlite`, and a drive's `_Serato_/Library/location.sqlite`, made the first time the drive is plugged in. It holds that location's tracks, crates, and `database V2` tables. `master.sqlite`'s `connection` table points at each.
- **Syncing:** each track, and each location database's `serato` table, has a `revision`, which each change raises. On opening, Serato syncs each location's changed tracks into `master.sqlite`, by revision.

## What they hold

- **Locations:** a `location` row for the home library, each drive Serato has opened, and each streaming service, whose `path` is NULL for every one. Which drive each is on is in `connection`, the location database Serato last opened for it: `root.sqlite` for the home library, and `<drive>/_Serato_/Library/location.sqlite` for a drive. A drive that wasn't connected then has no `connection` row, and Serato keeps its tracks and crates, hiding them until it's plugged in again. `connection` is empty for a moment while Serato opens or closes.
- **Tracks:** an `asset` row each, with a column for each value. A track's path (`portable_id`) is stored as `database V2`'s `pfil` is, relative to the root of its location's drive, and its color as the same `0xRRGGBB` int.
- **Streaming tracks** (Spotify, ...) are only here, not in `database V2` or the crates: a `portable_id` of `streaming://<service>/<track id>`, and a location of their own. `SqliteTrack.is_streaming` says which.
- **Crates:** `container` rows, type 1 for a crate and 2 for a smart crate, nested by `parent_id` under a root (type 0) for each space: Serato Library, Stems, Prepare, and each streaming service. `list_order` is the sidebar's order, crates and smart crates mixed, and a smart crate can be inside a regular crate. A smart crate's name ends in U+105E8A and its location's UUID, which Serato doesn't show.
- **A crate's tracks:** `container_asset`, a smart crate's too, as its rules last found them. Its exported file's name is in `dj_container_metadata` (`Parent%%Child.crate`, or `Parent≫≫Child.scrate`).
- **The Stems crate** is a smart crate in the Stems space, whose rule is a track's `stems_analyze_state` of at least 1 (see [stems.md](stems.md)).
- **Collapsed crates:** `container.expanded`, 0 for collapsed. Serato 4 no longer writes `collapsed.pref`, but reads it on its first launch, and a drive's on importing the drive.
- **The rating and its emoji:** `asset.rating` and `asset.emoji` (see [rating.md](rating.md)).

## `database V2` and the crates

- **Importing:** a location database's `last_seen_dbv2_library` holds the size and MD5 of each file it last exported or imported: `database V2`, each crate and smart crate, and `neworder.pref`. On opening, or on plugging in a drive, a file that differs makes Serato import `database V2` and the crates again, rebuilding the location's library from them: a track only the SQLite library holds is dropped, and a crate's tracks the library didn't have are added. Its log says "DJ library status is now IMPORT_REQUIRED".
- **Exporting:** Serato writes `database V2`, the crates, and `neworder.pref` from the SQLite library a few seconds after a track is changed in it, while still open ("Dbv2: Exporting DBv2 library"). Moving a crate in the sidebar doesn't start an export: it's written on closing. A track that a crate made elsewhere added isn't in `database V2` until then. Before each export, it zips the old files in `_Serato_/Export Backups/`.
- **The format** is unchanged: the same versions as Serato 3's, with each track's fields as before, apart from `bstm` (has stems), which Serato 4 no longer writes, and `utpc` (play count), now on every track.
- **On a drive** that serato-tools exported, Serato 4 zips the exported files into `_Serato_/DBV2-legacy.zip` when it first imports them, and on closing copies `_Serato_` to `_Serato_Backup`.
