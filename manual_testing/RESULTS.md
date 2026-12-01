# Manual check results

Each run of a manual check (see [README.md](README.md)): its date, Serato version and OS, and the summary the check printed.

## `check_cues_v2_size`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: one track each with 470, 469, and 586 bytes of content, editing a cue's color, and on the last also deleting a cue.
- Content 470 of a 470-byte tag: grown to 982 bytes, as `TrackCuesV2` grows it.
- Content 469 of a 470-byte tag: grown to 982 bytes, where `TrackCuesV2` kept 470, with one null byte, until #298 fixed it.
- Content 586 of a 982-byte tag, shrunk to 494 by deleting a cue: kept at 982 bytes, as `TrackCuesV2` keeps it.

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: 470-byte tags with 468, 466, 465, 464, and 460 bytes of content, editing a cue's color. Each kept at 470 bytes, as `TrackCuesV2` keeps it. Together with the previous test run, the two runs show where Serato grows a 470-byte tag: at 469 bytes of content (grown in the first run), but not at 468 (kept in the second). So it keeps at least 2 null bytes, where `TrackCuesV2` kept 1 until #298.

## `check_pref_files`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11:
- The last top-level crate, moved above the first in `neworder.pref`: listed first in the sidebar, below the Stems crate, which Serato always shows first.
- An expanded crate with subcrates, added to `collapsed.pref`: shown collapsed.
- `neworder.pref` and `collapsed.pref`: kept as written.

## `check_path_spellings`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: a file with no accents listed by its path twice, then with its filename in lower case; a file named composed (NFC) and one named decomposed (NFD), each listed in both forms; and another file named NFD that Serato added when the folder was dragged in. As in the two checks this one replaces, run the same day:
- Shown in the crate: 6 rows. The repeat of the same path was dropped, and the lower-case spelling shown as its own row. Each entry in its file's own form loaded that file, and each in the other form showed as missing.
- Saved in the database: the repeat of the same path dropped, and every other entry kept as written, including the file Serato added, stored NFD as it's named.
- New this run:
  - Each entry in the other form lost its artist and had its title replaced by its filename, so the library's search for the artist didn't show it. Dragging the folder in reread the tags of every entry it found, replacing their titles with the files'.
  - The crate wasn't rewritten: it still lists all 7 entries, the repeat included. In `check_duplicate_paths`' run, Serato rewrote the crate, dropping the repeat, so it only saves a crate when something makes it.

## `check_duplicate_paths`

Now part of `check_path_spellings`.

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: a track listed 3 times in the database and a crate, twice with the same path and once with its filename in lower case.
- Shown: 2 rows in the library and the crate, one for each spelling.
- Saved: 2 entries in the database and the crate, one for each spelling. Serato drops a repeat of the same path, but keeps a path that differs only in case as its own track, where serato-tools matches the two as one.

## `check_unicode_paths`

Now part of `check_path_spellings`.

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: a file named composed (NFC) and one named decomposed (NFD), each listed in the database and a crate in both forms, and another file named NFD that Serato added when the folder was dragged in.
- Shown: each entry in its file's own form loaded that file. Each entry in the other form showed as missing, in the library and the crate. Serato matches paths exactly, as NTFS does, where serato-tools matches the two forms as one.
- Saved: every entry kept, in its own form, in the database and the crate. The file Serato added is stored NFD, as it's named. Serato doesn't normalize paths, either when it adds a file or when it saves.

## `check_usb_export`

2026-11-30, exported on Windows 11 with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer:
- Files on the drive: all 17 expected, where expected, and no others.
- In Serato: every item on the checklist passed. The root crate held the crates in the library's order, with its collapsed crate collapsed and its expanded one expanded, the smart crates shown as regular crates, each crate listing its tracks, the file with two spellings listed once, and every track loading and playing with its own hot cue name.

2026-11-30, exported on Windows 11 with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer, with tracks named with accents composed (NFC) and decomposed (NFD), and `Straße` beside `STRASSE`, added:
- Files on the drive: all 21 expected, where expected, and no others. The export matched each new pair as one name (#283), so the second of each went in a subfolder.
- In Serato: every item on the checklist passed, as in the run before. Each new track was listed, none missing, each loading its own file, by its hot cue name.
