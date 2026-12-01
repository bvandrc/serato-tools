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

## `check_duplicate_paths`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11: a track listed 3 times in the database and a crate, twice with the same path and once with its filename in lower case.
- Shown: 2 rows in the library and the crate, one for each spelling.
- Saved: 2 entries in the database and the crate, one for each spelling. Serato drops a repeat of the same path, but keeps a path that differs only in case as its own track, where serato-tools matches the two as one.

## `check_cues_v2_size`

2026-11-30, Serato DJ Pro 3.3.5, Windows 11, editing a cue's color:
- A 470-byte tag with 470 or 469 bytes of content: grown to 982 bytes. `TrackCuesV2` kept 469 at 470 bytes until #298.
- A 470-byte tag with 468, 466, 465, 464, or 460 bytes of content: kept at 470 bytes. So Serato keeps at least 2 null bytes after the content.
- A 982-byte tag whose content shrank to 494 bytes, by deleting a cue: kept at 982 bytes, as `TrackCuesV2` keeps it.

## `check_usb_export`

2026-11-30, exported on Windows 11 with Serato DJ Pro 3.3.5, checked in Serato DJ Pro 3.2.4 on another computer:
- Files on the drive: all 17 expected, where expected, and no others.
- In Serato: every item on the checklist passed. The root crate held the crates in the library's order, with its collapsed crate collapsed and its expanded one expanded, the smart crates shown as regular crates, each crate listing its tracks, the file with two spellings listed once, and every track loading and playing with its own hot cue name.
