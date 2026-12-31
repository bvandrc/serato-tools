# Stems

How Serato keeps a track's stems, and how to have it analyze them again.

## Where Serato keeps them

- **The stems file:** beside the track, named for it with the stems analysis's version before the extension: `A.1.2.serato-stems` for `A.mp3`. A track analyzed again with a newer version can have more than one. `Library.find_stems_files` finds them.
- **Serato finds a track's stems by filename alone.** The stems file holds no track name or path, so a track renamed without its stems files has its stems analyzed again when loaded (`manual_testing/results.md`).
- **The Stems crate** (`Library.stems_crate`) lists the tracks whose stems Serato has analyzed, or is analyzing. Adding a track to it starts analyzing its stems.
- **Whether a track has stems:**
  - **Serato 3:** the database's `bstm` flags it.
  - **Serato 4:** a track's `stems_analyze_state` in its SQLite library (`SqliteTrack.Fields.STEMS_ANALYZE_STATE`), above 0 once it has stems, which the stems indicator and the Stems crate, a smart crate there, go by. It no longer writes `bstm`. Serato sets it when it finds the track's stems file: a track added with a stems file beside it has stems at once, without analyzing. A track whose stems file is gone still shows as having stems until it's loaded, and then has them analyzed again.

## Analyzing a track's stems again

For a track whose audio changed, since Serato otherwise keeps using the stems it analyzed from the old audio: delete the track's stems files, and leave the track in the Stems crate. Serato then analyzes the stems again the next time the track is loaded, but not on its own before that.

Serato DJ Pro 4.0.10 does the same, tried on Windows 11.

Tried by hand in Serato DJ Pro 3.3.5 on Windows 11, neither of these got Serato to analyze a track's stems any sooner, with its stems file deleted:
- **Setting `bstm` to false**, with the track still in the Stems crate.
- **Removing the track from the Stems crate**, keeping `bstm`. Serato then treated the track's stems as never analyzed.
