"""The track values that live both in a track file's tags and in the library database: how each is written to the file,
and converted to the database's form.

The rating and its emoji are in Serato 4's library database rather than `database V2`, which has no field for them.

Only ID3 files (.mp3, .aiff, .aif) are currently supported.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

from serato_tools.database_v2 import DatabaseV2
from serato_tools.shared.bin_file_base import DataTypeError, SeratoBinFile, expect_type
from serato_tools.shared.track_colors import TrackColors
from serato_tools.track import Track
from serato_tools.track_text_frames import TrackTextFrames


class DbTrackTags(TypedDict, total=False):
    """Values a track keeps both in its file's tags and in the library database; a key that's left out is unchanged."""

    color: TrackColors
    beatgrid_locked: bool
    title: str
    artist: str
    album: str
    genre: str
    key: str
    grouping: str
    publisher: str
    composer: str
    year: str
    remixer: str
    track_number: int
    disc_number: int
    comment: str
    rating: int
    """0 to 5 stars, 0 clearing it: in Serato 4's library database, not `database V2`."""
    rating_emoji: str
    """The emoji Serato 4 shows the rating with, `""` for a star: in Serato 4's library database, not `database V2`."""


@dataclass(frozen=True)
class _DbTrackProp[T]:
    # None for a value database V2 has no field for, which only Serato 4's library database holds
    db_field: DatabaseV2.Fields | None
    # the type DbTrackTags gives the value
    value_type: type[T]
    # sets the value in the track's tags
    write: Callable[[Track, T], None]
    # converts the value to the one the database holds, if it isn't the same
    to_db_val: Callable[[T], SeratoBinFile.BasicValue] | None = None


def _text_frame_prop[T](
    field: TrackTextFrames.Fields,
    value_type: type[T],
    to_frame_text: Callable[[T], str],
) -> _DbTrackProp[T]:
    # a value held in an ID3 text frame and in the database field of the same name, as TrackTextFrames.Fields names
    # them after DatabaseV2.Fields
    return _DbTrackProp(
        db_field=DatabaseV2.Fields[field.name],
        value_type=value_type,
        write=lambda track, value: track.text_frames.set(field, to_frame_text(value)),
    )


def _text_prop(field: TrackTextFrames.Fields) -> _DbTrackProp[str]:
    # the same text in the database and in the frame
    return _text_frame_prop(field, str, lambda text: text)


def _int_prop(field: TrackTextFrames.Fields) -> _DbTrackProp[int]:
    # an int in the database, and its digits in the frame
    return _text_frame_prop(field, int, str)


# keyed by DbTrackTags' keys
_DB_TRACK_PROPS: Mapping[str, _DbTrackProp] = {
    # the database holds the color as 0xRRGGBB, the same bytes as the tags hold, as an int
    "color": _DbTrackProp(
        db_field=DatabaseV2.Fields.COLOR,
        value_type=TrackColors,
        write=Track.set_track_color,
        to_db_val=lambda color: color.as_int,
    ),
    "beatgrid_locked": _DbTrackProp(
        db_field=DatabaseV2.Fields.BEATGRID_LOCKED,
        value_type=bool,
        write=Track.set_beatgrid_locked,
    ),
    "title": _text_prop(TrackTextFrames.Fields.TITLE),
    "artist": _text_prop(TrackTextFrames.Fields.ARTIST),
    "album": _text_prop(TrackTextFrames.Fields.ALBUM),
    "genre": _text_prop(TrackTextFrames.Fields.GENRE),
    "key": _text_prop(TrackTextFrames.Fields.KEY),
    "grouping": _text_prop(TrackTextFrames.Fields.GROUPING),
    "publisher": _text_prop(TrackTextFrames.Fields.PUBLISHER),
    "composer": _text_prop(TrackTextFrames.Fields.COMPOSER),
    "year": _text_prop(TrackTextFrames.Fields.YEAR),
    "remixer": _text_prop(TrackTextFrames.Fields.REMIXER),
    "track_number": _int_prop(TrackTextFrames.Fields.TRACK_NUMBER),
    "disc_number": _int_prop(TrackTextFrames.Fields.DISC_NUMBER),
    "comment": _text_prop(TrackTextFrames.Fields.COMMENT),
    "rating": _DbTrackProp(None, int, lambda track, stars: setattr(track.rating, "stars", stars)),
    "rating_emoji": _DbTrackProp(None, str, lambda track, emoji: setattr(track.rating, "emoji", emoji)),
}
assert set(_DB_TRACK_PROPS) == DbTrackTags.__optional_keys__, "every DbTrackTags key needs a property, and only those"


