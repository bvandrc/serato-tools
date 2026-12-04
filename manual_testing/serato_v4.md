# Serato v4 Investigation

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

_Not started._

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
