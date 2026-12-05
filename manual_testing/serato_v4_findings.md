# Serato v4 findings

What Serato DJ 4 changes from 3, following [new_serato_version.md](new_serato_version.md). Each finding has an action: ➖ none, 🟥 must do (something breaks without it), 🔲 to do (optional, or not yet known to break anything), ⏸️ not planned here (left to its linked issue), or ✅ done.

| | Old | New |
| --- | --- | --- |
| Serato DJ | Pro 3.3.5 | Pro 4.0.10 |
| OS | Windows 11 Pro (build 26300) | |
| serato-tools | 7.1.0 | |

## 1. Before upgrading

- **Baseline:**
  - install path: `C:\Program Files\Serato\Serato DJ Pro\Serato DJ Pro.exe`;
  - process name: `Serato DJ Pro.exe`;
  - manual checks: [results.md](results.md)'s, all on 3.3.5, taken to hold for 7.x though most ran on 6.x.
- **Every tag on one track:** every kind but a flip, which can't be added here, and BPM lock, which isn't needed.
- **Backup:** `~/serato-backups/v3`, with the library also copied by hand, and Serato's own backup.
  - folders: `~/Music/_Serato_` and `%LOCALAPPDATA%\Serato`; no external drive had a `_Serato_`, and there's no `%APPDATA%\Serato`;
  - test tracks: 5 from the library, the first with every kind of tag but a flip and BPM lock, and the others missing one more each, with the never-analyzed copy and a stems track.

## 2. First launch

Serato 4 keeps its library in SQLite, and writes `database V2` and the crates from it. Its log says that on first launch it imported `database V2` into SQLite, finding duplicate tracks, and then exported it back to `_Serato_`, with the export status set to "Automatic", right after "unique crate columns" was unchecked (no track was loaded). It was checked again on the second launch.

- **Reading `database V2`:** Serato 4 picks up changes made to `database V2` and the crates, as serato-tools makes them (step 4).
  - ✅ **Action:** found out in step 4.
  - 🔲 **Action:** decide whether serato-tools should change the SQLite library rather than `database V2` and the crates, since that's what Serato 4 keeps them in. Before deciding, with Serato closed:
    - 🔲 **Action:** change a track's value both in `database V2` and in `root.sqlite` (raising its revision), differently, and see which Serato 4 shows on opening: the `database V2` import's or the SQLite library's.
    - 🔲 **Action:** change a value `database V2` also holds (such as the grouping) only in `root.sqlite`, and see whether Serato 4 shows it, and exports it to `database V2`.
- **Prompts:** none: it didn't ask to convert or back up the library.
  - ➖ **Action:** none.
- **Install:** the same path and process name, `C:\Program Files\Serato\Serato DJ Pro\Serato DJ Pro.exe`, now 4.0.10.213, and `serato_is_running()` finds it. It also runs a new helper process, `serato_library_ipc_lock_tool.exe`, beside it, which `serato_is_running()` doesn't look for, but which exits with it.
  - ➖ **Action:** none: `serato_is_running()` needs no change.
  - **Installing 4 replaced 3**, so only one Serato DJ Pro is installed. Side by side, `get_running_seratos()` couldn't tell which is open, since Windows names only the app, as its docstring says.
  - ➖ **Action:** none: that's unlikely, as installing 4 removes 3.
- **Second launch:** no import, but it exported again, 30 seconds after opening, and nothing on closing.
  - ➖ **Action:** none, beyond reading `database V2`, above.
