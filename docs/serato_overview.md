# Serato Overview

Contains the waveform overview: the small whole-track waveform Serato shows above each deck.

![Serato Overview](serato-overview-hexdump.png)

| Offset | Length | Raw Value                 | Decoded Value | Type                    | Description
| ------ | ------ | ------------------------- | ------------- | ----------------------- | -----------
|   `00` |   `02` | `01 05`                   |               | *?* (2 bytes)           | Version, checked by `TrackWaveform`
|   `02` |   `10` | `01` ... `01`             |               | 16 * `uint8_t`          | Column 0
|    ... |    ... | `01` ... `01`             |               | 16 * `uint8_t`          | ...
|  `ef2` |   `10` | `01` ... `01`             |               | 16 * `uint8_t`          | Column 239

The tag is always 3,842 bytes: the header, then 240 columns of 16 bytes, whatever the track's length, so each column covers 1/240 of the track, left to right.

## Columns

Each column is believed to be one vertical strip of the overview, its 16 bytes the pixels from one edge to the other, rather than 16 frequency bands, as this page described them before. In 5 of the 6 different overviews in [`data/`](../data) and [`test/data/`](../test/data):

- **Every column's outer bytes (0 and 15) are `0x01`**, the lowest value in any of them, and its middle bytes (6 to 9) are never lower than those.
- **The average of each byte across the 240 columns climbs from the edges to byte 8, the highest:**

  ```text
  byte:     0   1   2   3   4    5    6    7    8    9   10  11  12  13  14   15
  average:  1  52  59  76  91  106  115  116  123  112  102  87  73  66  50    1   (data/id3/analyzed)
  ```

That's the shape of a waveform mirrored around a center line, where a loud moment fills the strip and a quiet one only its middle. The sixth, `test/data/track_waveform.bin`, peaks in the middle on average too (`72` at byte 0, `126` at byte 8, `67` at byte 15), but its outer bytes are higher, and in one of its columns an outer byte is above a middle one.

Unconfirmed until [`check_overview`](../manual_testing/README.md) has been run: Serato might mirror, scale, or smooth the bytes rather than draw each as one pixel.

## Values

What a byte's value means is unknown. Only 69 of the 256 values appear in the 6 overviews, in clusters (`1`, `7`, `8`, `43`, `50`, `51`, `86`, `93`, `129`, `130`, `166`, `172`, ...). 45 of the 56 values in `test/data/track_waveform.bin` can be written as `43a + 7b + c` with each of `a`, `b`, and `c` from 0 to 5, which would pack three 6-level values (perhaps the levels of three frequency bands, which Serato colors the waveform by) into one byte, as a 6 × 6 × 6 color cube does. But the other 11 need a level of 6, and no such packing with at most 6 levels fits every value seen.

`TrackWaveform.draw_image()` colors each byte by its value (its lightness) and by how many of its column's 16 bytes are below `0x80` (its hue). That formula was found by trial and error, and isn't how Serato draws it.

The [`check_overview`](../manual_testing/README.md) manual check measures the color Serato draws each value as, writing them to `serato_overview_colors.csv` in this folder.

## Other file types

As [fileformats.md](fileformats.md) describes, FLAC and MP4 files hold the same bytes, base64-encoded after a header naming the tag (`application/octet-stream\0\0Serato Overview\0`). Each decodes to one byte more, after the last column: `00` in every MP4 dump, and a different value in each FLAC dump, which looks like padding.

Ogg Vorbis files hold the same columns in the `serato_overview` comment as uppercase hex text: the version as two 8-digit numbers (`00000001` `00000005`), then each byte as 2 digits (`0101010101010101012B2B06...`), 7,696 characters in all.
