"""The base classes for Serato's tags in a track file, and functions that read and write its ID3 frames."""

import io
import os
import struct
from enum import StrEnum, unique
from pathlib import Path
from typing import ClassVar, Self

from mutagen.aiff import AIFF
from mutagen.id3 import ID3, ID3FileType
from mutagen.id3._frames import GEOB
from mutagen.mp3 import MP3

from serato_tools.utils import StrPath, logger

# an open track file whose tags can be read and written: an ID3 file (.mp3), an AIFF file, or a file's bare ID3 tags
type ID3File = ID3FileType | ID3 | AIFF
type ID3FileOrPath = StrPath | ID3File


@unique
class GeobKeys(StrEnum):
    """The GEOB frame key of each Serato tag in a track file, each tag class's `GEOB_KEY`.

    `ANALYSIS` and `OFFSETS` have no tag class yet. They're listed so every key Serato writes is here.
    """

    ANALYSIS = "Serato Analysis"
    AUTOTAGS = "Serato Autotags"
    BEATGRID = "Serato BeatGrid"
    CUES_V1 = "Serato Markers_"
    CUES_V2 = "Serato Markers2"
    OFFSETS = "Serato Offsets_"
    WAVEFORM = "Serato Overview"


ANALYSIS_FLAGS_KEY = "TXXX:Serato Analysis Flags"
"""The key of the frame Serato 4 writes once it has loaded a track. Serato doesn't go by it to analyze a track again: it
analyzes one whose analysis tags are gone, frame or not, and not one that has them, even without the frame
(`manual_testing/results.md`). What its value means isn't known (#425).

It's a text frame rather than a GEOB, so it isn't in `GeobKeys`, and has no tag class yet."""


class MissingTagError(ValueError):
    """A track file without the Serato tag that was needed, such as one Serato hasn't analyzed yet.

    Catch a subclass to handle one tag's absence, without also catching other ValueErrors, such as a corrupt tag.
    """

    GEOB_KEY: ClassVar[GeobKeys]

    def __init__(self, filepath: StrPath | None = None):
        """`filepath` is the track file's path, or None for a tag read from bytes."""
        self.filepath = Path(filepath) if filepath is not None else None
        """The track file's path, or None for a tag read from bytes."""
        super().__init__(f"no {self.GEOB_KEY} tag" + (f": {self.filepath}" if self.filepath else ""))

    def __reduce__(self) -> tuple[type[Self], tuple[Path | None]]:
        # rebuilt from its file, as unpickling, such as across processes, would otherwise pass its message as the file
        return (type(self), (self.filepath,))


class NoCuesError(MissingTagError):
    """A track without a `Serato Markers2` tag, so no cues, such as one that hasn't been analyzed or given any."""

    GEOB_KEY = GeobKeys.CUES_V2


class NoBeatgridError(MissingTagError):
    """A track without a `Serato BeatGrid` tag, such as one Serato hasn't analyzed yet."""

    GEOB_KEY = GeobKeys.BEATGRID


class NoWaveformError(MissingTagError):
    """A track without a `Serato Overview` tag, the waveform, such as one Serato hasn't analyzed yet."""

    GEOB_KEY = GeobKeys.WAVEFORM


# the track file types open_tagfile opens, by extension
_MP3_EXTENSIONS = (".mp3",)
_AIFF_EXTENSIONS = (".aiff", ".aif")
TAGFILE_EXTENSIONS = _MP3_EXTENSIONS + _AIFF_EXTENSIONS


def open_tagfile(file: ID3FileOrPath) -> ID3File:
    """Opens the track file at `file` with mutagen, or returns `file` if it's already open.

    Raises ValueError for a file type other than .mp3, .aiff, or .aif.
    """
    if not isinstance(file, (str, os.PathLike)):
        return file
    extension = Path(file).suffix.lower()
    try:
        # `file` as given, which the tag's filename is then made from, rather than a Path of it, which would rewrite a
        # str's spelling
        if extension in _MP3_EXTENSIONS:
            return MP3(file)
        if extension in _AIFF_EXTENSIONS:
            return AIFF(file)
    except Exception as e:
        # mutagen's errors don't always name the file
        e.add_note(f"file: {file}")
        raise
    raise ValueError(f"unsupported file type (only .mp3, .aiff, and .aif are supported): {file}")


