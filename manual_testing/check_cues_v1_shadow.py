"""Checks whether a stale `Serato Markers_` tag still shadows `Serato Markers2` in Serato (#290), which is why
`TrackCuesV2.save()` deletes it by default.

Two tracks get the same `Serato Markers2` edit, as serato-tools makes one: hot cue 1 moved and recolored, hot cue 2
deleted, and the track color changed. One keeps the test mp3's `Serato Markers_`, which still holds the cues and color
from before the edit; the other has it deleted, as `TrackCuesV2.save()` does. You say what Serato shows for each, and
the check reads what Serato wrote back to both tags.

Run from the repo root: `python -m manual_testing.check_cues_v1_shadow`.
"""

import dataclasses
from pathlib import Path

from mutagen.mp3 import MP3

from serato_tools.track_cues_v1 import TrackCuesV1
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.utils.track_colors import TrackColors
from serato_tools.utils.track_tags import get_geob, set_geob

from manual_testing.helpers.cues import read_cues
from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_DIR, empty_dir, make_track
from test.helpers.track_tags import TEST_MP3

TITLE = "Stale Serato Markers_"
FOLDER = CHECKS_DIR / "cues-v1-shadow"

# the edit, against the test mp3's cues: hot cue 1 at 0:45.1 and yellow, hot cue 2 at 1:07.5, and a grey track
CUE_1_POSITION = 10_000
CUE_1_COLOR = b"\xcc\x00\x00"
TRACK_COLOR = TrackColors.RED

STALE = "Stale Markers_ kept"
DELETED = "Markers_ deleted"


def edit_cues(info: TrackCuesV2.TrackCuesInfo) -> TrackCuesV2.TrackCuesInfo:
    first, _second, *rest = info.cues
    return dataclasses.replace(
        info, cues=[dataclasses.replace(first, position=CUE_1_POSITION, color=CUE_1_COLOR), *rest]
    )


def make_edited_track(title: str, keep_tags_v1: bool) -> Path:
    path = make_track(FOLDER / f"{title}.mp3", title)
    if keep_tags_v1:
        # make_track deletes it; put back the test mp3's, which matches its cues before the edit
        tags_v1 = get_geob(MP3(TEST_MP3), TrackCuesV1.GEOB_KEY)
        assert tags_v1 is not None, f"no {TrackCuesV1.GEOB_KEY} tag: {TEST_MP3}"
        tagfile = MP3(path)
        set_geob(tagfile, TrackCuesV1.GEOB_KEY, tags_v1)
        tagfile.save()
    tag = TrackCuesV2(path)
    tag.modify_entries(edit_cues)
    tag.set_track_color(TRACK_COLOR)
    tag.save(delete_tags_v1=not keep_tags_v1)
    return path


def describe_cue(position: int | None, color: bytes) -> str:
    return f"{'unset' if position is None else f'{position / 1000:.1f}s'} #{color.hex()}"


def describe_v2(data: bytes) -> str:
    info = TrackCuesV2(data)._from_entries()
    cues = ", ".join(f"{c.index + 1}: {describe_cue(c.position, c.color)}" for c in info.cues)
    color = info.color.color.hex() if info.color else "none"
    return f"Markers2: track #{color}, hot cues {cues}"


def describe_v1(path: Path) -> str:
    data = get_geob(MP3(path), TrackCuesV1.GEOB_KEY)
    if data is None:
        return "no Markers_"
    entries = TrackCuesV1(data).entries
    cues = ", ".join(
        f"{i + 1}: {describe_cue(e.start_position, e.color)}"
        for i, e in enumerate(entries)
        if isinstance(e, TrackCuesV1.Entry) and e.type == TrackCuesV1.EntryType.CUE and e.start_position_set
    )
    color = entries[-1].color.hex() if isinstance(entries[-1], TrackCuesV1.Color) else "none"
    return f"Markers_: track #{color}, hot cues {cues}"


def check():
    empty_dir(FOLDER)
    tracks = [make_edited_track(STALE, keep_tags_v1=True), make_edited_track(DELETED, keep_tags_v1=False)]
    before = {p: read_cues(p) for p in tracks}
    for p in tracks:
        print(f"\n{p.stem}:\n  {describe_v2(before[p])}\n  {describe_v1(p)}")

    wait_for_serato(running=True)
    pause(
        f"In Serato, add the folder {FOLDER} to the library (drag it in). Don't load its tracks yet, and don't edit"
        " them at any point."
    )
    seen: dict[Path, list[str]] = {}
    for p in tracks:
        print(f"\n{p.stem}:")
        color = ask(f"In the library, is its track color red (#{TRACK_COLOR.value.hex()}), not grey?")
        pause("Load it on a deck.")
        cue_1 = ask("Is hot cue 1 at 0:10, near the start, and red?")
        no_cue_2 = ask("Is hot cue 2 gone (its pad empty)?")
        pause("Eject it.")
        seen[p] = [
            f"track color {'red, as Markers2' if color else 'not red'}",
            f"hot cue 1 {'as Markers2' if cue_1 else 'not as Markers2'}",
            f"hot cue 2 {'gone, as Markers2' if no_cue_2 else 'shown'}",
        ]
    wait_for_serato(running=False)

    results: list[str] = []
    for p in tracks:
        after = read_cues(p)
        rewritten = "unchanged" if after == before[p] else "rewritten"
        results.append(
            f"{p.stem}: Serato showed {', '.join(seen[p])}. After: Markers2 {rewritten} ({describe_v2(after)}),"
            f" {describe_v1(p)}"
        )
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
