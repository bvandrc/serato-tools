"""A track file's Serato tags and ID3 text frames, read from one open file and saved in one write.

Needs the `track_tags` extra (mutagen).
"""

from serato_tools.track_autotags import TrackAutotags
from serato_tools.track_beatgrid import TrackBeatgrid
from serato_tools.track_cues_v1 import TrackCuesV1
from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_gain import TrackGain
from serato_tools.track_text_frames import TrackTextFrames
from serato_tools.track_waveform import TrackWaveform
from serato_tools.utils.track_tags import ID3File, ID3FileOrPath, ID3FileTag, open_tagfile
from serato_tools.utils.warn import warn_deprecated


class Track:
    """A track file's Serato tags and ID3 text frames, read from one open file and saved in one write.

    Change tags through their own methods (e.g. `track.cues_v2.set_beatgrid_locked(...)`), then call this class's
    `save()` once, rather than each tag's own `save()`, which writes the whole file every time. Only ID3 files (.mp3,
    .aiff, .aif) are currently supported.
    """

    def __init__(
        self,
        file: ID3FileOrPath,
        *,
        cues_v2: bool = True,
        cues_v1: bool = True,
        beatgrid: bool = True,
        autotags: bool = True,
        waveform: bool = False,
        gain: bool = True,
        text_frames: bool = True,
    ):
        """Opens the track file at `file`, or uses `file` if it's an already open mutagen file, and parses its tags.

        Each tag passed False isn't parsed or saved, and using it raises ValueError. `waveform` is False by default,
        since it's display data that's rarely changed.
        """
        self._tagfile = tagfile = open_tagfile(file)
        self._cues_v2 = TrackCuesV2(tagfile) if cues_v2 else None
        self._cues_v1 = TrackCuesV1(tagfile) if cues_v1 else None
        self._beatgrid = TrackBeatgrid(tagfile) if beatgrid else None
        self._autotags = TrackAutotags(tagfile) if autotags else None
        self._waveform = TrackWaveform(tagfile) if waveform else None
        self._gain = TrackGain(tagfile) if gain else None
        self._text_frames = TrackTextFrames(tagfile) if text_frames else None

    @property
    def tagfile(self) -> ID3File:
        """The open file every tag is read from and written to."""
        return self._tagfile

    # TODO(breaking): remove, leaving tagfile read-only
    @tagfile.setter
    def tagfile(self, value: ID3File):
        warn_deprecated(
            "setting Track.tagfile is deprecated, and a future major version will make it read-only: its tags keep "
            "the file they were read from, so open a new Track for another file instead"
        )
        self._tagfile = value

    @staticmethod
    def _parsed[T](tag: T | None, name: str) -> T:
        if tag is None:
            raise ValueError(f"the track's {name} wasn't parsed: pass {name}=True to Track")
        return tag

    @property
    def cues_v2(self) -> TrackCuesV2:
        """`Serato Markers2`: hot cues, loops, flips, track color, and beatgrid lock."""
        return self._parsed(self._cues_v2, "cues_v2")

    @property
    def cues_v1(self) -> TrackCuesV1:
        """`Serato Markers_`: the legacy equivalent of `cues_v2`."""
        return self._parsed(self._cues_v1, "cues_v1")

    @property
    def beatgrid(self) -> TrackBeatgrid:
        """`Serato BeatGrid`."""
        return self._parsed(self._beatgrid, "beatgrid")

    @property
    def autotags(self) -> TrackAutotags:
        """`Serato Autotags`: BPM, autogain, and gain."""
        return self._parsed(self._autotags, "autotags")

    @property
    def waveform(self) -> TrackWaveform:
        """`Serato Overview`."""
        return self._parsed(self._waveform, "waveform")

    @property
    def gain(self) -> TrackGain:
        """The `RVA2:SeratoGain` frame: the gain set in Serato."""
        return self._parsed(self._gain, "gain")

    @property
    def text_frames(self) -> TrackTextFrames:
        """The ID3 text frames, such as `TIT2` (title)."""
        return self._parsed(self._text_frames, "text_frames")

    def get_track_color(self) -> bytes | None:
        """The track's color as the bytes of a `TrackCuesV2.TrackColors` value, or None if its tags have none yet.

        Serato stores the color in `Serato Markers2`, so this is `cues_v2.get_track_color`.
        """
        return self.cues_v2.get_track_color()

    def set_track_color(self, color: TrackCuesV2.TrackColors, delete_tags_v1: bool | None = None):
        """Sets the track's color in memory; call `save()` to write it to the file.

        Serato stores the color in `Serato Markers2`, so this is `cues_v2.set_track_color`: see it for a track whose
        tags have no color yet, and for the deprecated `delete_tags_v1`.
        """
        self.cues_v2.set_track_color(color, delete_tags_v1=delete_tags_v1)

    def is_beatgrid_locked(self) -> bool:
        """Whether the track's beatgrid is locked.

        Serato stores the lock in `Serato Markers2`, not `Serato BeatGrid`, so this is `cues_v2.is_beatgrid_locked`.
        """
        return self.cues_v2.is_beatgrid_locked()

    def set_beatgrid_locked(self, locked: bool, delete_tags_v1: bool | None = None):
        """Locks or unlocks the track's beatgrid in memory; call `save()` to write it to the file.

        Serato stores the lock in `Serato Markers2`, so this is `cues_v2.set_beatgrid_locked`: see it for a track
        whose tags have no lock yet, and for the deprecated `delete_tags_v1`.
        """
        self.cues_v2.set_beatgrid_locked(locked, delete_tags_v1=delete_tags_v1)

    def delete_analysis(self) -> bool:
        """Deletes what Serato's analysis writes, in memory, and returns whether the file had any; call `save()` to write.

        That's the waveform overview, beatgrid, autotags (BPM and autogain), and gain, so it needs `beatgrid`,
        `autotags`, and `gain` parsed. Serato analyzes the track again only once its database says to:
        `Library.delete_analysis` does both.
        """
        if self._waveform is None:
            self._waveform = TrackWaveform(self.tagfile)
        # built in full, not any() over a generator, so that every tag is deleted
        deleted = [tag.delete() for tag in (self._waveform, self.beatgrid, self.autotags, self.gain)]
        return any(deleted)

    def snap_cues_to_beats(self, tolerance_beats: float, min_ms_change: int = 2) -> list[TrackCuesV2.SnappedCue]:
        """Moves each cue to its nearest beat in memory, and returns the moves; call `save()` to write it to the file.

        This is `cues_v2.snap_cues_to_beats` with the track's own beatgrid: see it for what moves. Needs `cues_v2` and
        `beatgrid` parsed.
        """
        return self.cues_v2.snap_cues_to_beats(self.beatgrid, tolerance_beats, min_ms_change)

    def _parsed_tags(self) -> list[ID3FileTag]:
        parsed = (
            self._cues_v2,
            self._cues_v1,
            self._beatgrid,
            self._autotags,
            self._waveform,
            self._gain,
            self._text_frames,
        )
        return [tag for tag in parsed if tag is not None]

    @property
    def has_changed(self) -> bool:
        """Whether any parsed tag has changes, so that `save()` would write the file."""
        return any(tag.has_changed for tag in self._parsed_tags())

    def save(self, delete_tags_v1: bool = True) -> bool:
        """Writes every tag's changes to the file in one write, and returns whether there were any to write.

        See `TrackCuesV2.save` for `delete_tags_v1`, which applies when `cues_v2` has changes.

        Writes only when a tag has a change, so other unsaved changes to a tagfile passed in (frames set on it directly)
        are only written then: otherwise save the tagfile yourself.
        """
        # a set built in full, not any() over a generator, so that every tag puts its changes in before the one write
        changed = {
            (
                tag._write_to_tagfile(delete_tags_v1)  # noqa: SLF001  # pyright: ignore[reportPrivateUsage]
                if isinstance(tag, TrackCuesV2)
                else tag._write_to_tagfile()  # noqa: SLF001  # pyright: ignore[reportPrivateUsage]
            )
            for tag in self._parsed_tags()
        }
        if not any(changed):
            return False
        self.tagfile.save()
        return True
