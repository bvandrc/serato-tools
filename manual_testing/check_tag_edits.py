"""Checks that Serato shows the edits serato-tools makes to a track's tags, and what it writes back to them.

Each track has one kind of edit, made by serato-tools with Serato closed, after Serato has already imported the track,
as when you edit a track that's in your library:
- Cues: a hot cue moved, renamed, and recolored, one deleted, a saved loop added, the track color, and BPM lock.
- Beatgrid: the grid `TrackBeatgrid.analyze_and_write` finds.
- Autotags and gain: `Serato Autotags`' BPM and gain, and the `RVA2:SeratoGain` frame.
- Text frames: every frame in `TrackTextFrames.Fields` that serato-tools sets, with a comment that fits in Latin-1.
- Comment, not Latin-1: a comment that doesn't fit in Latin-1, which serato-tools writes as UTF-16.

You load each track in Serato and say whether it shows the edits. Then the check compares each track's tags with what
serato-tools wrote, frame by frame.

Run from the repo root: `python -m manual_testing.check_tag_edits`.
"""

import dataclasses
from collections.abc import Callable
from pathlib import Path

from mutagen.id3 import Frame, TextFrame
from mutagen.mp3 import MP3

from serato_tools.track import Track
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_text_frames import TrackTextFrames
from serato_tools.utils.track_colors import TrackColors

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_DIR, empty_dir, make_track

TITLE = "serato-tools' tag edits"
FOLDER = CHECKS_DIR / "tag-edits"

Fields = TrackTextFrames.Fields

LOOP_NAME = "serato-tools loop"
LATIN_1_COMMENT = "serato-tools comment, café"
UTF_16_COMMENT = "serato-tools コメント ✓"
TEXT_FRAMES: dict[str, str] = {
    Fields.ALBUM: "serato-tools album",
    Fields.GENRE: "serato-tools genre",
    Fields.KEY: "4A",
    Fields.GROUPING: "serato-tools grouping",
    Fields.PUBLISHER: "serato-tools label",
    Fields.COMPOSER: "serato-tools composer",
    Fields.YEAR: "2001",
    Fields.REMIXER: "serato-tools remixer",
    Fields.BPM: "123",
    Fields.TRACK_NUMBER: "7",
    Fields.DISC_NUMBER: "2",
    Fields.COMMENT: LATIN_1_COMMENT,
}


def seconds(ms: int) -> str:
    return f"{ms / 1000:.3f} s"


def edit_cues(track: Track) -> list[str]:
    """Edits the track's cues and colors, returning what Serato should show."""
    info = TrackCuesV2.TrackCuesInfo.from_entries(track.cues_v2.entries)
    first, *rest = info.cues
    moved = dataclasses.replace(
        first, position=first.position + 1000, name="moved", color=TrackCuesV2.CueColors.BLUE2.value
    )
    deleted = rest[-1]
    loop = TrackCuesV2.LoopEntry(
        field1=b"\x00",
        index=0,
        startposition=10_000,
        endposition=12_000,
        field5=b"\xff\xff\xff\xff",
        field6=b"\x00",
        color=b"\x27\xaa\xe1",
        locked=False,
        name=LOOP_NAME,
    )
    track.cues_v2.modify_entries(
        lambda info: dataclasses.replace(info, cues=[moved, *rest[:-1]], loops=[*info.loops, loop])
    )
    track.cues_v2.set_track_color(TrackColors.PURPLE)
    track.cues_v2.set_beatgrid_locked(True)
    return [
        f"hot cue {moved.index + 1} at {seconds(moved.position)}, named '{moved.name}', and dark blue",
        f"no hot cue {deleted.index + 1}, which was at {seconds(deleted.position)}",
        f"saved loop {loop.index + 1} from {seconds(loop.startposition)} to {seconds(loop.endposition)}, named '{LOOP_NAME}'",
        "the track color purple",
        "BPM lock on",
    ]


def edit_beatgrid(track: Track) -> list[str]:
    track.beatgrid.analyze_and_write()
    return ["a beatgrid that roughly lines up with the beats (it may be off by tens of ms)"]


def edit_autotags_and_gain(track: Track) -> list[str]:
    track.autotags.set(bpm=91.5, gaindb=-2.5)
    track.gain.set(gain=3.0)
    return ["its BPM as 91.5, unless it shows the BPM text frame's", "its gain changed (if Serato shows it)"]


def edit_text_frames(track: Track) -> list[str]:
    for frame_id, text in TEXT_FRAMES.items():
        track.text_frames.set(frame_id, text)
    names = {f.value: f.name.lower().replace("_", " ") for f in Fields}
    return [f"its {names[frame_id]}: '{text}'" for frame_id, text in TEXT_FRAMES.items()]


