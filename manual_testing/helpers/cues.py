"""Raw `Serato Markers2` tags, which the checks read and write as they are, such as one sized as `TrackCuesV2` wouldn't
write it."""

from pathlib import Path

from mutagen.mp3 import MP3

from serato_tools.shared.track_tags import get_geob, set_geob
from serato_tools.track_cues_v2 import TrackCuesV2

from manual_testing.helpers.prompts import ask


def read_cues(path: Path) -> bytes:
    """The track's `Serato Markers2` tag, as raw bytes."""
    data = get_geob(MP3(path), TrackCuesV2.GEOB_KEY)
    assert data is not None, f"no {TrackCuesV2.GEOB_KEY} tag: {path}"
    return data


def write_cues(path: Path, data: bytes):
    """Sets the track's `Serato Markers2` tag to `data`, as it is."""
    tagfile = MP3(path)
    set_geob(tagfile, TrackCuesV2.GEOB_KEY, data)
    tagfile.save()


def wait_for_tag_change(path: Path, before: bytes, what: str) -> bytes | None:
    """The track's `Serato Markers2` tag once Serato has rewritten it, or None if the user gives up waiting."""
    while (after := read_cues(path)) == before:
        print(f"\nSerato hasn't rewritten {what}'s cues yet. Eject it from the deck, or close Serato.")
        if not ask("Check again?"):
            return None
    return after