def del_tag(tagfile: ID3File, key: str) -> bool:
    """Deletes the file's frame `key` (e.g. `GEOB:Serato Markers_`), in memory; returns whether it had one."""
    if key in tagfile:
        del tagfile[key]
        return True
    return False


def get_geob(tagfile: ID3File, geob_key: str) -> bytes | None:
    """The data of the file's GEOB frame named `geob_key`, or None if it has none."""
    # matched exactly, as mutagen keys frames; whether Serato ever writes a name in another case, or two frames with
    # the same name, isn't known
    try:
        return tagfile[f"GEOB:{geob_key}"].data
    except KeyError:
        logger.debug(f'File is missing "GEOB:{geob_key}" tag, not yet set: {tagfile.filename}')
        return None


def set_geob(tagfile: ID3File, geob_key: str, data: bytes):
    """Sets the file's GEOB frame named `geob_key` to `data`, in memory."""
    tagfile[f"GEOB:{geob_key}"] = GEOB(
        encoding=0,
        mime="application/octet-stream",
        desc=geob_key,
        data=data,
    )


def del_geob(tagfile: ID3File, geob_key: str) -> bool:
    """Deletes the file's GEOB frame named `geob_key`, in memory; returns whether it had one."""
    return del_tag(tagfile, f"GEOB:{geob_key}")


class ID3FileTag:
    """A value stored in an ID3 file's tags, read from and written to `tagfile`, which tags can share."""

    def __init__(self, file: ID3FileOrPath):
        """Opens the track file at `file`, or uses `file` if it's an already open mutagen file."""
        self._tagfile: ID3File | None = open_tagfile(file)

    @property
    def tagfile(self) -> ID3File:
        """The open file the tag is read from and written to, which tags can share."""
        return self._require_tagfile()

    @property
    def has_changed(self) -> bool:
        """Whether the tag has changes that saving would write to the file."""
        # raises rather than returning False, as _write_to_tagfile does
        raise NotImplementedError(f"{type(self).__name__} doesn't implement has_changed")

    def _require_tagfile(self) -> ID3File:
        """The tag's open file; raises if it has none, as a `SeratoGeobTag` read from bytes doesn't."""
        if self._tagfile is None:
            raise ValueError(f"{type(self).__name__} was read from bytes, so has no file to read or write")
        return self._tagfile

    def _write_to_tagfile(self) -> bool:
        """Puts this tag's unsaved changes into `tagfile` without saving the file; returns whether it had any."""
        # raises rather than returning False, so a tag class that doesn't implement it fails loudly instead of having
        # its changes silently dropped
        raise NotImplementedError(f"{type(self).__name__} doesn't implement _write_to_tagfile")

    def save(self, force: bool = False) -> bool:
        """Writes the tag to the file, if it changed since it was read or last saved, or if `force`.

        Returns whether it wrote. Raises ValueError if it has a change to write but no file, as a tag read from bytes.

        Writes only when this tag has a change, so other unsaved changes to a tagfile passed in (frames set on it
        directly, or by another tag object sharing it) are only written then: otherwise save the tagfile yourself, or
        pass `force`.
        """
        if not (self.has_changed or force):
            return False
        tagfile = self._require_tagfile()
        # a forced save of an unchanged tag puts nothing in the tagfile, so it can't restore a frame another tag
        # sharing it deleted (TrackCuesV2 deleting a stale Serato Markers_)
        self._write_to_tagfile()
        tagfile.save()
        return True