def _check_db_track_tags(tags: DbTrackTags):
    """Raises ValueError if `tags` has a key that isn't one of DbTrackTags'."""
    if unknown := set(tags) - DbTrackTags.__optional_keys__:
        raise ValueError(f"unknown track tags: {sorted(unknown)}, expected some of {sorted(_DB_TRACK_PROPS)}")


def write_db_track_tags_to_files(tracks: Mapping[Path, DbTrackTags], delete_tags_v1: bool = True) -> list[Path]:
    """Sets each track's values in its file's own tags, saving each file that changed, and returns those files' paths.

    `tracks` maps each file's path to its values. Every file is read and every value set before any file is saved, so
    a bad key or value, or a file that can't be read, raises without changing any file. See TrackCuesV2.save for
    `delete_tags_v1`.
    """
    for tags in tracks.values():
        _check_db_track_tags(tags)
    changed_tracks: list[tuple[Path, Track]] = []
    for filepath, tags in tracks.items():
        if not tags:
            continue
        # every property lives in Serato Markers2, a text frame, or the rating's frames, so parse only those
        track = Track(filepath, cues_v1=False, beatgrid=False, autotags=False, gain=False)
        for key, value in tags.items():
            _DB_TRACK_PROPS[key].write(track, value)
        changed_tracks.append((filepath, track))
    return [filepath for filepath, track in changed_tracks if track.save(delete_tags_v1)]


def to_db_values(tags: DbTrackTags) -> dict[DatabaseV2.Fields, SeratoBinFile.BasicValue]:
    """The database fields and values that hold `tags`.

    Raises DataTypeError for a value of the wrong type for its key, such as a color that isn't a
    TrackColors.
    """
    _check_db_track_tags(tags)
    db_values: dict[DatabaseV2.Fields, SeratoBinFile.BasicValue] = {}
    for key, value in tags.items():
        prop = _DB_TRACK_PROPS[key]
        checked = _check_value(key, value)
        if prop.db_field is not None:
            # a value with no conversion is one the database holds as it is
            db_values[prop.db_field] = (
                cast("SeratoBinFile.BasicValue", checked) if prop.to_db_val is None else prop.to_db_val(checked)
            )
    return db_values


def to_rating(tags: DbTrackTags) -> tuple[int | None, str | None] | None:
    """The stars and emoji `tags` sets, each None if it's left out, or None if it sets neither: the values Serato 4's
    library database holds. Raises as `to_db_values` does, and ValueError for stars outside 0 to 5."""
    stars, emoji = tags.get("rating"), tags.get("rating_emoji")
    if stars is None and emoji is None:
        return None
    if stars is not None:
        _check_value("rating", stars)
        if not 0 <= stars <= 5:
            raise ValueError(f"a rating is 0 to 5 stars, not {stars!r}")
    if emoji is not None:
        _check_value("rating_emoji", emoji)
    return stars, emoji


def _check_value(key: str, value: object) -> object:
    """`value`, checked as the type DbTrackTags gives `key`; raises DataTypeError if it isn't one."""
    value_type = _DB_TRACK_PROPS[key].value_type
    # a bool is an int, but True isn't a track number
    if value_type is int and isinstance(value, bool):
        raise DataTypeError(value, int, key)
    return expect_type(value, value_type, key)