def edit_utf_16_comment(track: Track) -> list[str]:
    track.text_frames.set(Fields.COMMENT, UTF_16_COMMENT)
    return [f"its comment: '{UTF_16_COMMENT}'"]


EDITS: dict[str, Callable[[Track], list[str]]] = {
    "Cues": edit_cues,
    "Beatgrid": edit_beatgrid,
    "Autotags and gain": edit_autotags_and_gain,
    "Text frames": edit_text_frames,
    "Comment, not Latin-1": edit_utf_16_comment,
}


def frames(path: Path) -> dict[str, Frame]:
    tags = MP3(path).tags
    assert tags is not None, f"no ID3 tags: {path}"
    return dict(tags.items())


def frame_bytes(frame: Frame) -> bytes:
    # mutagen compares text frames by their text alone, leaving out their encoding, and has no public way to serialize
    # a frame
    return frame._writeData()  # pyright: ignore[reportPrivateUsage]


def describe_frame(frame: Frame) -> str:
    # text and comment frames say their text and encoding; others, such as GEOBs, only their size
    if isinstance(frame, TextFrame):
        return f"{frame.text!r} ({frame.encoding})"  # pyright: ignore[reportAttributeAccessIssue]  # set from its spec
    return f"{len(frame_bytes(frame))} bytes"


def compare_frames(written: dict[str, Frame], after: dict[str, Frame]) -> list[str]:
    """What Serato changed in the frames serato-tools wrote."""
    changes: list[str] = []
    for key in sorted(written.keys() | after.keys()):
        before_frame, after_frame = written.get(key), after.get(key)
        if (
            before_frame is not None
            and after_frame is not None
            and frame_bytes(before_frame) == frame_bytes(after_frame)
        ):
            continue
        if after_frame is None:
            changes.append(f"{key} removed")
        elif before_frame is None:
            changes.append(f"{key} added: {describe_frame(after_frame)}")
        else:
            change = f"{key} changed: {describe_frame(before_frame)} to {describe_frame(after_frame)}"
            if key == f"GEOB:{TrackCuesV2.GEOB_KEY}":
                # mutagen sets a frame's attributes from its spec, so pyright doesn't know them
                before_data, after_data = before_frame.data, after_frame.data  # pyright: ignore[reportAttributeAccessIssue]
                same = TrackCuesV2(before_data).entries == TrackCuesV2(after_data).entries
                change += ", with the same entries" if same else ", with different entries"
            changes.append(change)
    return changes


def ask_about(name: str, expected: list[str]) -> list[str]:
    """Asks whether Serato shows each of `expected` for the track, returning the answers."""
    print(f"\n{name}:")
    answers: list[str] = []
    for item in expected:
        if ask(f"  Does it show {item}?"):
            answers.append(f"shows {item}")
        else:
            note = input("    What does it show instead? ").strip()
            answers.append(f"doesn't show {item}" + (f": {note}" if note else ""))
    return answers


def check():
    empty_dir(FOLDER)
    paths = {name: make_track(FOLDER / f"{name}.mp3", name) for name in EDITS}

    wait_for_serato(running=True)
    pause(
        f"In Serato, add the folder {FOLDER} to the library (drag it in), without loading its tracks. They're the"
        " ones by 'serato-tools checks'."
    )
    wait_for_serato(running=False)

    expected = {}
    written = {}
    for name, edit in EDITS.items():
        track = Track(paths[name])
        expected[name] = edit(track)
        track.save()
        written[name] = frames(paths[name])

    wait_for_serato(running=True)
    results: list[str] = []
    for name in EDITS:
        pause(
            f"Load '{name}' on a deck, ejecting another track first if the decks are full. Look at its row in the"
            " library and the deck's display (hot cues, saved loops, beatgrid)."
        )
        answers = ask_about(name, expected[name])
        if any(a.startswith("doesn't") for a in answers) and ask(
            "  Right-click the track and choose to rescan its tags (or 'Rescan ID3 Tags'). Does it show all of them now?"
        ):
            answers.append("shows them all after rescanning its tags")
        results.append(f"{name}: " + "; ".join(answers))
    pause("Eject every track from the decks.")
    wait_for_serato(running=False)

    for name in EDITS:
        changes = compare_frames(written[name], frames(paths[name]))
        results.append(
            f"{name}, written back: " + ("; ".join(changes) if changes else "Serato kept every frame as written")
        )
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
