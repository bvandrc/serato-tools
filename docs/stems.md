# Stems

How Serato keeps a track's stems, and how to have it separate them again.

## Where Serato keeps them

- **The stems file:** beside the track, named for it with the separation's version before the extension: `A.1.2.serato-stems` for `A.mp3`. A track separated again with a newer version can have more than one. `Library.find_stems_files` finds them.
- **Serato finds a track's stems by filename alone.** The stems file holds no track name or path, so a track renamed without its stems files is separated again when loaded (`manual_testing/RESULTS.md`).
- **The Stems crate** (`Library.stems_crate`) lists the tracks Serato has separated, or is separating. Adding a track to it starts separating its stems.
- **The database's `bstm`** flags a track as having stems.

## Separating a track's stems again

For a track whose audio changed, since Serato otherwise keeps using the stems it separated from the old audio: delete the track's stems files, and leave the track in the Stems crate. Serato then separates the stems again the next time the track is loaded, but not on its own before that.

Tried by hand in Serato DJ Pro 3.3.5 on Windows 11, neither of these got Serato to separate a track's stems any sooner, with its stems file deleted:
- **Setting `bstm` to false**, with the track still in the Stems crate.
- **Removing the track from the Stems crate**, keeping `bstm`. Serato then treated the track as never separated.
