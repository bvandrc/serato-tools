# Serato Markers2

This tag stores various kinds of track "markers" like Cue Points, Saved Loops, Flips. It also stores information about the tracks' color in the tracklist and if the track's beatgrid is locked.

Note that some of this information is also stored in [`Serato Markers_`](serato_markers_.md), and Serato will prefer that data over the information stored in `Serato Markers2` if it is present.

The tag contains a two-byte tag header, followed by base64-encoded binary data. If the content is very long, a linefeed character (`0a`) is inserted into the base64 string every 72 bytes, including after the last line if it's a full 72 bytes. Serato may produce a base64 string that is 1 byte longer than a multiple of 4 (i.e. an invalid base64 string). In that case, you can just append an `A` (of `A==` if you use padding) before decoding it.
This happens because Serato appends a null byte to the data before encoding it, then drops the base64 padding along with the character before it, which only ever holds bits of that null byte. [Mixxx's `markers2.cpp`](https://github.com/mixxxdj/mixxx/blob/main/src/track/serato/markers2.cpp) writes it the same way, except that it doesn't add the newline after a full last line.

Serato 4 writes it differently, keeping the tag's version: it base64-encodes the content alone, with no null byte after it, and keeps the base64 padding (`=` or `==`). Its tags follow the same size rules below. Serato 4 reads Serato 3's form, which serato-tools writes, and serato-tools reads both. Whether Serato 3 reads Serato 4's is untested.

The minimum length of this tag seems to be 470 bytes, and shorter contents are padded with null bytes.
When Serato rewrites the tag, it seems to keep the length the tag already had, padding shorter contents with null bytes. The evidence is in `data/id3`: `very-long-names` is a 93142-byte tag that its contents nearly fill, and `bpmlock-enabled`, apparently the same track later, is still 93142 bytes, although its contents take up only 42 of them. [Mixxx's `markers2.cpp`](https://github.com/mixxxdj/mixxx/blob/main/src/track/serato/markers2.cpp) keeps the length too, saying Serato does it "to reduce disk fragmentation".

In an ID3 file, Serato sizes the tag in 512-byte steps past 470 bytes: 470, 982, 1494, ... When the contents would leave fewer than two null bytes after them, it grows the tag to the smallest step that leaves two. Mixxx doesn't know this ("TODO: Find out how Serato chooses the allocation sizes"), and grows the tag to one null byte past the contents. The evidence:

- Serato grew a 470-byte tag whose contents grew to 618 bytes to 982 bytes (`test/data/track_cues_v2_982_bytes.bin`).
- Every tag larger than 470 bytes in `data/id3` is on a step: `flips` at 2006 bytes, and `very-long-names` at 93142.
- Serato puts a tag that isn't on a step back on one. It rewrote tags that serato-tools had grown the way Mixxx does: 1314 and 1351 bytes up to 1494 (`test/data/track_cues_v2_1494_bytes.bin` is the first), and 1025 bytes, whose contents had shrunk to 956, down to 982. serato-tools keeps such a size instead, since the tag in other containers isn't on the steps (752 bytes in `data/flac` and `data/mp4`, and 514 in `data/mp4-decoded`).
- Serato needs the two null bytes, checked by editing a cue's color in Serato DJ Pro 3.3.5 on Windows: it grew 470-byte tags with 470 and 469 bytes of contents to 982 bytes, and kept ones with 468, 466, 465, 464, and 460 at 470.

| Offset   |            Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ----------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |              `02` | `01 01`                   |               | *?* (2 bytes)           | Tag Header
| `02`     |                 X | `41 51` ... `41 41`       | *see below*   | base64-encoded data     | Data
| `02` + X |                 Y | `00`                      |               | Null bytes              | Padding

The base64-encoded content starts with `01 01`, followed by multiple marker entries.

    $ grep -Poaz '[\w/]*' Serato\ Markers2.octet-stream | tr -d '\0' | base64 -d | hexdump -C
    00000000  01 01 43 4f 4c 4f 52 00  00 00 00 04 00 ff ff ff  |..COLOR.........|
    00000010  42 50 4d 4c 4f 43 4b 00  00 00 00 01 00 00        |BPMLOCK.......|
    0000001e

The base64-encoded content ends with a single null byte (`00`).

## Marker Entries

Each entry is described by a header that contains type and length. The type is a null-terminated ASCII string.

The length of the entry's data depends heavily on the entry type. `BPMLOCK` entries contain only a single byte of data, while `FLIP` might become quite large. By storing the length explicitly instead of deriving it from the type, a parser could ignore unknown entry types and still be able to parse known ones.

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |           `01` <= X | `42 50 4d 4c 4f 43 4b 00` | `BPMLOCK`     | ASCII (null-terminated) | Type
| X        |                `04` | `00 00 00 01`             | 1             | `uint32_t`              | Length in bytes
| `04` + X |                   Y | `01`                      |               | See below               | Data


### `BPMLOCK` entries

`BPMLOCK` entries contain a single boolean value that determines if [Beatgrid is locked](https://support.serato.com/hc/en-us/articles/235214887-Lock-Beatgrids).

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      | False         | `uint8_t` (boolean)     | Beatgrid locked

###   `COLOR` entries

`COLOR` entries describe a track's color.

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      |               |                         |
| `01`     |                `03` | `99 ff 99`                | `#99FF99`     | 3-byte RGB value        | Track Color

### `CUE` entries

Each `CUE` entry contains information about a [cue point](https://support.serato.com/hc/en-us/articles/360000067696-Cue-Points).

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      |               |                         |
| `01`     |                `01` | `00`                      | 0             | `uint8_t`               | Index
| `02`     |                `04` | `00 00 00 00`             | 0             | `uint32_t`              | Position in milliseconds
| `06`     |                `01` | `00`                      |               |                         |
| `07`     |                `03` | `cc 00 00`                | `#CC0000`     | 3-byte RGB value        | Color
| `0a`     |                `02` | `00 00`                   |               |                         |
| `0c`     |   `01` <= X <= `33` | `00`                      | ``            | UTF-8 (null-terminated) | Name


### `LOOP` entries

`LOOP` entries are used to store [saved loops](https://serato.com/latest/blog/17885/pro-tip-trigger-saved-loops).

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      |               |                         |
| `01`     |                `01` | `00`                      | 0             | `uint8_t`               | Index
| `02`     |                `04` | `00 00 00 00`             | 0             | `uint32_t`              | Start Position in milliseconds
| `06`     |                `04` | `00 00 08 26`             | 2086          | `uint32_t`              | End Position in milliseconds
| `0a`     |                `04` | `ff ff ff ff`             |               |                         |
| `0e`     |                `04` | `00 27 aa e1`             | `#27aae1`     | 4-byte ARGB value       | Color
| `12`     |                `01` | `00`                      |               |                         |
| `13`     |                `01` | `00`                      | False         | `uint8_t` (boolean)     | Locked
| `14`     | `01` <= X <= `7fec` | `00`                      | ``            | UTF-8 (null-terminated) | Name

Tags that Mixxx wrote can hold two kinds of entry Serato doesn't write, likely from a Mixxx bug ([mixxxdj/mixxx#11283](https://github.com/mixxxdj/mixxx/issues/11283)): a `LOOP` that ends at position 0, and a black (`00 00 00`) `CUE` at position 0.


### `FLIP` entries

`FLIP` entries are used for storing [Serato Flip](https://serato.com/dj/pro/expansions/flip) performances.

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      |               |                         |
| `01`     |                `01` | `00`                      | 0             | `uint8_t`               | Index
| `02`     |                `01` | `00`                      | False         | `uint8_t` (boolean)     | Enabled
| `03`     |   `01` <= X <= `0b` | `41 41`... `41 41 00`     | `AA` .. `AA`  | UTF-8 (null-terminated) | Name
| `03` + X |                `01` | `00`                      | False         | `uint8_t` (boolean)     | Loop
| `04` + X |                `04` | `00 00 00 08`             |               | `uint32_t`              | Number of subentries
| `08` + X |                   Y | `00 00` .. `04 7c`        |               | See below               | Subentries


#### Subentries of `FLIP` entries

Each subentry starts with a header that contains its type and length.

The last entry is always a jump entry where the source position is the time when the Flip recording was stopped. If looping is enabled, it's target position is the source position of the first entry. If not, the target position of that last entry is the same as its source position.


| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `01` | `00`                      | 0             | `uint8_t`               | Type
| `01`     |                `04` | `00 00 00 10`             | 16            | `uint32_t`              | Length
| `05`     |                `10` | `40 35` .. `7a e1`        |            .  | See below               | Data


##### Subentries of type `0` (Jumps)

Subentries of type `0` are 16 bytes long and consist of two `double` precision floating point values. The first value denotes the absolute position in the track where a jump occurs, the second value is the jump target.

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `08` | `40 35 30 04 85 6e 43 e2` | 21.187568...  | `double` (binary64)     | Source position in seconds
| `08`     |                `08` | `40 4b 51 47 ae 14 7a e1` | 54.635        | `double` (binary64)     | Target position in seconds

##### Subentries of type `1` (Playback/Censor)

Subentries of type `1` are 24 bytes long and consist of three `double` precision floating point values. The first value denotes the absolute position in the track where playback starts, the second value is the playback ends. The third value is the playback speed factor. Subentries of this type are used for censoring (playback speed factor is -1.0) and are followed with a jump subentry from the censoring entry's end position to the play position that the track would be at without the reverse playback.

| Offset   |              Length | Raw Value                 | Decoded Value | Type                    | Description
| -------- | ------------------- | ------------------------- | ------------- | ----------------------- | -----------
| `00`     |                `08` | `40 12 18 1b ad d5 28 b0` | 4.44800000... | `double` (binary64)     | Source position in seconds
| `08`     |                `08` | `40 07 fc 55 65 38 56 3d` | 3.09333333... | `double` (binary64)     | Target position in seconds
| `10`     |                `08` | `bf f0 00 00 00 00 00 00` | -1.0          | `double` (binary64)     | Playback speed factor
