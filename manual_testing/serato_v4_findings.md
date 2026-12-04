# Serato v4 findings

What Serato DJ 4 changes from 3, following [new_serato_version.md](new_serato_version.md). Each finding has an action: ➖ none, 🟥 must do (something breaks without it), 🔲 to do (optional, or not yet known to break anything), or ✅ done.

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
- **Backup:** `~/serato-backups/v3`, 1,315 files, with the library also copied by hand to `~\Documents\SER_BACKUP`, with Serato's own backup.
  - folders: `~/Music/_Serato_` and `%LOCALAPPDATA%\Serato`; no external drive had a `_Serato_`, and there's no `%APPDATA%\Serato`;
  - test tracks: 5 from 12,520, the first with every kind of tag but a flip and BPM lock, and the others missing one more each, with the never-analyzed copy and a stems track.

## 2. First launch

Serato 4 keeps its library in SQLite, and writes `database V2` and the crates from it. Its log says that on first launch it imported `database V2` into SQLite, finding duplicate tracks, and then exported it back to `_Serato_`, with the export status set to "Automatic", right after "unique crate columns" was unchecked (no track was loaded). It was checked again on the second launch.

- **Reading `database V2`:** does Serato 4 pick up changes made to `database V2` and the crates, as serato-tools makes them, or does it only export them?
  - 🟥 **Action:** find out in step 4, first. If it doesn't, serato-tools' library edits are lost at its next export, and serato-tools would have to write the SQLite library instead, or warn that it can't.
  - 🔲 **Action:** even if it does, decide whether serato-tools should change the SQLite library rather than `database V2` and the crates, since that's what Serato 4 keeps them in.
- **Prompts:** none: it didn't ask to convert or back up the library.
  - ➖ **Action:** none.
- **Install:** the same path and process name, `C:\Program Files\Serato\Serato DJ Pro\Serato DJ Pro.exe`, now 4.0.10.213, and `serato_is_running()` finds it. It also runs a new helper process, `serato_library_ipc_lock_tool.exe`, beside it, which `serato_is_running()` doesn't look for, but which exits with it.
  - ➖ **Action:** none: `serato_is_running()` needs no change.
- **Second launch:** no import, but it exported again, 30 seconds after opening, and nothing on closing.
  - ➖ **Action:** none, beyond reading `database V2`, above.
