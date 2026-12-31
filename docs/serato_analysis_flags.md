# Serato Analysis Flags

Serato DJ Pro 4 writes a `TXXX:Serato Analysis Flags` text frame to a track once it has loaded it. It's a text frame, not a GEOB tag like the others. Its text is base64, ending in a newline:

    AAAAAAAAACA=

which decodes to 8 bytes:

| Offset | Length | Raw Value                 | Description
| ------ | ------ | ------------------------- | -----------
|   `00` |   `07` | `00 00 00 00 00 00 00`    | *?*
|   `07` |   `01` | `20`                      | *?*

Serato 4's library database (`master.sqlite`) has an `analysis_flags` column for each track, which its schema calls a bitmap, 0 for a track not yet loaded and 24 (bits 3 and 4) once loaded. It isn't the frame's value.

## What Serato does with it

From `check_analysis_flags`, on Serato DJ Pro 4.0.10 ([results.md](../manual_testing/results.md#check_analysis_flags)):

- **Writing it:** a track imported with analysis off, and not loaded, has no frame. Loaded, it gets the value above whichever analysis settings are on, even with all of them off. Setting a hot cue and moving the beatgrid don't change it.
- **Not going by it:** Serato analyzes a track again on load when its analysis tags are gone (`Serato Overview`, `Serato BeatGrid`, `Serato Autotags`), whether or not the track has the frame. It doesn't analyze one that has them, even without the frame, and doesn't write the frame back to it. So `Library.delete_analysis` leaves the frame alone.

What its value means, and whether Serato 3 keeps it, are in [mysteries.md](mysteries.md).