class SeratoGeobTag(ID3FileTag):
    """One of Serato's GEOB tags, such as `Serato Markers2`: parsed from, and serialized back to, its frame's bytes."""

    GEOB_KEY: GeobKeys

    VERSION_FORMAT = "BB"
    VERSION_LEN = struct.calcsize(VERSION_FORMAT)
    type Version = tuple[int, int]
    VERSION: Version

    type FileOrData = ID3FileOrPath | bytes

    def __init__(self, file_or_data: FileOrData):
        """Reads the tag from a track file, as a path or an open mutagen file, or from the tag's own bytes.

        Read from bytes, the tag has no file, so `save()` raises. A file without the tag leaves its data None.
        """
        self._tagfile = None
        self._raw_data: bytes | None = None

        if isinstance(file_or_data, (bytes, bytearray, memoryview)):
            self._raw_data = file_or_data
        else:
            super().__init__(file=file_or_data)
            self._raw_data = self._get_geob()
        # the data the tagfile holds, saved to disk or not, so _write_to_tagfile can tell if there's anything to write
        self._tagged_raw_data = self._raw_data

    def __repr__(self) -> str:
        return str(self._raw_data)

    # None read from bytes, unlike other tags', which always have a file
    @property
    def tagfile(self) -> ID3File | None:  # pyright: ignore[reportIncompatibleMethodOverride]
        """The open file the tag is read from and written to, which tags can share, or None for a tag read from bytes."""
        return self._tagfile

    @property
    def filepath(self) -> Path | None:
        """The track file's path, or None for a tag read from bytes."""
        filename = self._tagfile.filename if self._tagfile is not None else None
        return Path(filename) if filename is not None else None

    def _get_geob(self):
        return get_geob(self._require_tagfile(), self.GEOB_KEY)

    def _set_geob(self):
        if self._raw_data is None:
            return
        set_geob(self._require_tagfile(), self.GEOB_KEY, self._raw_data)

    def _del_geob(self):
        return del_geob(self._require_tagfile(), self.GEOB_KEY)

    def _check_version(self, given: bytes):
        """Raises ValueError unless `given`, the tag's packed version bytes, is this class's `VERSION`."""
        given_version: SeratoGeobTag.Version = struct.unpack(SeratoGeobTag.VERSION_FORMAT, given)
        if given_version != self.VERSION:
            raise ValueError(f"""
                ERROR: Untested Serato tag version: {given_version!s}
                Please contact the developer so we can get it tested and supported!
                We will have you send the file you are trying to parse so we can add support and tests for it.
                We do not want to risk damaging users' library database or crate files!

                Expected version: {self.VERSION!s}
                """)

    def _pack_version(self):
        return struct.pack(SeratoGeobTag.VERSION_FORMAT, *self.VERSION)

    @staticmethod
    def _readbytes_gen(fp: io.BytesIO):
        for x in iter(lambda: fp.read(1), b""):
            if x == b"\00":
                break
            yield x

    @staticmethod
    def _readbytes(fp: io.BytesIO):
        """Reads past the next null byte, or to the end, and returns what came before it: a null-terminated string."""
        return b"".join(SeratoGeobTag._readbytes_gen(fp))

    def delete(self):
        """Deletes the tag in memory, returning whether the file had it; call `save()` to write the deletion."""
        was_deleted = self._del_geob() if self.tagfile is not None else False
        # clear _raw_data so a later save() persists the deletion instead of re-tagging the old bytes
        self._raw_data = None
        return was_deleted

    def _put_in_tagfile(self):
        """Sets the tag's frame in `tagfile` to its data, or deletes the frame if it has none, without saving."""
        if self._raw_data:
            self._set_geob()
        else:
            self._del_geob()
        self._tagged_raw_data = self._raw_data

    @property
    def has_changed(self) -> bool:
        """Whether the tag's bytes differ from the file's as read or last saved, so that saving would change them.

        For a tag read from bytes, whether they differ from those bytes.
        """
        # compared with what was read rather than with the tagfile, so an unchanged tag doesn't count, or restore, a
        # frame that another tag sharing the tagfile deleted (TrackCuesV2 deleting a stale Serato Markers_)
        return self._raw_data != self._tagged_raw_data

    def _write_to_tagfile(self) -> bool:
        if not self.has_changed:
            return False
        self._put_in_tagfile()
        return True


def open_tag_file_or_data[T: SeratoGeobTag](tag_class: type[T], path: StrPath) -> T:
    """The tag read from `path`, for a CLI: an audio file, or any other file as the tag's own bytes.

    A file of the tag's own bytes is one `serato_tagdump` writes (`Serato Markers2.octet-stream`), or a test fixture.
    Write it back with `save_tag_file_or_data`.
    """
    path = Path(path)
    if path.suffix.lower() in TAGFILE_EXTENSIONS:
        return tag_class(path)
    return tag_class(path.read_bytes())


def save_tag_file_or_data(tag: SeratoGeobTag, path: StrPath) -> bool:
    """Saves a tag `open_tag_file_or_data` read from `path`, if it changed, and returns whether it wrote.

    A tag read from an audio file is saved to it; one read from the tag's own bytes writes its bytes back to `path`.
    """
    if tag.tagfile:
        return tag.save()
    if not tag.has_changed:
        return False
    Path(path).write_bytes(tag._raw_data or b"")  # noqa: SLF001  # pyright: ignore[reportPrivateUsage]
    return True
