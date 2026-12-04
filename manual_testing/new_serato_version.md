# Investigating a new Serato version

Steps for finding what a new Serato DJ version changes in the files serato-tools reads and writes. Record what each step finds in the version's findings file (`serato_v<major>_findings.md`, beside this one), in a PR into its feature branch (`serato-v<major>`).

## 1. Before upgrading

The new version's installer or first launch may change the library, so do all of this first, on the old version.

- **Release notes:** add the new version's to [serato_release_notes.md](serato_release_notes.md), and list the new features that may need new data (cue kinds, crate options, analysis), to look for later.
- **Baseline:**
  - record the Serato version, OS, install path, and process name;
  - make sure every manual check's result in [results.md](results.md) is up to date.
- **Every tag on one track:** make sure some MP3 in your library has hot cues, saved loops, a flip, BPM lock, a track color, an edited beatgrid, analysis, a comment, and a key, adding any that none has in Serato.
- **Backup:** run `python -m manual_testing.backup_serato v3` (named for the old version), which closes Serato and copies into `~/serato-backups/v3/`:
  - `~/Music/_Serato_`;
  - each external drive's `_Serato_`;
  - Serato's settings folders: `%LOCALAPPDATA%\Serato` and `%APPDATA%\Serato` on Windows, `~/Library/Application Support/Serato` on macOS;
  - test tracks:
    - the 5 MP3s with the most kinds of tag;
    - a copy of the first without Serato's tags, as if never analyzed;
    - a track with stems, beside its stems files;
    - `sources.json`, each copy's original path in the library;
  - `snapshot.json`: every file's size and hash.

  Serato looks for `_Serato_` only in the music folder and at a drive's root, so it won't find the copies there, and they keep the name `_Serato_`, which serato-tools uses to find a library's track paths. The script says which tags each MP3 is missing, if any.

## 2. First launch

Install the new version, open it, do nothing, and close it, to separate what it changes on opening an old library from what it changes on use.

- Did it ask to convert the library, or back it up?
- Which files changed, appeared, or disappeared, compared with the snapshot?
- Is its install path or process name different? Does `serato_is_running()` find it?

## 3. Track tags

Copy the backup's `test-tracks` folder somewhere else, such as `~/serato-test-tracks`, since loading a track can rewrite its tags, and the backup's are the old version's to compare with. Load each copy, and each original track in your library (listed in `sources.json`), eject them, and close Serato. Compare each with the backup's copy. Then edit each kind of tag and compare again.

- Did loading alone change a tag? Does each still parse and round-trip byte for byte, at the same version?
- Does every field of every tag parse to exactly the same value as in the backup's copy? For any that doesn't, which bytes differ?
- Are there new GEOB tags or `Serato Markers2` entry kinds? Is `Serato Markers_` still written?
- Did the ID3 version, text frames, gain frame, or color palettes change?
- Does analyzing the new track match the old version's beatgrid, autotags, overview, and key?

## 4. Database and crates

For the database, crates, and smart crates (bypass the version check in a scratch script, never in the package):

- Did the version (`vrsn`) change? Does each parse and round-trip byte for byte?
- Are there new or dropped fields, or new smart crate rules? Does each new field's type follow its name's first letter?
- Were all entries rewritten, or only the ones used? How does a track added in the new version look?
- Are subcrate names, the Stems crate, and crate folders the same?

## 5. Other library files

- Are `neworder.pref` and `collapsed.pref` written the same way? Are there new pref files?
- Are stems files named, stored, and found the same way?
- Is there any other new file serato-tools should know about?

## 6. serato-tools' changes, in the new version

- Run every manual check in `manual_testing/`. Does each pass as before?
- For what they don't cover (cues, colors, beatgrid, `set_db_tracks_tags`, crates, renames), does the new version show serato-tools' changes, and keep them as written?

## 7. USB exports

- **Serato's:** which files does it write on the drive, how are track paths stored, and are its files in the library's format?
- **serato-tools':** does `check_usb_export` pass on the new version? Does the drive still load on the old one?

## 8. Going back (optional)

- Does the old version still open a library the new one saved? If not, a library serato-tools writes in the new format won't open in the old version either, which the changelog should say.

## 9. Wrapping up

- Keep supporting the old version's files: add what the new one adds, and where a bin file (database or crate) differs more, branch on its version (`vrsn`).
- Add the new files as fixtures with round-trip tests, then add their versions to `TESTED_VERSIONS` or `VERSION`.
- Update `docs/`, the README, `CLAUDE.md`, and `CHANGELOG.md`, and this file with any step that would have found something sooner.
