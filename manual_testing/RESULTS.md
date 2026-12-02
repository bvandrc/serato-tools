# Manual check results

Each run of a manual check (see [README.md](README.md)): its date, Serato version and OS, and what it found.

## `check_cues_v2_size`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11, editing a cue's color:
- A 470-byte tag with 470 or 469 bytes of content: grown to 982 bytes. `TrackCuesV2` kept 469 at 470 bytes until #298.
- A 470-byte tag with 468, 466, 465, 464, or 460 bytes of content: kept at 470 bytes. So Serato keeps at least 2 null bytes after the content.
- A 982-byte tag whose content shrank to 494 bytes, by deleting a cue: kept at 982 bytes, as `TrackCuesV2` keeps it.

2026-12-01, on 6.0.3, Windows, editing a cue's color: `TrackCuesV2` matched every tag Serato rewrote. Content of 470 and 469 bytes in a 470-byte tag grown to 982 bytes, 468 and 464 kept at 470, and a 982-byte tag that lost a cue kept at 982.

## `check_pref_files`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11:
- `neworder.pref` with the last top-level crate moved first: listed first in the sidebar, below the Stems crate, which Serato always shows first.
- `collapsed.pref` with an expanded crate added: shown collapsed.
- Both files kept as written.

2026-12-01, on 6.2.0, Serato DJ Pro 3.3.5, Windows: passed.
- `neworder.pref` with "bangrz" moved first: listed first in the sidebar, above "Mashups".
- `collapsed.pref` with "MarcusLands" added: shown collapsed, hiding its subcrates.
- `neworder.pref` kept as written. Serato rewrote `collapsed.pref` with the same crates, moving "MarcusLands" from the end, where `CollapsedCrates` added it, to the start.

## `check_path_spellings`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11. Serato matches track paths exactly, where serato-tools ignores case and Unicode normalization:
- **The same path twice:** shown once. The repeat is dropped when Serato saves the file, but a crate isn't always saved: one run's crate kept it.
- **The filename in another case:** shown and saved as its own track.
- **Accents in the file's own form (NFC or NFD):** loads the file. **In the other form:** shown as missing, and kept as written, but it loses its artist and its title becomes the filename.
- **A file Serato adds itself:** stored as it's named (NFD), not normalized.

The same day, the two checks this one replaced found the same: `check_duplicate_paths` (the same path twice, and in lower case) and `check_unicode_paths` (NFC and NFD).

## `check_path_normalization`

2026-12-01, on 6.0.4, Serato DJ Pro 3.3.5, Windows: passed. serato-tools found each track by its path with the accents decomposed, where Serato stored them composed, and Serato showed the comment it set, the track it removed gone, and the crate listing the track it added twice once.

## `check_usb_export`

2026-11-30, exported on Windows 11 with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer, twice:
- First run: all 17 expected files on the drive, and no others, and every item on the checklist passed.
- Second run, adding tracks named with accents in NFC and NFD, and `Straße` beside `STRASSE`: all 21 expected files, and every item passed again. The export matched each new pair as one name (#283), so the second of each went in a subfolder, and each loaded its own file.

2026-12-01, on 6.0.3, exported with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer: all 15 expected files on the drive, and no others, with the earlier export's crate and collapsed crates replaced and its History kept, and every item on the checklist passed.