- **New files:**
  - `%LOCALAPPDATA%\Serato\Library\master.sqlite` and `root.sqlite`, the new library, each with the tracks (assets), the crates' metadata, smart crate rules, and, in `master.sqlite`, the history. `root.sqlite` has `last_seen_dbv2_library` and `dbv2_status` tables, so it may track changes made to `database V2`.
  - `%LOCALAPPDATA%\Serato\Library\Backups\`, a zip of each.
  - `_Serato_\DBV2-legacy.zip` and `_Serato_\Export Backups\backup-<time>.zip`: each the old `database V2` and crates, as they were.
  - **In `master.sqlite`:**
    - **Tracks:** one `asset` row each, with a column for each value. Paths (`portable_id`) and colors are stored as in `database V2`, and both list the same tracks.
    - **Crates:** crates and smart crates are `container` rows (type 1 and 2), nested by `parent_id` under a root for each space (type 0: Serato Library, Stems, Prepare, and each streaming service). `list_order` is the sidebar's order, crates and smart crates mixed, and Serato 4 can put a smart crate inside a regular crate.
    - **A smart crate's name** ends in U+105E8A and its location's UUID (`<name>􅺊<UUID>`), which Serato doesn't show.
    - **Each crate's tracks** are in `container_asset`, a smart crate's too, as its rules last found them. On this library, each crate's are its exported file's, in the same order.
    - **Its exported file** is named in `dj_container_metadata` (`Parent%%Child.crate`, and `Parent≫≫Child.scrate` for a smart crate inside a crate).
  - **`master.sqlite` and `root.sqlite`:** `root.sqlite` is a location's database: the home library's tracks (with no `location_id`), crates, and the `database V2` tables, with a `revision` on each track and in its `serato` table, which each change raises. `master.sqlite` is the computer's: every location's tracks (`location`, and `connection`, which points at each location's database), plus what's the computer's own (history, Prepare, collapsed crates, list columns, search columns). On opening, Serato syncs each location's changed tracks into it, by revision ("was last seen with revision 284 but now has revision 285", then "Sync: Updated 1 assets"). An external drive likely has a location database of its own.
  - ✅ **Action:** `SqliteLibrary` (`sqlite_library.py`) reads `master.sqlite`'s tracks and crates, and the `serato_sqlite_library` CLI prints them. Track colors are stored as in `database V2`, so `TrackColors` moved to `utils/track_colors.py`, which needs no extra, with `as_int` / `from_int` for that form. Not the history, which serato-tools doesn't read for Serato 3 either.
- **`database V2`:** same version (`2.0/Serato Scratch LIVE Database`), and it still parses and round-trips byte for byte. Every track was rewritten, in the same order:
  - `bstm` (has stems) was removed from every track;
    - ✅ **Action:** noted in `Fields` that Serato 4 no longer writes `HAS_STEMS`. Nothing in serato-tools reads it.
    - ✅ **Action:** found how Serato 4 knows a track has stems, now that it doesn't keep `bstm` (step 5).
  - `utpc` (play count) was added to every track that didn't have it, and now follows `ufsb`;
    - ➖ **Action:** none: `PLAY_COUNT` is already named.
  - the tracks that were listed twice, under paths differing only in case, now are once, keeping the entry added later (later `tadd`), whatever the file's own case (#174);
    - ✅ **Action:** commented on #174.
- **Crates:** the crates whose `osrt` (sorting) held only `brev` (reverse), with no column (`tvcn`), lost it, and were still without it after "unique crate columns" was checked again. The others, each with a column, kept theirs. Otherwise unchanged, and they still parse and round-trip byte for byte.
  - ➖ **Action:** none: serato-tools reads `osrt` either way.
- **`neworder.pref`:** the Stems crate's line was removed. Serato never went by it, always showing the Stems crate above the others.
  - ✅ **Action:** `CrateOrder`'s docstring now says Serato 3 lists the Stems crate and Serato 4 leaves it out.
- **Settings:** the license files and `user_tokens.json` changed, and the QML cache, as expected.
  - ➖ **Action:** none.

## 3. Track tags

The library's own test tracks were loaded rather than copies of them, and compared with the backup's copies.

- **Loading alone:** changed nothing: each track and the stems file are byte for byte the backup's copy.
- **Editing** a copy of the first track (a hot cue moved, one recolored and named, a saved loop added, the track color changed, the beatgrid nudged, and the comment edited), still ID3v2.4, and the same file size:
  - **`Serato Markers2`:** the same version and size (470 bytes), and every entry parses, with no new entry kinds. But serato-tools' rewrite of it isn't byte for byte: Serato 4 dropped the whole last base64 group, which held only the null byte ending the content, where Serato 3 kept one character of it (`...AAEA` where serato-tools writes `...AAEAA`). Seen once, where the content plus its null byte came to 1 more than a multiple of 3; Serato 3's fixtures of that length keep the character. Step 7's `check_cues_v2_size` found why: Serato 4 writes the payload's plain base64, without the null byte, keeping its `=` padding.
    - ✅ **Action:** got Serato 4 tags of each length in step 7, and decided to keep writing Serato 3's form (see there).
  - **`Serato Markers_`:** written, 318 bytes, version `02 05`, where the track had none.
    - ✅ **Action:** re-ran `check_cues_v1_shadow` in step 7: a stale `Serato Markers_` still shadows `Serato Markers2` in Serato 4, so `delete_tags_v1` stays.
    - 🔲 **Action:** find out whether Serato 3 wrote a `Serato Markers_` on an edit too (step 9).
  - **`Serato BeatGrid`:** rewritten, 79 to 78 bytes, and parses.
    - ➖ **Action:** none.
  - **`Serato Autotags`:** its BPM changed with the beatgrid (70 to 70.01).
    - ➖ **Action:** none.
  - **Text frames:**
    - `TBPM` is now written as UTF-8 `70.010000`, where it was Latin-1 `70`;
      - ➖ **Action:** none: `analyze_beatgrid` reads `70.010000` as a float.
    - a `TLEN` (length in ms) was added;
      - ✅ **Action:** added `LENGTH` (`TLEN`) to `TrackTextFrames.Fields`, for reading it: Serato works it out from the audio.
    - the comment is written to `COMM('', 'eng')` as UTF-8, where serato-tools writes Latin-1 when the text fits, and `COMM('ID3v1 Comment', 'eng')` was left holding the old comment.
      - 🔲 **Action:** in step 7, check that Serato 4 shows the comment serato-tools writes (🟥 if not), then decide whether `TrackTextFrames` should write it as Serato 4 does (UTF-8, leaving `ID3v1 Comment`). Reading already works: `TrackTextFrames` gets Serato 4's new comment, which it wrote before the stale `ID3v1 Comment`.
- **Analyzing** a copy of `never analyzed.mp3`, imported with "analyze on import" and "analyze beatgrid" on:
  - `Serato Autotags`, `RVA2:SeratoGain`, and `TKEY` are byte for byte the old version's, and it added `TBPM` (UTF-8 `70.000000`) and `TLEN`;
  - `Serato BeatGrid`: one marker at 70 BPM, which parses, where the old version's copy has the grid edited by hand;
  - `Serato Overview` differs from the old version's copy, though an earlier analysis, without the beatgrid, matched it byte for byte;
  - no `Serato Markers2` (`TrackCuesV2` reads the track as having no cues), `Serato Markers_`, or `Serato Analysis`, which the old version's copy has, though perhaps only from its edits;
  - ➖ **Action:** none: serato-tools reads all of it.
- **Analyzing settings:** with "analyze beatgrid" off, Serato 4 wrote no `Serato BeatGrid`, and an analyzed track isn't analyzed again on load, even after turning it on. A copy of an analyzed track, with its `Serato Analysis Flags`, imported with it on, got an empty `Serato BeatGrid` (no markers), with `Serato Markers2` holding only the track color and BPM lock, and a `Serato Markers_`.
  - ➖ **Action:** none: serato-tools reads an empty beatgrid as no beatgrid (`NoBeatgridError`), as before.

## 4. Database and crates

- **Changes serato-tools makes:** with Serato closed, serato-tools set one track's grouping in `database V2`, added it to a crate, and made a new crate holding it. On opening, Serato 4 showed all three at once, and wrote nothing back: once it and its helper process had exited, and its log ended ("DataStore has stopped"), every file was still byte for byte as serato-tools wrote it. The new crate showed though `neworder.pref` doesn't list it, as in Serato 3.
  - **How:** `root.sqlite`'s `last_seen_dbv2_library` holds the size and MD5 of each file it last exported or imported (`database V2`, each crate and smart crate, and `neworder.pref`). On opening, a file that differs makes it import `database V2` and the crates again (its log: "DJ library status is now IMPORT_REQUIRED", then "Sync: Updated <n> assets ... Added/Updated <n> container entries"), and `dbv2_status`'s import revision goes up. Its `autosync_disabled` is 0: a setting may turn this off.
  - **Its own changes:** a track's grouping set in Serato 4, and the track added to crates, were exported to `database V2` and the crates as before.
  - ➖ **Action:** none: serato-tools' changes reach Serato 4, as long as it's closed when they're made, which `save()` already makes sure of.
  - ➖ **Action:** none: Serato 4's Library settings have no option to turn off the import, so `autosync_disabled` isn't something a user sets there.
- **Changes made while it's open:** with Serato 4 open and settled, serato-tools set a track's grouping in `database V2` (inside `allow_serato_running()`). Serato 4 didn't show it, even after switching crates. A grouping then set in Serato 4, on another track, made it export `database V2` from the SQLite library seconds later, while still open, which wrote over serato-tools' change (back to the old grouping, in both). Each later edit exported again ("Dbv2: Exporting DBv2 library", once per edit), and `dbv2_status`'s export revision went up with each.
  - ➖ **Action:** none for saving: `save()` already writes nothing while Serato is open, and a change made then is lost, as in Serato 3.
  - ✅ **Action:** reworded what serato-tools says about it (the `SeratoRunningWarning` and `SeratoRunningError` messages, the docstrings, and `CLAUDE.md`; the README already didn't say when): Serato 4 writes the library over a change a few seconds after its next edit, while still open, not when it closes. They now say which, by the open Serato's version, found through the new `get_installed_seratos()` (`utils/serato_install.py`), or both when it can't tell.
  - ⏸️ **Action:** check finding the installs and the open one's version on macOS, which only the tests have: [#364](https://github.com/bvandrc/serato-tools/issues/364).
- **Tracks added in Serato 4:** the same fields as the old version's tracks, but without `sbav`, a 2-byte number every Serato 3 track has (0 or 513), and which Serato 4 kept on them. Perhaps the analysis version: the SQLite library has a `batch_analysis_version` for each track.
  - ➖ **Action:** none: serato-tools doesn't read `sbav`.
  - ✅ **Action:** listed `sbav` in `Fields`' comment of unnamed fields, with its guessed meaning.
- **Streaming tracks:** Serato 4 can add streaming tracks (Spotify, Beatport, Beatsource, TIDAL, ...) to crates, and keeps their cues, loops, and beatgrid with no file ([serato_release_notes.md](serato_release_notes.md)'s 4.0.0, 4.0.4, and 4.0.5).
  - 🔲 **Action:** add some to a crate, set a cue, and find where Serato 4 keeps them: `database V2` and the crate file (and how their paths look), the SQLite library only, or both. Then check that serato-tools' crate, database, and USB export code doesn't break on them, or treat them as missing files.
- **Rating:** new in Serato 4 ([serato_release_notes.md](serato_release_notes.md)'s 4.0.0), with a Rating column. Serato 4 keeps it in two places, and not in `database V2`, which has no field for it:
  - the MP3's `POPM` frame, with email `Serato` and count 0;
  - the SQLite library's `asset.rating` column, which is NULL for a track never rated.

  | Stars | `POPM` rating | `asset.rating` |
  | --- | --- | --- |
  | cleared | 0 (the frame is kept) | 0.0 |
  | 1 | 1 | 0.2 |
  | 2 | 64 | 0.4 |
  | 3 | 128 | 0.6 |
  | 4 | 196 | 0.8 |
  | 5 | 255 | 1.0 |

  - **Reading other values:** Serato 4 reads a file's `POPM` when the track is added, and when it's loaded, as it does the other tags, but not before. It reads its own 5 values as the table says, and any other as rating / 255 (100 as 0.392), shown as the nearest star count (`asset.rating` × 5, rounded):

    | `POPM` rating | `asset.rating` | Stars shown |
    | --- | --- | --- |
    | 30 | 0.118 | 1 |
    | 100 | 0.392 | 2 |
    | 160 | 0.627 | 3 |
    | 230 | 0.902 | 5 |

    It leaves the file's value as it is.
  - **Another email:** a `POPM` with Windows' email (`Windows Media Player 9 Series`) is read too: 196 showed 4 stars, as 0.8.
    - ⏸️ **Action:** `TrackRating` reads only Serato's own frame. Which wins when a file has both, and whether Serato reads other apps' ratings: [#367](https://github.com/bvandrc/serato-tools/issues/367).
  - ✅ **Action:** `TrackRating` (`track_rating.py`), a tag class of its own since `POPM` isn't a text frame, reads the rating as Serato shows it and sets it, writing Serato's own 5 values. `Track.rating` parses it with the other tags. `SqliteLibrary` reads Serato 4's (`SqliteTrack.Fields.RATING`).
  - **Set in SQLite:** a track's rating and emoji set in `root.sqlite` with Serato closed, with the track's and database's `revision` raised, showed in Serato 4 at once, without loading the track, and it synced them into `master.sqlite`.
  - ⏸️ **Action:** with no `database V2` field, Serato 4 shows a rating set in the file only once the track is loaded. Writing `root.sqlite` too, as above, would show it at once: [#369](https://github.com/bvandrc/serato-tools/issues/369), with the `feat/serato-v4-rating-sqlite` branch's start on it.
  - ⏸️ **Action:** find where Serato 4 keeps the rating and emoji in each other file type, since only an MP3 was tested: noted on [#69](https://github.com/bvandrc/serato-tools/issues/69), which adds support for them.
- **Rating emoji:** a track's rating can be shown with an emoji other than a star, chosen per track. Setting 😀 on a 3-star track wrote:
  - a `TXXX:Serato Rating Emoji` frame in the MP3, holding the emoji as UTF-8 text, and kept `POPM` as it was;
  - the emoji to the SQLite library's `asset.emoji` column, which is empty for a track never given one;
  - nothing to `database V2` or the crates, which weren't exported.

  Choosing the star again writes `★` to both, rather than removing the frame. A `TXXX:Serato Rating Emoji` set by another tool is read on adding the track and on loading it, as the rating is: 🔥 showed as 3 fire emojis.
  - ✅ **Action:** `TrackRating` reads and sets it too (`get_emoji` / `set_emoji`). `SqliteLibrary` reads Serato 4's (`SqliteTrack.Fields.RATING_EMOJI`).

## 5. Stems

- **Loading:** loading the stems test track changed neither it nor its stems file (`.1.2.serato-stems`). The Stems crate is byte for byte the old version's, but its line in `neworder.pref` was removed (step 2).
  - ➖ **Action:** none.
- **How Serato 4 knows a track has stems:** not by `bstm`, which it removed (step 2). Its Stems crate is a smart crate in the SQLite library, whose rule is a track's `stems_analyze_state` of at least 1.
  - **A track with no stems file:** a track with stems, whose stems file was moved away with Serato closed, still showed as having stems and stayed in the Stems crate, since its `stems_analyze_state` didn't change. Loading it, Serato analyzed its stems again and wrote a new stems file, as Serato 3 did. Left unloaded with Serato open for several minutes, another such track wasn't analyzed until it was loaded.
  - **A new track with a stems file:** a track added to the library with a stems file beside it, named for it, showed as having stems and was added to the Stems crate at once. Loading it used that stems file, without analyzing.
  - So, as in Serato 3, Serato 4 finds a track's stems by the stems file's name alone, looking for it when the track is added and when it's loaded. `stems_analyze_state` only records what it found, for the stems indicator and the Stems crate: every track with stems had 522, and every other 0.
  - **The Stems crate:** still exported to the same file, `Subcrates/Serato Stems/Stems.crate`, with the new tracks added.
  - ➖ **Action:** none: `Library` finds stems files by name, and keeps the Stems crate's paths in step with the track's, as before. `SqliteTrack.Fields.STEMS_ANALYZE_STATE` reads the state.
- **New stems:** made in Serato 4 for a track without any, they're as Serato 3's: the stems file is beside the track, named `<track name>.1.2.serato-stems`, and in the same format (its header unchanged), and the track was added to the Stems crate, in the SQLite library and the exported crate. `database V2` got no `bstm` for it.
  - ➖ **Action:** none.
- **Renaming and removing tracks:**
  - 🔲 **Action:** in step 7, re-run `check_stems_rename`. `Library`'s `rename_track_file` and `remove_track_files` update the Stems crate because Serato 3 added a path only it listed back to the database (#276). If Serato 4 doesn't, they needn't, though it's harmless.
- **USB export:**
  - 🔲 **Action:** in step 8, check the USB export of a Serato 4 library, whose `neworder.pref` has no Stems line and whose database has no `bstm`, so the drive's won't either: do Serato 4 and Serato 3 still show the drive's Stems crate and its tracks' stems? And does Serato 4's own export write the Stems crate and the stems files?
- **Docs:**
  - ✅ **Action:** [docs/stems.md](../docs/stems.md) says what Serato 4 goes by, and that Serato 3 kept `bstm`.

## 6. Other library files

- **New files:** compared with the v3 backup, no new pref files (the same `neworder.pref`, `collapsed.pref`, and window prefs). The only new files are step 2's:
  - **`_Serato_`:** `DBV2-legacy.zip`, from the first launch, and `Export Backups\`, which gets a zip of `database V2`, every crate and smart crate, and `neworder.pref` (not `collapsed.pref`) at each export. It keeps the last 10.
  - **`%LOCALAPPDATA%\Serato\Library`:** `master.sqlite` and `root.sqlite`, with `master.sqlite`'s `-wal` and `-shm` files, as SQLite keeps them in WAL mode, and `Backups\`, a zip of each database made with each export. It keeps only the latest of each, apart from `root.sqlite`'s from the first launch.
  - ➖ **Action:** none: serato-tools reads crates only from `Subcrates` and `SmartCrates`, the USB export copies only what it writes, and `SqliteLibrary` reads `master.sqlite` through SQLite, which reads its `-wal` file too.
- **Pref files while open:** with Serato 4 open and settled, a crate was moved in the sidebar and another, with subcrates, collapsed. Serato 4 saved both to the SQLite library at once, but exported nothing: a crate move doesn't start an export, as a track edit does (step 4).
  - **On close**, it exported `database V2`, the crates, and `neworder.pref`, with the move, plus an export backup.
  - ➖ **Action:** none: `neworder.pref` is written at each export, while open after a track edit and on close, as serato-tools' messages say.
- **`collapsed.pref`:** Serato 4 no longer writes it, while open or on close: it's still byte for byte the v3 backup's. It keeps whether a crate is collapsed in the SQLite library instead (`container.expanded`, 0 for collapsed), which on first launch it took from `collapsed.pref`. `root.sqlite`'s `last_seen_dbv2_library` doesn't list `collapsed.pref`, as it does `neworder.pref`, so a change to it likely isn't imported.
  - **Reading it:** it doesn't read a change to it either: with Serato closed, serato-tools collapsed one expanded crate and expanded one collapsed crate in `collapsed.pref`, and on opening, Serato 4 showed both as before. Nor when a changed `neworder.pref` made it import the library (step 7).
  - ✅ **Action:** `CollapsedCrates`' docstring and the README now say only Serato 3 reads and writes it.
  - ⏸️ **Action:** collapse and expand crates for Serato 4 through the SQLite library's `container.expanded`: [#365](https://github.com/bvandrc/serato-tools/issues/365).
  - 🔲 **Action:** in step 8, check whether Serato 4 reads a drive's `collapsed.pref`, which the USB export writes.

## 7. serato-tools' changes, in the new version

- **`check_cues_v1_shadow`:** a stale `Serato Markers_` still shadows `Serato Markers2`, as in Serato 3: Serato 4 showed its track color and hot cues, not the edits in `Serato Markers2`. With it deleted, it showed every edit. Loading and ejecting the tracks wrote neither tag ([results.md](results.md)).
  - ➖ **Action:** none: `TrackCuesV2.save()` deletes `Serato Markers_` by default (`delete_tags_v1`).
- **`check_pref_files`:** Serato 4 took the crate order serato-tools wrote, imported on opening, since `neworder.pref` had changed, and kept both files as written. It also showed the crate the check collapsed in `collapsed.pref` as collapsed, but that crate was already collapsed in its SQLite library: the check picks one `collapsed.pref` lists as expanded, which, as Serato 4 no longer writes it, is Serato 3's state.
  - **Reading `collapsed.pref` on an import:** with Serato closed, a crate expanded in Serato 4 was added to `collapsed.pref`, and another crate moved first in `neworder.pref`, which made Serato 4 import the library on opening (its log: "IMPORT_REQUIRED", then "Starting DBv2 import"). The crate moved first, but the other stayed expanded. A first try that moved a crate already first in Serato 4 didn't import at all: `neworder.pref` matched what it last exported.
  - ✅ **Action:** `check_pref_files` doesn't check collapsed crates when Serato 4 is installed.
- **`check_cues_v2_size`:** Serato 4 writes `Serato Markers2`'s payload as plain base64, with its `=` padding and no null byte after the payload, where Serato 3 base64-encoded the payload and a null byte, then dropped the padding and the last character before it. So none of its tags matched `TrackCuesV2`'s, though every one parsed. Its sizes follow Serato 3's rules: at least 470 bytes, growing in 512-byte steps to keep 2 null bytes after the content, and never shrinking. A tag that `TrackCuesV2` grows to 982 bytes (469 bytes of content) Serato 4 kept at 470, since its form came to 468 ([results.md](results.md)).
  - ➖ **Action:** none: `TrackCuesV2` keeps writing Serato 3's form, which Serato 4 reads (each of this check's tracks, and step 3's), where Serato 3 reading Serato 4's is untested. The tag's version didn't change, so it can't write each Serato's own form.
  - ✅ **Action:** Serato 4 tags of each length (0, 1, and 2 `=` of padding) are fixtures (`track_cues_v2_serato_4_padding_*.bin`), which `TrackCuesV2` is tested to parse.
  - 🔲 **Action:** in step 9, check that Serato 3 reads Serato 4's form, for a track edited in Serato 4 then played on Serato 3.
- **The checks' restore:** Serato 4's export rewrites `Subcrates/Serato Stems`, deleting the checks' backup of the Stems crate beside it, which made their restore raise. The smart crates' backups, in `SmartCrates`, were kept.
  - ✅ **Action:** the restore skips a backup that's gone, restoring the file from the copy it keeps in memory.

## 8. USB exports

_Not started._

## 9. Going back (optional)

_Not started._

## 10. Wrapping up

_Not started._
