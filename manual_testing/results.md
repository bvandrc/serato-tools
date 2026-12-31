# Manual check results

Each run of a manual check (see [README.md](README.md)): its date, Serato version and OS, and what it found.

## `check_cues_v2_size`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11, editing a cue's color:
- A 470-byte tag with 470 or 469 bytes of content: grown to 982 bytes. `TrackCuesV2` kept 469 at 470 bytes until [#298](https://github.com/bvandrc/serato-tools/pull/298).
- A 470-byte tag with 468, 466, 465, 464, or 460 bytes of content: kept at 470 bytes. So Serato keeps at least 2 null bytes after the content.
- A 982-byte tag whose content shrank to 494 bytes, by deleting a cue: kept at 982 bytes, as `TrackCuesV2` keeps it.

2026-12-01, on 6.0.3, Windows, editing a cue's color: `TrackCuesV2` matched every tag Serato rewrote. Content of 470 and 469 bytes in a 470-byte tag grown to 982 bytes, 468 and 464 kept at 470, and a 982-byte tag that lost a cue kept at 982.

2026-12-04, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11, editing a cue's color: the same size rules as above, but none of the tags Serato rewrote matched `TrackCuesV2`'s, since Serato 4 encodes the content its own way ([serato_markers2.md](../docs/serato_markers2.md)). Its form can be shorter, so content of 469 bytes stayed at 470, where `TrackCuesV2` grows it to 982.

## `check_cues_v1_shadow`

2026-12-03, on 7.0.0, Serato DJ Pro 3.3.5, Windows 11. A stale `Serato Markers_` still shadows `Serato Markers2` ([#290](https://github.com/bvandrc/serato-tools/issues/290)):
- **`Serato Markers_` kept, holding the cues and color from before a `Serato Markers2` edit:** Serato showed only `Serato Markers_`: the old track color in the library, hot cue 1 at its old position and color, and hot cue 2, which `Serato Markers2` had deleted.
- **`Serato Markers_` deleted,** as `TrackCuesV2.save()` does: Serato showed every edit.
- **Neither file was written** by loading and ejecting it without an edit: Serato didn't copy the stale cues into `Serato Markers2`, or write a `Serato Markers_` for the track without one.

2026-12-04, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11, with auto-sort cues off: the same as above.

## `check_tag_edits`

2026-12-29, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11. Serato showed every edit, once each track was loaded:
- **Cues:** hot cue 1 moved, renamed, and recolored, hot cue 6 deleted, a saved loop added, the track color, and BPM lock.
- **Beatgrid:** `analyze_and_write`'s grid, which roughly lined up with the beats.
- **Autotags and gain:** the gain, but not `Serato Autotags`' BPM: Serato showed the `TBPM` text frame's.
- **Text frames:** every one serato-tools sets, written as UTF-8, and the comment in Latin-1 (with `ID3v1 Comment`) and in UTF-16.
- **Written back:** every frame was kept as serato-tools wrote it. Serato wrote only to the two tracks it counted as played, adding a play count (`TXXX:SERATO_PLAYCOUNT`) and a `TLEN`.

## `check_analysis_flags`

2026-12-31, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11. Serato doesn't go by `TXXX:Serato Analysis Flags` ([#425](https://github.com/bvandrc/serato-tools/issues/425)):
- **Setting it:** a track imported with analysis off, and not loaded, has no frame, and `analysis_flags` 0. Once loaded, it gets the frame, 8 bytes (`00 00 00 00 00 00 00 20`, base64-encoded), and `analysis_flags` 24 (bits 3 and 4), with every analysis setting off, with only "Analyze Beatgrid / BPM" or "Analyze Key" on, or with every one on. Setting a hot cue and moving the beatgrid didn't change either. So neither says which analysis was done.
- **Analyzing again:** a track whose analysis `Library.delete_analysis` deleted was analyzed again on load, whether its frame was kept or deleted too, and a copy new to the library was too. A copy with its analysis but no frame wasn't, keeping its BPM, and Serato didn't write the frame back to it.
- **A copy with the frame and no analysis** got a `Serato BeatGrid` with markers, so the frame wasn't what left a copy's beatgrid empty in step 3 of `serato_v4_findings.md`.

## `check_pref_files`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11:
- `neworder.pref` with the last top-level crate moved first: listed first in the sidebar, below the Stems crate, which Serato always shows first.
- `collapsed.pref` with an expanded crate added: shown collapsed.
- Both files kept as written.

2026-12-01, on 6.2.0, Serato DJ Pro 3.3.5, Windows: passed, as above, except that Serato rewrote `collapsed.pref` with the same crates, the added one moved from the end to the start.

2026-12-04, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11:
- `neworder.pref` with the last top-level crate moved first: listed first in the sidebar. Serato 4 imported the library on opening, since the file had changed.
- `collapsed.pref` with an expanded crate added: shown collapsed, but it already was in Serato 4's own library, which keeps which crates are collapsed, so this tells nothing. A crate expanded there, added to `collapsed.pref` with a crate order change that made Serato 4 import the library, stayed expanded: Serato 4 doesn't read `collapsed.pref`. The check now skips it when Serato 4 is installed.
- Both files kept as written.

## `check_library_changes`

2026-12-29, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11, with the tracks added by dragging their folder onto the crate list. Serato showed every change `Library` made with it closed:
- **`set_db_track_tags`:** every value, in the track's row before it was loaded, and once it was.
- **`rename_track_file`:** the track once in the library and the crate, under its new name, and it played.
- **`remove_track_files`,** keeping the file and deleting it: both tracks gone from the library and the crate.
- **The database and crate Serato saved** kept every change.

An earlier run, whose crate the check made, left the tracks out of `database V2`: Serato 4 imported the crate's tracks into its SQLite library, but didn't export `database V2` until a change was made in it.

## `check_path_spellings`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11. Serato matches track paths exactly, where serato-tools ignores case and Unicode normalization:
- **The same path twice:** shown once. The repeat is dropped when Serato saves the file, but a crate isn't always saved: one run's crate kept it.
- **The filename in another case:** shown and saved as its own track.
- **Accents in the file's own form (NFC or NFD):** loads the file. **In the other form:** shown as missing, and kept as written, but it loses its artist and its title becomes the filename.
- **A file Serato adds itself:** stored as it's named (NFD), not normalized.

The same day, the two checks this one replaced found the same: `check_duplicate_paths` (the same path twice, and in lower case) and `check_unicode_paths` (NFC and NFD).

2026-12-01 (6.x's `check_path_normalization`, which checks serato-tools' own matching of the two forms rather than Serato's), on 6.0.4, Serato DJ Pro 3.3.5, Windows: passed. serato-tools found each track by its path with the accents decomposed, where Serato stored them composed, and Serato showed the comment it set, the track it removed gone, and the crate listing the track it added twice once.

2026-12-29, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11. Serato 4 merges paths that differ only in case, but not ones in the other Unicode normalization:
- **The same path twice, and in another case:** one track, under the entry listed last (in lower case), in the database and the crate it saved.
- **Accents in the file's own form, and in the other:** each its own track, with its title and artist, none missing.
- **A file Serato adds itself:** stored as it's named (NFD).

## `check_stems_rename`

2026-12-01, Serato DJ Pro 3.3.5, Windows 11:
- **A stems file** holds no track name or path: a `head` chunk, then a `stem` chunk per stem. Serato names it as `Library.find_stems_files` expects (`Unchanged.1.2.serato-stems` for `Unchanged.mp3`).
- **Serato finds a track's stems by filename alone** ([#257](https://github.com/bvandrc/serato-tools/issues/257)). A track renamed with its stems files used them when loaded, whether or not the Stems crate was updated. One renamed without them was separated again on load, and Serato wrote a new stems file under the new name, leaving the old one behind.
- **A path the Stems crate lists, but the database doesn't,** is added back to the database: as a missing "?" track if its file is gone (a renamed track's old path), and as a normal track if it's there (a track `remove_track_files` removed). So `Library` has to update the Stems crate too ([#276](https://github.com/bvandrc/serato-tools/issues/276)). When Serato next saves the Stems crate, it drops the paths whose files are gone, but the "?" tracks stay in the database.
- **Adding a track to the Stems crate** is what starts separating its stems. A track stays in the crate unanalyzed if separating it fails. Loading a track that has stems, but isn't in the crate, adds it.
- **Neither the Stems crate's analyzed icon nor the database's `bstm`** shows whether Serato will find a renamed track's stems: both stay as they were through a rename, with or without the stems files.

The same day, after [#329](https://github.com/bvandrc/serato-tools/pull/329) and [#330](https://github.com/bvandrc/serato-tools/pull/330), with the check making its changes through the fixed `rename_track_file` and `remove_track_files`: the same results, line for line. "Stems renamed, Stems crate too", renamed by `rename_track_file` alone, used its stems file when loaded, with no missing track left behind.

2026-12-02, on 6.5.0, Serato DJ Pro 3.3.5, Windows: passed, as above.

2026-12-29, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11, with the check's log reading fixed for Serato 4's forward slashes: the same results as Serato 3's, except:
- **A track renamed without its stems** is separated again on load only if the Stems crate lists its new path: "Stems left behind" loaded without stems.
- **The paths added back to the database** (the renamed tracks' old paths, and "Removed") showed with no tags, their titles their filenames, and not in the Stems crate.

## `check_usb_export`

2026-11-30, exported on Windows 11 with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer, twice:
- First run: all 17 expected files on the drive, and no others, and every item on the checklist passed.
- Second run, adding tracks named with accents in NFC and NFD, and `Straße` beside `STRASSE`: all 21 expected files, and every item passed again. The export matched each new pair as one name ([#283](https://github.com/bvandrc/serato-tools/issues/283)), so the second of each went in a subfolder, and each loaded its own file.

2026-12-01, on 6.0.3, with its version of this check (without collapsed crates or a second spelling, but with an earlier export on the drive), exported with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer: all 15 expected files on the drive, and no others, with the earlier export's crate and collapsed crates replaced and its History kept, and every item on the checklist passed.

2026-12-02, on 6.4.0, exported with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer: passed, every item on the checklist.

2026-12-29, on 7.1.0, exported on Windows 11 with Serato 4's library on the computer, and checked in Serato DJ Pro 4.0.10 on the same computer: the check's tracks are only on the drive, as the check deletes its library once it has exported it. All 21 expected files on the drive, and every item on the checklist passed. Serato 4 then wrote to the drive:
- **Once plugged in:** it zipped the export's `database V2`, crates, and `neworder.pref` into `_Serato_/DBV2-legacy.zip`, and made the drive's location database, `_Serato_/Library/location.sqlite`, listed in the computer's `master.sqlite`.
- **Once tracks were loaded:** it exported `database V2`, the crates, and `neworder.pref` back to the drive, zipping them in `_Serato_/Export Backups/` first. The crates and `neworder.pref` were byte for byte the export's, and `database V2` kept every track and value, adding the fields Serato gives every track (`tadd`, `uadd`, `bhrt`, and others), which the check's library doesn't have. It changed neither the track files nor `collapsed.pref`.

## `check_serato_usb_export`

2026-12-29, on 7.1.0, Serato DJ Pro 4.0.10, Windows 11, the folder dragged onto the crate list, which made one crate of its 4 tracks (no subcrates for its folders), then the crate onto a blank drive:
- **Files:** `_Serato_/database V2`, `_Serato_/Subcrates/serato-export.crate`, `_Serato_/neworder.pref`, `_Serato_/Library/location.sqlite` with a backup zip in `_Serato_/Library/Backups/`, the same 4 in `_Serato_Backup`, byte for byte (copied when Serato closed), and the tracks. No `collapsed.pref`.
- **Tracks:** in `serato-export/`, the crate's name, flattened: `Basic.mp3`, `Café.mp3` (NFC, as the source was), and `Same Name.mp3`, Folder A's. Folder B's `Same Name.mp3` wasn't copied, Serato saying "Some items weren't moved or copied because items with same name exist in the destination", nor listed in the drive's database or crate.
- **Format:** `database V2` and the crate at the versions serato-tools reads, with paths relative to the drive's root (`serato-export/Basic.mp3`), and each track's fields the same as in the library's `database V2`.

## `check_usb_reexport`

2026-12-29, on 7.1.0, exported on Windows 11, and checked in Serato DJ Pro 4.0.10 on the same computer: passed, every item.
- **After the first export,** opened in Serato 4 and a track loaded: its `location.sqlite` held the first export's 4 tracks and 3 crates.
- **After the second,** with `delete_unused_tracks`: Serato 4 showed only Kept, with `Basic, retitled` and `Added`, and New name, with `In renamed crate`, and the drive's All... only those 3, none missing. Its `location.sqlite` held just those 3 tracks and 2 crates, under the root crate, so it rebuilt it from the new `database V2` and crates.
