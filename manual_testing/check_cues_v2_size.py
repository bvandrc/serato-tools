"""Checks the size Serato writes a `Serato Markers2` tag at, which `TrackCuesV2` copies when it writes one.

Serato keeps the size a tag had (at least 470 bytes), padding it with nulls, and grows one whose content would leave
fewer than 2 null bytes in 512-byte steps. The tracks:
- 470-byte tags with content either side of that: 470 and 469 bytes, which Serato grows to 982, and 468 and 464, which
  it keeps at 470.
- A 982-byte tag whose content shrinks, which Serato keeps at 982.

Run from the repo root: `python -m manual_testing.check_cues_v2_size`.
"""

import dataclasses
from typing import TYPE_CHECKING

from serato_tools.track_cues_v2 import TrackCuesV2

from manual_testing.helpers.cues import read_cues, wait_for_tag_change, write_cues
from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_DIR, empty_dir, make_track

if TYPE_CHECKING:
    from pathlib import Path

TITLE = "Serato Markers2 size"
FOLDER = CHECKS_DIR / "cues-v2-size"


def content_with_names(data: bytes, first_name_len: int, second_name_len: int) -> bytes:
    """The content `TrackCuesV2` writes for the tag in `data` with its first two cues renamed, without the nulls after
    it."""
    tag = TrackCuesV2(data)

    def rename(info: TrackCuesV2.TrackCuesInfo) -> TrackCuesV2.TrackCuesInfo:
        first, second, *rest = info.cues
        return dataclasses.replace(
            info,
            cues=[
                dataclasses.replace(first, name=f"{first.name} {'x' * first_name_len}"),
                dataclasses.replace(second, name="y" * second_name_len),
                *rest,
            ],
        )

    tag.modify_entries(rename)
    assert tag._raw_data is not None
    return tag._raw_data.rstrip(b"\x00")


def content_of_length(data: bytes, length: int) -> bytes:
    """The tag in `data` with its cues renamed until its content is `length` bytes."""
    for first_name_len in range(500):
        for second_name_len in range(3):
            content = content_with_names(data, first_name_len, second_name_len)
            if len(content) == length:
                return content
    raise ValueError(f"no cue names give content of {length} bytes")


def describe(data: bytes) -> str:
    nulls = len(data) - len(data.rstrip(b"\x00"))
    return f"{len(data)} bytes, {nulls} trailing null(s), {sum(isinstance(e, TrackCuesV2.CueEntry) for e in TrackCuesV2(data).entries)} cues"


# the content of each track's 470-byte tag; not 467, which no tag's content can be, as its base64 is never 3 more than
# a multiple of 4 characters long
CONTENT_LENGTHS = (470, 469, 468, 464)


def check():
    empty_dir(FOLDER)
    # each track's file, with what to do to it in Serato
    tracks: dict[Path, str] = {}
    for length in CONTENT_LENGTHS:
        path = make_track(FOLDER / f"Content {length} of 470 bytes.mp3", f"Content {length} of 470 bytes")
        write_cues(path, content_of_length(read_cues(path), length).ljust(470, b"\0"))
        tracks[path] = "change hot cue 1's color"

    # grown by TrackCuesV2 to 982 bytes, for Serato to shrink its content
    path = make_track(FOLDER / "Shrinking a 982-byte tag.mp3", "Shrinking a 982-byte tag")
    tag = TrackCuesV2(str(path))
    tag.modify_entries(
        lambda info: dataclasses.replace(
            info, cues=[dataclasses.replace(c, name=f"Long cue name {c.index + 1} " + "x" * 30) for c in info.cues]
        )
    )
    tag.save()
    tracks[path] = "change hot cue 1's color, and delete its last hot cue"

    before = {p: read_cues(p) for p in tracks}
    wait_for_serato(running=True)
    pause(
        f"In Serato, add the folder {FOLDER} to the library (drag it in). Then, for each of its tracks, load it, do as"
        " it says, and eject it:\n"
        + "\n".join(f"- {p.stem} ({describe(before[p])}): {todo}" for p, todo in tracks.items())
    )

    results: list[str] = []
    for p in tracks:
        after = wait_for_tag_change(p, before[p], p.stem)
        if after is None:
            results.append(f"{p.stem}: Serato didn't rewrite it")
            continue
        # the same edit made by TrackCuesV2, from the tag as it was before: Serato's entries, at the size it had
        tag = TrackCuesV2(before[p])
        tag.entries = TrackCuesV2(after).entries
        tag._serialize()
        matches = (
            "matches"
            if tag._raw_data == after
            else f"doesn't match: TrackCuesV2 writes {describe(tag._raw_data or b'')}"
        )
        results.append(f"{p.stem}: {describe(after)} after. TrackCuesV2 {matches}")
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
