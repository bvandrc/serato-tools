# Serato v4 findings

What Serato DJ 4 changes from 3, following [new_serato_version.md](new_serato_version.md).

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

- **Prompts:** none: it didn't ask to convert or back up the library.
- **Install:** the same path and process name, `C:\Program Files\Serato\Serato DJ Pro\Serato DJ Pro.exe`, now 4.0.10.213, and `serato_is_running()` finds it. It also runs a new helper process, `serato_library_ipc_lock_tool.exe`, beside it, which `serato_is_running()` doesn't look for, but which exits with it.
- **Second launch:** no import, but it exported again, 30 seconds after opening, and nothing on closing.
- **New files:**
  - `%LOCALAPPDATA%\Serato\Library\master.sqlite` and `root.sqlite`, the new library, each with 12,518 assets, 117 crates' metadata, smart crate rules, and, in `master.sqlite`, the history (948 sessions). `root.sqlite` has `last_seen_dbv2_library` and `dbv2_status` tables, so it may track changes made to `database V2`.
  - `%LOCALAPPDATA%\Serato\Library\Backups\`, a zip of each.
  - `_Serato_\DBV2-legacy.zip` and `_Serato_\Export Backups\backup-<time>.zip`: each the old `database V2` and crates, as they were.
- **`database V2`:** same version (`2.0/Serato Scratch LIVE Database`), and it still parses and round-trips byte for byte. Every track was rewritten, in the same order:
  - `bstm` (has stems) was removed from every track;
  - `utpc` (play count) was added to every track that didn't have it (9,317), and now follows `ufsb`;
  - the 2 tracks that were listed twice, under paths differing only in case, now are once, keeping the entry added later (later `tadd`), whatever the file's own case (#174);
  - a few tracks' `tsiz`, `tlen`, `ufsb`, and `udsc` were updated from their files, and one `bply` (played) was cleared.
- **Crates:** the 2 crates whose `osrt` (sorting) held only `brev` (reverse), with no column (`tvcn`), lost it, and were still without it after "unique crate columns" was checked again. The other 45, each with a column, kept theirs. Otherwise unchanged, and they still parse and round-trip byte for byte.
- **`neworder.pref`:** the Stems crate's line was removed.
- **Settings:** the license files and `user_tokens.json` changed, and the QML cache, as expected.

To find out: does Serato 4 pick up changes made to `database V2` and the crates, as serato-tools makes them, or does it only export them?

## 3. Track tags

_Not started._

## 4. Database and crates

_Not started._

## 5. Other library files

_Not started._

## 6. serato-tools' changes, in the new version

_Not started._

## 7. USB exports

_Not started._

## 8. Going back (optional)

_Not started._

## 9. Wrapping up

_Not started._
