# Rating

Serato DJ Pro 4 rates tracks from 1 to 5 stars, and can show a track's rating with an emoji other than a star. It keeps both in the track file's tags and in its SQLite library ([serato_4_library.md](serato_4_library.md)), but not in `database V2`, which has no field for them. Found on Serato DJ Pro 4.0.10, Windows 11, with MP3s ([the v4 findings](../manual_testing/serato_v4_findings.md)). `TrackRating` reads and writes the file's, and `Library.set_db_track_tags` sets both, for the home library.

## The stars

In the file, a `POPM` frame with email `Serato` and count 0, and in the SQLite library, `asset.rating`, NULL for a track never rated:

| Stars | `POPM` rating | `asset.rating` |
| --- | --- | --- |
| cleared | 0 (the frame is kept) | 0.0 |
| 1 | 1 | 0.2 |
| 2 | 64 | 0.4 |
| 3 | 128 | 0.6 |
| 4 | 196 | 0.8 |
| 5 | 255 | 1.0 |

Serato reads a file's `POPM` when the track is added and when it's loaded, as it does the other tags, but not before. It reads any value other than its own 5 as rating / 255, shown as the nearest star count, leaving the file's value as it is:

| `POPM` rating | `asset.rating` | Stars shown |
| --- | --- | --- |
| 30 | 0.118 | 1 |
| 100 | 0.392 | 2 |
| 160 | 0.627 | 3 |
| 230 | 0.902 | 5 |

It also reads a `POPM` with another app's email, such as Windows' (`Windows Media Player 9 Series`): 196 showed 4 stars. Which wins when a file has both isn't known ([#367](https://github.com/bvandrc/serato-tools/issues/367)).

## The emoji

In the file, a `TXXX:Serato Rating Emoji` frame holding the emoji as UTF-8 text, and in the SQLite library, `asset.emoji`, empty for a track never given one. Choosing the star again writes `★` to both, rather than removing the frame. One set by another tool is read when the track is added and when it's loaded, as the rating is.

## Showing a change

Serato shows a rating set in the file only once it reads the file again, when the track is loaded. One set in the home library's `root.sqlite` with Serato closed, raising the track's and the database's `revision`, showed at once, which is how `Library.set_db_track_tags` sets it ([#369](https://github.com/bvandrc/serato-tools/issues/369)).
