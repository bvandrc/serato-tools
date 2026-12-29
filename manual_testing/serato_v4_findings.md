# Serato v4 findings

What Serato DJ 4 changes from 3, following [the template](serato_vNEW_findings.md). Each step's checklist says what to do and look for, including the manual checks (see [README.md](README.md)) that belong to it, whose results also go in [results.md](results.md). Each finding has an action: ➖ none, 🟥 must do (something breaks without it), 🔲 to do (optional, or not yet known to break anything), ⏸️ not planned here (left to its linked issue), or ✅ done.

Serato may still write files after its window closes, so after closing it, wait until its processes (and any helper process beside it) have exited and its log in `_Serato_/Logs` has ended before reading what it wrote, and run serato-tools' changes only then too.

| | Old | New |
| --- | --- | --- |
| Serato DJ | Pro 3.3.5 | Pro 4.0.10 |
| OS | Windows 11 Pro (build 26300) | |
| serato-tools | 7.1.0 | |

## 1. Before upgrading

The new version's installer or first launch may change the library, so do all of this first, on the old version.

### Checklist

- [x] **Release notes:** add the new version's to [serato_release_notes.md](serato_release_notes.md), and list the new features that may need new data (cue kinds, crate options, analysis), to look for later.
- [x] **Baseline:** record the Serato version, OS, install path, and process name above.
- [x] **Manual checks:** make sure every check's result in [results.md](results.md) is up to date on the old version, to compare the new one's with.
- [x] **Every tag on one track:** make sure some MP3 in your library has hot cues, saved loops, a flip, BPM lock, a track color, an edited beatgrid, analysis, a comment, and a key, adding any that none has in Serato, where you can (a flip needs Serato's Flip expansion).
- [x] **Backup:** run `python -m manual_testing.backup_serato v<old major>`, which closes Serato and copies into `~/serato-backups/v<old major>/`:
  - `~/Music/_Serato_`;
  - each external drive's `_Serato_`;
  - Serato's settings folders: `%LOCALAPPDATA%\Serato` and `%APPDATA%\Serato` on Windows, `~/Library/Application Support/Serato` on macOS;
  - test tracks:
    - the 5 MP3s with the most kinds of tag;
    - a copy of the first without Serato's tags, as if never analyzed;
    - a track with stems, beside its stems files;
    - `sources.json`, each copy's original path in the library;
  - `snapshot.json`: every file's size and hash.

  Serato looks for `_Serato_` only in the music folder and at a drive's root, so it won't find the copies there, and they keep the name `_Serato_`, which serato-tools uses to find a library's track paths. The script says which tags each MP3 is missing, if any. Restoring this backup, with the new version's own library moved aside, has it convert the library again, as on its first launch.

### Findings

- **Baseline:**
  - install path: `C:\Program Files\Serato\Serato DJ Pro\Serato DJ Pro.exe`;
  - process name: `Serato DJ Pro.exe`;
  - manual checks: [results.md](results.md)'s, all on 3.3.5, taken to hold for 7.x though most ran on 6.x.
- **Every tag on one track:** every kind but a flip, which can't be added here, and BPM lock, which isn't needed.
- **Backup:** `~/serato-backups/v3`, with the library also copied by hand, and Serato's own backup.
  - folders: `~/Music/_Serato_` and `%LOCALAPPDATA%\Serato`; no external drive had a `_Serato_`, and there's no `%APPDATA%\Serato`;
  - test tracks: 5 from the library, the first with every kind of tag but a flip and BPM lock, and the others missing one more each, with the never-analyzed copy and a stems track.

## 2. First launch

### Checklist

- [x] **First open:** install the new version, open it, do nothing, and close it, to separate what it changes on opening an old library from what it changes on use. Change no settings either: a setting changed then can't be told apart from the upgrade.
- [x] **Prompts:** did it ask to convert the library, or back it up?
- [x] **Files:** which changed, appeared, or disappeared, compared with the snapshot, in the library and the settings folders? For each changed library file, does it still parse, and which fields changed?
- [x] **Where it keeps the library:** somewhere new, such as a database in the settings folders? If so, does it still read `database V2` and the crates, or only write them? Its log, in `_Serato_/Logs`, says what it did on opening and when it wrote the library.
- [x] **Install:** is its install path or process name different? Does `serato_is_running()` find it? Does it run any other process beside it, and does that one exit with it?
- [x] **Second launch:** open it once more: does it change anything again?

### Findings

Serato 4 keeps its library in SQLite, and writes `database V2` and the crates from it. Its log says that on first launch it imported `database V2` into SQLite, finding duplicate tracks, and then exported it back to `_Serato_`, with the export status set to "Automatic", right after "unique crate columns" was unchecked (no track was loaded). It was checked again on the second launch.

- **Reading `database V2`:** Serato 4 picks up changes made to `database V2` and the crates, as serato-tools makes them (step 4).
  - ✅ **Action:** found out in step 4.
  - ⏸️ **Action:** decide whether serato-tools should change the SQLite library rather than `database V2` and the crates, since that's what Serato 4 keeps them in: [#369](https://github.com/bvandrc/serato-tools/issues/369). Not needed for now: serato-tools writes `database V2` and the crates, which Serato 4 imports when they've changed. Before deciding, with Serato closed (`check_sqlite_precedence`, with #369's work):
    - ⏸️ **Action:** change a track's value both in `database V2` and in `root.sqlite` (raising its revision), differently, and see which Serato 4 shows on opening: the `database V2` import's or the SQLite library's.
    - ⏸️ **Action:** change a value `database V2` also holds (such as the grouping) only in `root.sqlite`, and see whether Serato 4 shows it, and exports it to `database V2`.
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
  - the tracks that were listed twice, under paths differing only in case, now are once, keeping the entry added later (later `tadd`), whatever the file's own case ([#174](https://github.com/bvandrc/serato-tools/issues/174));
    - ✅ **Action:** commented on [#174](https://github.com/bvandrc/serato-tools/issues/174).
- **Crates:** the crates whose `osrt` (sorting) held only `brev` (reverse), with no column (`tvcn`), lost it, and were still without it after "unique crate columns" was checked again. The others, each with a column, kept theirs. Otherwise unchanged, and they still parse and round-trip byte for byte.
  - ➖ **Action:** none: serato-tools reads `osrt` either way.
- **`neworder.pref`:** the Stems crate's line was removed. Serato never went by it, always showing the Stems crate above the others.
  - ✅ **Action:** `CrateOrder`'s docstring now says Serato 3 lists the Stems crate and Serato 4 leaves it out.
- **Settings:** the license files and `user_tokens.json` changed, and the QML cache, as expected.
  - ➖ **Action:** none.

## 3. Track tags

Never load a track from the backup, whose copies are the old version's tags to compare with.

### Checklist

- [x] **Loading:** load each test track's original in your library (listed in `sources.json`), eject them, close Serato, and compare each with the backup's copy. Did loading alone change a tag?
- [x] **Editing:** copy the first test track out of the backup, such as to `~/serato-test-tracks`, add it to Serato, edit each kind of tag (a hot cue's position, color, and name, a saved loop, the track color, the beatgrid, and the comment), close Serato, and compare it with the backup's copy.
  - [x] Does each tag still parse and round-trip byte for byte, at the same version? Does every field parse to exactly the same value as in the backup's copy? For any that doesn't, which bytes differ?
  - [x] Are there new GEOB tags or `Serato Markers2` entry kinds? Is `Serato Markers_` still written?
  - [x] Did the ID3 version, text frames (and their encoding), comment frames, gain frame, or color palettes change?
- [x] **Analyzing:** turn on every option in Serato's analysis settings (such as "analyze beatgrid"), since a track already analyzed isn't analyzed again on load. Then copy `never analyzed.mp3` there too, load it, let Serato analyze it, close Serato, and compare it with the first test track's backup copy, which is the same audio. Does it match the old version's beatgrid, autotags, overview, and key? Which tags does it write on analyzing, and which only on an edit?
- [x] **`check_cues_v2_size` manual script:** the size it writes `Serato Markers2` at. Keep its tags as fixtures if they differ from `TrackCuesV2`'s (the check deletes its tracks at the end, so copy them while it runs).
- [x] **`check_cues_v1_shadow` manual script:** whether a stale `Serato Markers_` still shadows `Serato Markers2`, so whether `delete_tags_v1` is still needed.
- [x] **`check_tag_edits` manual script:** whether the new version shows each tag serato-tools writes (cues, loops, the track color, BPM lock, the beatgrid, autotags, gain, text frames, and the comment, in Latin-1 and not), once the track is loaded, and keeps it as written. Add any tag new in this version to the check first.

### Findings

The library's own test tracks were loaded rather than copies of them, and compared with the backup's copies.

- **Loading alone:** changed nothing: each track and the stems file are byte for byte the backup's copy.
- **Editing** a copy of the first track (a hot cue moved, one recolored and named, a saved loop added, the track color changed, the beatgrid nudged, and the comment edited), still ID3v2.4, and the same file size:
  - **`Serato Markers2`:** the same version and size (470 bytes), and every entry parses, with no new entry kinds. But serato-tools' rewrite of it isn't byte for byte: Serato 4 dropped the whole last base64 group, which held only the null byte ending the content, where Serato 3 kept one character of it (`...AAEA` where serato-tools writes `...AAEAA`). Seen once, where the content plus its null byte came to 1 more than a multiple of 3; Serato 3's fixtures of that length keep the character. `check_cues_v2_size` found why (below): Serato 4 writes the payload's plain base64, without the null byte, keeping its `=` padding.
    - ✅ **Action:** got Serato 4 tags of each length through `check_cues_v2_size`, and decided to keep writing Serato 3's form (below).
  - **`Serato Markers_`:** written, 318 bytes, version `02 05`, where the track had none.
    - ✅ **Action:** ran `check_cues_v1_shadow` (below): a stale `Serato Markers_` still shadows `Serato Markers2` in Serato 4, so `delete_tags_v1` stays.
    - ⏸️ **Action:** find out whether Serato 3 wrote a `Serato Markers_` on an edit too ([#381](https://github.com/bvandrc/serato-tools/issues/381)). Low risk: it only compares the two, and `delete_tags_v1` stays whatever the answer.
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
      - ✅ **Action:** checked with `check_tag_edits` (below): Serato 4 shows the comment serato-tools writes, in Latin-1 or UTF-16.
      - ➖ **Action:** none: `TrackTextFrames` keeps writing it as it does, which Serato 4 shows and keeps. Reading already works: `TrackTextFrames` gets Serato 4's new comment, which it wrote before the stale `ID3v1 Comment`.
- **Analyzing** a copy of `never analyzed.mp3`, imported with "analyze on import" and "analyze beatgrid" on:
  - `Serato Autotags`, `RVA2:SeratoGain`, and `TKEY` are byte for byte the old version's, and it added `TBPM` (UTF-8 `70.000000`) and `TLEN`;
  - `Serato BeatGrid`: one marker at 70 BPM, which parses, where the old version's copy has the grid edited by hand;
  - `Serato Overview` differs from the old version's copy, though an earlier analysis, without the beatgrid, matched it byte for byte;
  - no `Serato Markers2` (`TrackCuesV2` reads the track as having no cues), `Serato Markers_`, or `Serato Analysis`, which the old version's copy has, though perhaps only from its edits;
  - ➖ **Action:** none: serato-tools reads all of it.
- **Analyzing settings:** with "analyze beatgrid" off, Serato 4 wrote no `Serato BeatGrid`, and an analyzed track isn't analyzed again on load, even after turning it on. A copy of an analyzed track, with its `Serato Analysis Flags`, imported with it on, got an empty `Serato BeatGrid` (no markers), with `Serato Markers2` holding only the track color and BPM lock, and a `Serato Markers_`.
  - ➖ **Action:** none: serato-tools reads an empty beatgrid as no beatgrid (`NoBeatgridError`), as before.
- **`check_cues_v2_size`:** Serato 4 writes `Serato Markers2`'s payload as plain base64, with its `=` padding and no null byte after the payload, where Serato 3 base64-encoded the payload and a null byte, then dropped the padding and the last character before it. So none of its tags matched `TrackCuesV2`'s, though every one parsed. Its sizes follow Serato 3's rules: at least 470 bytes, growing in 512-byte steps to keep 2 null bytes after the content, and never shrinking. A tag that `TrackCuesV2` grows to 982 bytes (469 bytes of content) Serato 4 kept at 470, since its form came to 468 ([results.md](results.md)).
  - ➖ **Action:** none: `TrackCuesV2` keeps writing Serato 3's form, which Serato 4 reads (each of this check's tracks, and the edited track's), where Serato 3 reading Serato 4's is untested. The tag's version didn't change, so it can't write each Serato's own form.
  - ✅ **Action:** Serato 4 tags of each length (0, 1, and 2 `=` of padding) are fixtures (`track_cues_v2_serato_4_padding_*.bin`), which `TrackCuesV2` is tested to parse.
  - ⏸️ **Action:** check that Serato 3 reads Serato 4's form, for a track edited in Serato 4 then played on Serato 3 ([#381](https://github.com/bvandrc/serato-tools/issues/381)). Low risk: it's what Serato 3 makes of Serato 4's own writes, and serato-tools writes Serato 3's form, which both read.
- **`check_cues_v1_shadow`:** a stale `Serato Markers_` still shadows `Serato Markers2`, as in Serato 3: Serato 4 showed its track color and hot cues, not the edits in `Serato Markers2`. With it deleted, it showed every edit serato-tools made (a hot cue moved, recolored, and deleted, and the track color changed). Loading and ejecting the tracks wrote neither tag ([results.md](results.md)).
  - ➖ **Action:** none: `TrackCuesV2.save()` deletes `Serato Markers_` by default (`delete_tags_v1`).
- **`check_tag_edits`:** Serato 4 showed every edit serato-tools made with it closed, once each track was loaded, apart from `Serato Autotags`' BPM:
  - the cues: a hot cue moved, renamed, and recolored, one deleted, a saved loop added, the track color, and BPM lock;
  - the beatgrid `analyze_and_write` found;
  - the gain;
  - every text frame serato-tools sets, written as UTF-8, and the comment in Latin-1 and in UTF-16;
  - **`Serato Autotags`' BPM:** Serato 4 showed the `TBPM` text frame's BPM, not the one in `Serato Autotags`.
    - ✅ **Action:** `TrackAutotags`' docstring says so, pointing at `TrackTextFrames.Fields.BPM`, as does the README's `Track` example, which set `Serato Autotags`' BPM. What Serato uses that BPM for is now in `docs/mysteries.md`.

  Serato 4 kept every frame as serato-tools wrote it, `Serato Markers2` in Serato 3's form included. It wrote back only to the two tracks it counted as played, adding a play count and a `TLEN`.
  - ➖ **Action:** none.
- **The checks' restore:** Serato 4's export rewrites `Subcrates/Serato Stems`, deleting the checks' backup of the Stems crate beside it, which made their restore raise. The smart crates' backups, in `SmartCrates`, were kept.
  - ✅ **Action:** the restore skips a backup that's gone, restoring the file from the copy it keeps in memory.

## 4. Database and crates

For the database, crates, and smart crates (bypass the version check in a scratch script, never in the package).

### Checklist

- [x] **Version:** did `vrsn` change? Does each file parse and round-trip byte for byte?
- [x] **Fields:** are there new or dropped fields, or new smart crate rules? Does each new field's type follow its name's first letter?
- [x] **Rewrites:** were all entries rewritten, or only the ones used? How does a track added in the new version look?
- [x] **Names:** are subcrate names, the Stems crate, and crate folders the same?
- [x] **Changes serato-tools makes:** with the new version closed, change a track's field in the database, add a track to a crate, and make a new crate, through serato-tools, each on a track the new version hasn't been used to change. Does the new version show each when opened? Once it has exited, are the files still as serato-tools wrote them?
- [x] **Changes made while it's open:** made by serato-tools (inside `allow_serato_running()`), does the new version show them, and when does it write over them? serato-tools' messages say when Serato saves.
- [x] **`check_library_changes` manual script:** whether the new version shows the changes `Library` makes with it closed (`set_db_track_tags` with each kind of value, `rename_track_file`, and `remove_track_files`, keeping and deleting the file), with no track left missing or listed twice, and keeps them in the database and crate it saves.
- [x] **`check_path_spellings` manual script:** what it does with a track listed under more than one spelling of its path.

### Findings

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
- **`check_library_changes`:** with Serato 4 closed, `Library` set every value `set_db_track_tags` takes on a track, renamed another with `rename_track_file`, and removed two with `remove_track_files`, keeping one's file and deleting the other's. Serato 4 showed each:
  - every value, in the track's row before it was loaded, and once it was;
  - the renamed track once in the library and the crate, under its new name, and it played;
  - both removed tracks gone from the library and the crate.

  The database and crate it saved kept every change.
  - ➖ **Action:** none.
- **Tracks Serato 4 adds from a crate made elsewhere:** a crate that serato-tools made, listing tracks the library didn't have, was imported on opening, adding them to the SQLite library. But Serato 4 didn't export `database V2` afterwards, since it exports only after a change made in it, so the tracks stayed out of `database V2`, where `Library`'s methods look for them: `set_db_track_tags` set only the file's tags, warning that the track isn't in the database. At the next import, after the crate changed, Serato 4 rebuilt its library from `database V2` and the crates: the tracks the crate still listed were added again, without the values Serato had read from them until loaded, and the others were dropped. Serato 3 wrote every track to `database V2` when it closed.
  - ✅ **Action:** `add_tracks` and `add_tracks_from_dir` say so.
  - ⏸️ **Action:** have serato-tools add the tracks to `database V2` too: [#389](https://github.com/bvandrc/serato-tools/issues/389).
- **`check_path_spellings`:** Serato 4 still keeps a path in the other Unicode normalization as its own track, but now merges paths that differ only in case:
  - **The same path twice, and in another case:** listed once, under the entry listed last, in lower case, in the database and the crate Serato saved. Serato 3 kept the other case as its own track. The same as `database V2`'s import on first launch (step 2, [#174](https://github.com/bvandrc/serato-tools/issues/174)).
  - **Accents in the other form (NFC or NFD) from the file's:** kept as its own track, with its title and artist, and not missing, where Serato 3 showed it as missing, losing its artist and title.
  - **A file Serato adds itself:** stored as it's named (NFD), as before.
  - ✅ **Action:** `CLAUDE.md` says how each version treats them.
  - ➖ **Action:** none in the code: serato-tools already matches paths ignoring case and normalization, as Serato 4 now does for case.
- **Streaming tracks:** Serato 4 can add streaming tracks (Spotify, Beatport, Beatsource, TIDAL, ...) to crates, and keeps their cues, loops, and beatgrid with no file ([serato_release_notes.md](serato_release_notes.md)'s 4.0.0, 4.0.4, and 4.0.5).
  - **Where:** only in the SQLite library. Four Spotify tracks added to a crate, one with hot cues set, were in `master.sqlite` as `asset` rows with a `portable_id` of `streaming://spotify/<track id>` and a `third_party_type` of 7, on a location of their own. Serato 4 left them out of the crate file and `database V2` it exported, which list only the crate's local tracks, so serato-tools' database, crate, and USB export code never sees them. Both still loaded and saved back byte for byte.
  - **`SqliteLibrary`** reads them with the rest, but a streaming track's `abspath` joined the drive's root to its `streaming://` path, which is no file.
  - ✅ **Action:** `SqliteTrack.is_streaming` says whether a track is a streaming one, and its `abspath` raises for one.
  - ⏸️ **Action:** the rest, on Serato 3 too, which was never checked: [#386](https://github.com/bvandrc/serato-tools/issues/386).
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

### Checklist

- [x] **How it knows a track has stems:** by the stems file beside it, the Stems crate, the database (`bstm`), or more than one? Remove each in turn from a stems track (in a copy of the library), and add a new track with a stems file beside it.
- [x] **New stems:** make stems for a track without any: is the stems file's version (`.1.2.serato-stems`), name, folder, or format different? Is the track added to the Stems crate?
- [x] **`check_stems_rename` manual script:** whether it finds a track's stems after the track is renamed, and what it does with a track left in the Stems crate.

### Findings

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
  - **As in Serato 3** (`check_stems_rename`, see `results.md`): Serato finds a track's stems by name, and adds a path only the Stems crate lists back to the database ([#276](https://github.com/bvandrc/serato-tools/issues/276)). The difference: a track renamed without its stems is separated again on load only if the Stems crate lists its new path.
  - **The check** looked for each path in Serato's log with backslashes, where Serato 4 writes forward slashes: fixed.
  - ➖ **Action:** none: `rename_track_file` and `remove_track_files` still need to update the Stems crate, and a track renamed by `rename_track_file` used its stems file.
- **USB export:**
  - ✅ **Action:** checked in step 7: Serato 4 showed serato-tools' export, its crates and tracks, and its own export writes the same files. But none of the tracks had stems.
  - ⏸️ **Action:** check that Serato 4 shows a drive's Stems crate and its tracks' stems, and whether its own export writes them: [#390](https://github.com/bvandrc/serato-tools/issues/390). Low risk: Serato 4 finds a track's stems by its stems file's name when the track is added, and the export copies the stems files beside the tracks.
  - ⏸️ **Action:** check whether Serato 3 does too ([#381](https://github.com/bvandrc/serato-tools/issues/381)). Low risk: at worst, a drive exported from a Serato 4 library and played on Serato 3 doesn't show its Stems crate or stems indicators, with its tracks and crates the same.
- **Docs:**
  - ✅ **Action:** [docs/stems.md](../docs/stems.md) says what Serato 4 goes by, and that Serato 3 kept `bstm`.

## 6. Other library files

### Checklist

- [x] **Pref files:** are `neworder.pref` and `collapsed.pref` written the same way, and when? Are there new pref files?
- [x] **New files:** is there any other new file serato-tools should know about?
- [x] **`check_pref_files` manual script:** whether it takes the crate order and collapsed crates serato-tools writes, and keeps them as written.

### Findings

- **New files:** compared with the v3 backup, no new pref files (the same `neworder.pref`, `collapsed.pref`, and window prefs). The only new files are step 2's:
  - **`_Serato_`:** `DBV2-legacy.zip`, from the first launch, and `Export Backups\`, which gets a zip of `database V2`, every crate and smart crate, and `neworder.pref` (not `collapsed.pref`) at each export. It keeps the last 10.
  - **`%LOCALAPPDATA%\Serato\Library`:** `master.sqlite` and `root.sqlite`, with `master.sqlite`'s `-wal` and `-shm` files, as SQLite keeps them in WAL mode, and `Backups\`, a zip of each database made with each export. It keeps only the latest of each, apart from `root.sqlite`'s from the first launch.
  - ➖ **Action:** none: serato-tools reads crates only from `Subcrates` and `SmartCrates`, the USB export copies only what it writes, and `SqliteLibrary` reads `master.sqlite` through SQLite, which reads its `-wal` file too.
- **Pref files while open:** with Serato 4 open and settled, a crate was moved in the sidebar and another, with subcrates, collapsed. Serato 4 saved both to the SQLite library at once, but exported nothing: a crate move doesn't start an export, as a track edit does (step 4).
  - **On close**, it exported `database V2`, the crates, and `neworder.pref`, with the move, plus an export backup.
  - ➖ **Action:** none: `neworder.pref` is written at each export, while open after a track edit and on close, as serato-tools' messages say.
- **`collapsed.pref`:** Serato 4 no longer writes it, while open or on close: it's still byte for byte the v3 backup's. It keeps whether a crate is collapsed in the SQLite library instead (`container.expanded`, 0 for collapsed), which on first launch it took from `collapsed.pref`. `root.sqlite`'s `last_seen_dbv2_library` doesn't list `collapsed.pref`, as it does `neworder.pref`, so a change to it likely isn't imported.
  - **Reading it:** it doesn't read a change to it either: with Serato closed, serato-tools collapsed one expanded crate and expanded one collapsed crate in `collapsed.pref`, and on opening, Serato 4 showed both as before. Nor when a changed `neworder.pref` made it import the library (below).
  - ✅ **Action:** `CollapsedCrates`' docstring and the README now say only Serato 3 reads and writes it.
  - ⏸️ **Action:** collapse and expand crates for Serato 4 through the SQLite library's `container.expanded`: [#365](https://github.com/bvandrc/serato-tools/issues/365).
  - ✅ **Action:** checked in step 7: Serato 4 showed `check_usb_export`'s drive with its crates collapsed and expanded as its `collapsed.pref` said, so it reads a drive's on importing it.
- **`check_pref_files`:** Serato 4 took the crate order serato-tools wrote, imported on opening, since `neworder.pref` had changed, and kept both files as written. It also showed the crate the check collapsed in `collapsed.pref` as collapsed, but that crate was already collapsed in its SQLite library: the check picks one `collapsed.pref` lists as expanded, which, as Serato 4 no longer writes it, is Serato 3's state.
  - **Reading `collapsed.pref` on an import:** with Serato closed, a crate expanded in Serato 4 was added to `collapsed.pref`, and another crate moved first in `neworder.pref`, which made Serato 4 import the library on opening (its log: "IMPORT_REQUIRED", then "Starting DBv2 import"). The crate moved first, but the other stayed expanded. A first try that moved a crate already first in Serato 4 didn't import at all: `neworder.pref` matched what it last exported.
  - ✅ **Action:** `check_pref_files` doesn't check collapsed crates when Serato 4 is installed.

## 7. USB exports

### Checklist

- [x] **Serato's:** which files does it write on the drive, how are track paths stored, and are its files in the library's format? Clear the drive, then run the `check_serato_usb_export` manual script, which sets up the crates to export.
- [x] **`check_usb_export` manual script:** does serato-tools' export load in the new version?
- [x] **`check_usb_reexport` manual script:** does the new version show a second export over a drive it has opened, and nothing the first held that the second doesn't?
- [ ] **The old version:** does serato-tools' export of the new version's library still load on the old one?

### Findings

- **The old version:** not checked, since this investigation didn't reinstall Serato 3.
  - ⏸️ **Action:** check it ([#381](https://github.com/bvandrc/serato-tools/issues/381)). Low risk: the export writes `database V2` and the crates at the same version as before, so only what's missing from a Serato 4 library (the Stems line and `bstm`, in step 5) could show differently.
- **`check_usb_export`:** checked in Serato 4 on the same computer, since the check's tracks are only on the drive: every crate, its order, which were collapsed, and every track, the right file each, as on Serato 3 (`results.md`).
  - ➖ **Action:** none.
- **What Serato 4 writes to a drive:** once plugged in, it zipped the exported `database V2`, crates, and `neworder.pref` into `_Serato_/DBV2-legacy.zip`, and made the drive's location database, `_Serato_/Library/location.sqlite`, which the computer's `master.sqlite` lists in its `connection` table. Once tracks were loaded, it exported them back from that, the crates and `neworder.pref` unchanged, and `database V2` keeping every value.
  - **Exporting again** over a drive Serato 4 has opened (`check_usb_reexport`): Serato 4 showed only the new export, with a crate it left out gone, a renamed crate under its new name only, a track removed from a crate gone, and a retitled track under its new title. It rebuilt the drive's `location.sqlite` from the new `database V2` and crates, holding only their tracks and crates.
  - ➖ **Action:** none: the export can keep Serato 4's files on the drive.
  - ⏸️ **Action:** setting a rating in a drive's library would write its `location.sqlite`: [#369](https://github.com/bvandrc/serato-tools/issues/369).
- **Serato's own export** (`check_serato_usb_export`, a crate dragged onto a blank drive):
  - **Files:** `database V2`, the crate, and `neworder.pref` in `_Serato_`, at the versions serato-tools reads, with each track's fields as in the library's `database V2`. No `collapsed.pref`. Beside them, the drive's location database, `_Serato_/Library/location.sqlite`, with a backup zip in `_Serato_/Library/Backups/`. On closing, Serato copied `_Serato_` to `_Serato_Backup`, byte for byte.
  - **Tracks:** copied into one folder named for the crate (`serato-export/`), whatever folders they were in, with paths stored relative to the drive's root, as serato-tools' export stores them. Of two tracks with the same filename, it copied only the first, saying "Some items weren't moved or copied because items with same name exist in the destination", and left the other out of the drive's database and crate. serato-tools' export keeps both, putting the second in a subfolder.
  - ➖ **Action:** none: serato-tools' export writes the same files, in the same format, apart from `collapsed.pref`, which Serato 4 ignores (step 6), and keeps tracks that share a filename.

## 8. Going back (optional)

### Checklist

- [ ] **The old version:** does it still open a library the new one saved? If not, a library serato-tools writes in the new format won't open in the old version either, which the changelog should say.

### Findings

- **Not done,** since it needs Serato 3 reinstalled. It also has step 3's two questions about Serato 3 and `Serato Markers_` / `Serato Markers2`, and step 7's export to Serato 3.
  - ⏸️ **Action:** do it ([#381](https://github.com/bvandrc/serato-tools/issues/381)). Low risk: `database V2` and the crates are still at the version Serato 3 wrote, so serato-tools writes nothing Serato 3 wouldn't read, and what's left is what Serato 3 makes of Serato 4's own writes.

## 9. Wrapping up

### Checklist

- [x] **Both versions' files:** keep supporting the old version's: add what the new one adds, and where a bin file (database or crate) differs more, branch on its version (`vrsn`).
- [x] **Fixtures:** add the new files as fixtures with round-trip tests, then add their versions to `TESTED_VERSIONS` or `VERSION`.
- [x] **Docs:** update `docs/`, the README, `CLAUDE.md`, and `CHANGELOG.md`.
- [x] **This template:** add any step that would have found something sooner.

### Findings

- **Both versions' files:** `database V2`, the crates, and the pref files kept the version Serato 3 wrote, so serato-tools reads and writes them as before. Of the tags, only `Serato Markers2` changed, in its base64 form alone (step 3): `TrackCuesV2` reads both forms, and writes Serato 3's, which both read. Serato 4's SQLite library is new, and `SqliteLibrary` reads it.
  - ✅ **Action:** done in steps 2 and 3.
- **Fixtures:** Serato 4's `Serato Markers2` tags of each padding length (step 3), and its SQLite library's schema (step 2). No version was added to `TESTED_VERSIONS` or `VERSION`, as none changed.
  - ✅ **Action:** done in steps 2 and 3.
- **Docs:** `docs/serato_markers2.md` described only Serato 3's form. The README, `CLAUDE.md`, `CHANGELOG.md`, and `docs/stems.md` were updated in their steps.
  - ✅ **Action:** `docs/serato_markers2.md` describes Serato 4's form too.
- **This template:**
  - ✅ **Action:** step 4 asks about streaming tracks, which neither version's investigation had covered until step 4 here. Step 7 runs `check_serato_usb_export` and `check_usb_reexport`, added in step 7.