- **New files:**
  - `%LOCALAPPDATA%\Serato\Library\master.sqlite` and `root.sqlite`, the new library, each with 12,518 assets, 117 crates' metadata, smart crate rules, and, in `master.sqlite`, the history (948 sessions). `root.sqlite` has `last_seen_dbv2_library` and `dbv2_status` tables, so it may track changes made to `database V2`.
  - `%LOCALAPPDATA%\Serato\Library\Backups\`, a zip of each.
  - `_Serato_\DBV2-legacy.zip` and `_Serato_\Export Backups\backup-<time>.zip`: each the old `database V2` and crates, as they were.
  - 🔲 **Action:** parse the SQLite library (its tracks, crates, smart crate rules, and history), whichever library serato-tools writes, to read what only it holds, such as rating.
- **`database V2`:** same version (`2.0/Serato Scratch LIVE Database`), and it still parses and round-trips byte for byte. Every track was rewritten, in the same order:
  - `bstm` (has stems) was removed from every track;
    - ✅ **Action:** noted in `Fields` that Serato 4 no longer writes `HAS_STEMS`. Nothing in serato-tools reads it.
    - 🔲 **Action:** find out how Serato 4 knows a track has stems, now that it doesn't keep `bstm` (see step 5).
  - `utpc` (play count) was added to every track that didn't have it (9,317), and now follows `ufsb`;
    - ➖ **Action:** none: `PLAY_COUNT` is already named.
  - the 2 tracks that were listed twice, under paths differing only in case, now are once, keeping the entry added later (later `tadd`), whatever the file's own case (#174);
    - ✅ **Action:** commented on #174.
- **Crates:** the 2 crates whose `osrt` (sorting) held only `brev` (reverse), with no column (`tvcn`), lost it, and were still without it after "unique crate columns" was checked again. The other 45, each with a column, kept theirs. Otherwise unchanged, and they still parse and round-trip byte for byte.
  - ➖ **Action:** none: serato-tools reads `osrt` either way.
- **`neworder.pref`:** the Stems crate's line was removed. Serato never went by it, always showing the Stems crate above the others.
  - ✅ **Action:** `CrateOrder`'s docstring now says Serato 3 lists the Stems crate and Serato 4 leaves it out.
- **Settings:** the license files and `user_tokens.json` changed, and the QML cache, as expected.
  - ➖ **Action:** none.

## 3. Track tags

The library's own test tracks were loaded rather than copies of them, and compared with the backup's copies.

- **Loading alone:** changed nothing: each track and the stems file are byte for byte the backup's copy.
- **Editing** a copy of the first track (a hot cue moved, one recolored and named, a saved loop added, the track color changed, the beatgrid nudged, and the comment edited), still ID3v2.4, and the same file size:
  - **`Serato Markers2`:** the same version and size (470 bytes), and every entry parses, with no new entry kinds. But serato-tools' rewrite of it isn't byte for byte: Serato 4 dropped the whole last base64 group, which held only the null byte ending the content, where Serato 3 kept one character of it (`...AAEA` where serato-tools writes `...AAEAA`). Seen once, where the content plus its null byte came to 1 more than a multiple of 3; Serato 3's fixtures of that length keep the character.
    - 🔲 **Action:** get Serato 4 tags of each length (content plus null byte 0, 1, and 2 more than a multiple of 3) as fixtures, then decide whether to write Serato 4's form. Parsing already reads both. The tag's version didn't change, so serato-tools can't write each Serato version's form: check that Serato 3 reads Serato 4's.
  - **`Serato Markers_`:** written, 318 bytes, version `02 05`, where the track had none.
    - 🔲 **Action:** in step 7, re-run `check_cues_v1_shadow`: if a stale `Serato Markers_` still shadows `Serato Markers2` in Serato 4, keep `delete_tags_v1`, since Serato 4 writes one on every edit. Also find out whether Serato 3 wrote one on an edit too.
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

_Not started._

- **Streaming tracks:** Serato 4 can add streaming tracks (Spotify, Beatport, Beatsource, TIDAL, ...) to crates, and keeps their cues, loops, and beatgrid with no file ([serato_release_notes.md](serato_release_notes.md)'s 4.0.0, 4.0.4, and 4.0.5).
  - 🔲 **Action:** add some to a crate, set a cue, and find where Serato 4 keeps them: `database V2` and the crate file (and how their paths look), the SQLite library only, or both. Then check that serato-tools' crate, database, and USB export code doesn't break on them, or treat them as missing files.

## 5. Stems

- **Loading:** loading the stems test track (People Under The Stairs - Acid Raindrops) changed neither it nor its stems file (`.1.2.serato-stems`). The Stems crate is byte for byte the old version's, but its line in `neworder.pref` was removed (step 2).
  - ➖ **Action:** none.
- **How Serato 4 knows a track has stems:** not by `bstm`, which it removed (step 2).
  - 🔲 **Action:** find out whether it's by the stems file beside it, by the Stems crate, or both. Serato 3 found them by the file's name alone, and added a loaded track with stems to the crate ([results.md](results.md)'s `check_stems_rename`). Remove each in turn from the stems test track (in a copy of the library) and see whether Serato 4 still shows its stems.
- **New stems:**
  - 🔲 **Action:** make stems in Serato 4 for a track without any, and see whether the stems file's version (`.1.2`), name, folder, or format changed, and whether it's added to the Stems crate.
- **Renaming and removing tracks:**
  - 🔲 **Action:** in step 7, re-run `check_stems_rename`. `Library`'s `rename_track_file` and `remove_track_files` update the Stems crate because Serato 3 added a path only it listed back to the database (#276). If Serato 4 doesn't, they needn't, though it's harmless.
- **USB export:**
  - 🔲 **Action:** in step 8, check the USB export of a Serato 4 library, whose `neworder.pref` has no Stems line and whose database has no `bstm`, so the drive's won't either: do Serato 4 and Serato 3 still show the drive's Stems crate and its tracks' stems? And does Serato 4's own export write the Stems crate and the stems files?
- **Docs:**
  - 🔲 **Action:** update [docs/stems.md](../docs/stems.md), which says `bstm` marks a track as having stems, with what Serato 4 goes by.

## 6. Other library files

_Not started._

## 7. serato-tools' changes, in the new version

_Not started._

## 8. USB exports

_Not started._

## 9. Going back (optional)

_Not started._

## 10. Wrapping up

_Not started._
