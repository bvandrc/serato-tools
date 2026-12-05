"""A Serato library folder as a whole, for changes that have to reach its database and every crate together."""

import fnmatch
import functools
import os
import re
from collections import defaultdict
from collections.abc import Callable, Collection, Generator, Mapping
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Unpack

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.smart_crate import SmartCrate
from serato_tools.sqlite_library import (
    _LocationDatabase,  # pyright: ignore[reportPrivateUsage]
    _RatingChange,  # pyright: ignore[reportPrivateUsage]
)
from serato_tools.utils import StrPath, logger, path_keys
from serato_tools.utils.bin_file_base import SeratoBinFile, get_track_root
from serato_tools.utils.crate_base import CrateBase
from serato_tools.utils.files import path_match_key
from serato_tools.utils.serato_dir import DEFAULT_SERATO_DIR, find_serato_dir

# _serato_checked_once is internal to the package: only Library uses it
from serato_tools.utils.serato_process import (
    _serato_checked_once,  # pyright: ignore[reportPrivateUsage]
    check_serato_closed,
)

if TYPE_CHECKING:
    from serato_tools.db_track_props import DbTrackTags

# the extension of the file Serato keeps a track's stems in, beside the track
STEMS_EXTENSION = ".serato-stems"
# a stems file's name without its extension, as the track's name and the separation's version after it. The version is
# two numbers, so another track's never matches: A.1.mp3's A.1.1.2.serato-stems has three after "A".
_VERSIONED_STEMS_NAME = re.compile(r"(?P<track>.*)(?P<version>\.\d+\.\d+)")

_SUBCRATE_SEPARATOR_RE = re.compile("|".join(map(re.escape, (Crate.SUBCRATE_SEPARATOR, SmartCrate.SUBCRATE_SEPARATOR))))


@dataclass(frozen=True)
class DbTrackTagsResult:
    """What `Library.set_db_tracks_tags` (or `set_db_track_tags`) changed."""

    database_changed: bool
    """Whether the database changed. Inside `batch()`, it's saved when the block ends."""
    files_written: list[Path]
    """The track files whose tags changed, so were written, in the order given."""
    sqlite_changed: bool = False
    """Whether Serato 4's library database changed, which only a rating or rating emoji changes. It's written right
    away, even inside `batch()`."""


@dataclass(frozen=True)
class RenameTrackFileResult:
    """What `Library.rename_track_file` changed."""

    files_renamed: dict[Path, Path]
    """Each file renamed, by its old path, to its new one: the track's file, then its stems files."""
    library_files_changed: list[Path]
    """The paths of the database, crates, smart crates, and Stems crate that held the track, so were changed: none for
    a file Serato hasn't imported.

    Inside `batch()`, they're saved when the block ends.
    """


@dataclass(frozen=True)
class RemoveTrackFilesResult:
    """What `Library.remove_track_files` changed."""

    files_deleted: list[Path]
    """The track files deleted, in the order given, each followed by its stems files. A file already gone isn't listed,
    and none are with `delete_files=False`."""
    library_files_changed: list[Path]
    """The paths of the database, crates, smart crates, and Stems crate that held one of the tracks, so had it removed.

    Inside `batch()`, they're saved when the block ends.
    """


@dataclass(frozen=True)
class DeleteAnalysisResult:
    """What `Library.delete_analysis` changed."""

    database_changed: bool
    """Whether the database changed. Inside `batch()`, it's saved when the block ends."""
    files_written: list[Path]
    """The track files that had analysis to delete, so were written, in the order given."""


@contextmanager
def _needs_track_tags_extra() -> Generator[None]:
    """Turns a missing mutagen, imported in the block, into an ImportError saying to install the track_tags extra.

    For the methods that change track files, which import those modules in this block on first use, so the rest of
    Library works without the extra.
    """
    try:
        yield
    except ModuleNotFoundError as error:
        if (error.name or "").split(".")[0] != "mutagen":
            raise
        raise ImportError(
            'changing track files needs the track_tags extra: pip install "serato-tools[track_tags]"'
        ) from error


def _checks_serato_first[**P, R](method: Callable[P, R]) -> Callable[P, R]:
    """`method`, raising `SeratoRunningError` before it changes anything while Serato is open, and checking only then.

    For a method that renames, deletes, or tags track files, which has to check before it starts, rather than at its
    library files' saves, after which it would leave the library pointing at the old files.
    """

    @functools.wraps(method)
    def checked(*args: P.args, **kwargs: P.kwargs) -> R:
        with _serato_checked_once():
            check_serato_closed()
            return method(*args, **kwargs)

    return checked


class Library:
    """A Serato library: its database, crates, smart crates, and Stems crate, for changes that have to reach all of them.

    Each file is parsed the first time it's needed, then kept, so many changes in a row don't re-parse the library.
    Keep one Library per library folder: another copy's save would overwrite this one's changes, and the reverse.

    Serato saves its library over any change saved while it's open. So while it's open, loading a file warns, `save()`
    skips each file with a warning, keeping its changes, and the methods that rename, delete, or tag track files raise
    `SeratoRunningError` before changing anything (see `serato_tools.utils.serato_process`, which says when Serato
    saves, and how to go ahead anyway).
    """

    STEMS_CRATE_NAME = "Stems"
    """The name Serato's pref files list the Stems crate (`stems_crate_file`) by, which Serato shows above
    the other crates wherever the crate order lists it."""
    STEMS_CRATE_RELPATH = Path(Crate.LIB_DIR, "Serato Stems", "Stems.crate")
    """The Stems crate's file, relative to a library folder: `stems_crate_file` in each library."""

    def __init__(self, serato_dir: StrPath = DEFAULT_SERATO_DIR, database: DatabaseV2 | None = None):
        """The library in `serato_dir`: its library folder (`_Serato_`), or a drive or folder that holds one.

        Raises FileNotFoundError if there's no library there. Pass `database` to use one already loaded, along with any
        unsaved changes it has, instead of parsing it.
        """
        self._serato_dir = find_serato_dir(serato_dir)
        self._track_root = get_track_root(self._serato_dir)
        self._database = database
        # how many batch() blocks are open; while any is, this class's methods leave saving to the outermost one
        self._batch_depth = 0

    @property
    def serato_dir(self) -> Path:
        """The library folder (`_Serato_`)."""
        return self._serato_dir

    @property
    def track_root(self) -> Path:
        """The folder the library's track paths are relative to, which each of its files shares as its `track_root`.

        That's the drive's mount point for a library on an external drive (`E:\\`, `/Volumes/USB`), otherwise the root
        of the system drive, the home library's. Found from the library folder, without parsing any file.
        """
        return self._track_root

    @property
    def stems_crate_file(self) -> Path:
        """The library's Stems crate file, which Serato lists above its other crates, whether or not it exists yet."""
        return self._serato_dir / self.STEMS_CRATE_RELPATH

    @cached_property
    def database(self) -> DatabaseV2:
        if self._database is not None:
            return self._database
        with _serato_checked_once():
            return DatabaseV2(self.serato_dir / DatabaseV2.FILENAME)

    @cached_property
    def crates(self) -> list[Crate]:
        """The library's crates, from its `Subcrates` folder."""
        # checking for Serato once for them all, rather than once per crate
        with _serato_checked_once():
            return list(map(Crate, self._get_crate_files(Crate)))

    @cached_property
    def smart_crates(self) -> list[SmartCrate]:
        """The library's smart crates, from its `SmartCrates` folder."""
        with _serato_checked_once():
            return list(map(SmartCrate, self._get_crate_files(SmartCrate)))

    @cached_property
    def stems_crate(self) -> Crate | None:
        """The library's Stems crate (`stems_crate_file`), or None if it has none yet. It's not one of `crates`."""
        return Crate(self.stems_crate_file) if self.stems_crate_file.exists() else None

    @cached_property
    def _stems_finder(self) -> "StemsFinder":
        """The folder listings `find_stems_files(use_cached=True)` keeps, made on its first such call."""
        return StemsFinder()

    def _reset_stems_finder(self):
        """Resets `_stems_finder`, whose listings may hold stems files the Library has since renamed or deleted, so the
        next `find_stems_files(use_cached=True)` makes a new one, listing the folders afresh."""
        # cached_property keeps it in the instance's vars. Dropped whole rather than forgetting the changed folders,
        # since a folder can be listed under other forms of its path.
        vars(self).pop("_stems_finder", None)

    @property
    def crate_files(self) -> list[Path]:
        """The library's crate and smart crate files, crates first, without parsing them.

        Read from disk on each access, so it includes crates made since the Library was.
        """
        return self._get_crate_files(Crate) + self._get_crate_files(SmartCrate)

    def find_crate_files(self, pattern: str) -> list[Path]:
        """The paths of the library's crate and smart crate files whose name matches `pattern`, crates first.

        The name is the filename without its extension, so `"*crate*"` matches only crates with "crate" in their name. A
        subcrate's name includes its parents' (`Bass%%DnB`), so `"Bass*"` matches a crate and its subcrates. `pattern` is
        tried as a glob, and if nothing matches it, as a regex.
        """
        names = {path: path.stem for path in self.crate_files}

        # try the pattern as a glob first: most globs (e.g. "house*") are also valid regexes, so
        # checking re.compile first would silently give glob-looking patterns regex semantics
        files = [f for f, name in names.items() if fnmatch.fnmatch(name, pattern)]
        if not files:
            try:
                regex = re.compile(pattern)
            except re.error:
                return []
            files = [f for f, name in names.items() if regex.search(name)]
        return files

    def find_stems_files(self, track_path: StrPath, *, use_cached: bool = False) -> list[Path]:
        """The stems files Serato keeps beside the track at `track_path`, named as on disk and sorted, or none.

        Serato names one after the track without its extension, with the version of the separation before the
        extension: `A.1.2.serato-stems` for `A.mp3`. A track separated again with a newer version can have more than
        one. A name without the version (`A.serato-stems`) counts too. Lists the track's folder, so it finds them whether
        or not the track's own file exists.

        Lists the folder again on each call. With `use_cached=True`, it lists each folder once for this Library instead,
        the first time one of its tracks is looked up, which is much faster for many tracks. Then a stems file added to a
        folder after that, by Serato or anything else, isn't found, though the Library's own deletes are seen.
        """
        return (self._stems_finder if use_cached else StemsFinder()).find(track_path)

    def find_orphaned_stems_files(self) -> list[Path]:
        """The stems files whose track is gone, sorted: those beside no file named for the track they belong to.

        Serato leaves one behind when a track is deleted, or renamed without its stems files, outside Serato or this
        package: it separates a renamed track again when it's loaded, under the new name. It never uses or deletes the
        old one, which only takes up space. This only finds them; delete any you don't want.

        A stems file belongs to the track `find_stems_files` finds it for (`A.1.2.serato-stems` for `A.mp3`), whatever
        the track's extension, since Serato finds a track's stems by name alone. Looks in each folder holding one of the
        database's tracks, listing each once, so it misses one in a folder that holds no track of the library's.
        """
        # each track's folder as Serato stores it, by its path_match_key, so a folder whose tracks' paths differ in
        # case or normalization is listed once. A str rather than a Path per track, which costs far more
        folders: dict[str, str] = {}
        for relpath in self.database.get_track_relpaths():
            folder = os.path.dirname(relpath)  # noqa: PTH120  # a track path as Serato stores it, not a local one
            folders.setdefault(path_match_key(folder), folder)
        orphans: list[Path] = []
        for folder in folders.values():
            orphans.extend(_orphaned_stems_files(self.database.get_abspath(folder)))
        return sorted(orphans)

    def _get_crate_files(self, crate_class: type[CrateBase]) -> list[Path]:
        crates_dir = self.serato_dir / crate_class.LIB_DIR
        # Serato only creates the folder once the first crate of its kind is made
        return crate_class.get_crate_files(crates_dir) if crates_dir.is_dir() else []

    def _get_bin_files(self) -> list[SeratoBinFile]:
        """Every file in the library that holds track paths: the database, crates, smart crates, and Stems crate."""
        # smart crates store their matched tracks' paths too, and Serato adds any path a smart crate or the Stems crate
        # holds back to the database, as a "?" entry if its file is gone
        return [self.database, *self.crates, *self.smart_crates, *filter(None, [self.stems_crate])]

    def _get_parsed_bin_files(self) -> list[SeratoBinFile]:
        """The files of `_get_bin_files` that have been parsed, without parsing any others."""
        # cached_property keeps its value in the instance's vars, and a file that isn't parsed yet can't have changes.
        # A database passed to __init__ is only there once `database` is read, so it's taken from _database until then
        parsed = vars(self)
        database: DatabaseV2 | None = parsed.get("database", self._database)
        return [
            *([database] if database is not None else []),
            *parsed.get("crates", []),
            *parsed.get("smart_crates", []),
            *filter(None, [parsed.get("stems_crate")]),
        ]

    def save(self) -> list[Path]:
        """Writes every parsed file that has changed, and returns the paths of the ones written.

        Saves changes made through `database`'s or the crates' own methods, such as `modify`; `batch()` calls it for this
        class's own methods. Each parsed file is serialized once, to check it and to write it if it changed, so call this
        once, after all of the changes.

        While Serato is open, it writes none, warning with `SeratoRunningWarning` for each changed file, which keeps its
        changes to save once Serato is closed. It checks for Serato once, however many files it writes.
        """
        saved: list[Path] = []
        with _serato_checked_once():
            for file in self._get_parsed_bin_files():
                # a loop rather than a comprehension, so the save isn't hidden in its filter
                if file.save():
                    saved.append(file.filepath)  # noqa: PERF401
        return saved

    @contextmanager
    def batch(self) -> Generator[None]:
        """Holds back this library's saves until the block ends, then writes each changed file once, with `save()`.

        Inside the block, this class's methods change the database and crates without writing them, so many changes
        don't rewrite the database once per track. Track files are still renamed, deleted, or tagged right away, so the
        library is saved when the block ends even if it raises, keeping it pointed at them. A batch inside another saves
        only when the outermost one ends.

        Checks that Serato is closed once, at the first method or save that needs it, rather than at each.
        """
        self._batch_depth += 1
        with _serato_checked_once():
            try:
                yield
            finally:
                self._batch_depth -= 1
                if not self._batch_depth:
                    self.save()

    def _save_unless_batching(self, file: SeratoBinFile):
        """Saves `file` now, unless a `batch()` is open, which will save it when it ends."""
        if not self._batch_depth:
            file.save()

    def _change_bin_files(self, change: Callable[[SeratoBinFile], bool]) -> list[Path]:
        """Applies `change` to every library file, saving each it changed unless batching; returns their paths."""
        changed: list[Path] = []
        for file in self._get_bin_files():
            if change(file):
                self._save_unless_batching(file)
                changed.append(file.filepath)
        return changed

    @_checks_serato_first
    def rename_track_file(self, src: StrPath, dest: StrPath) -> RenameTrackFileResult:
        """Renames the file and its stems files, and points the database and crates at the new path, so the track isn't
        missing in Serato, and keeps its stems.

        Returns the files renamed, and the library files that held the track, so were changed (see
        RenameTrackFileResult). Only those are saved, or, inside `batch()`, left for it to save once.

        Each stems file (see `find_stems_files`) is renamed for `dest`, keeping its version: `A.1.2.serato-stems` becomes
        `B.1.2.serato-stems` beside `B.mp3`, since Serato finds a track's stems only by name, and otherwise separates
        them again.

        Raises FileExistsError, changing nothing, if a different file already exists at `dest` or at a stems file's new
        name.
        """
        src_path, dest_path = Path(src), Path(dest)
        # listed afresh, rather than with the cached finder, which may not have seen a stems file Serato added since
        stems_renames = [(stems, _renamed_stems_file(stems, src_path, dest_path)) for stems in StemsFinder().find(src)]
        all_renames = [(src_path, dest_path), *stems_renames]
        # rename only raises FileExistsError on Windows; on POSIX it silently overwrites, so check every file first. A
        # case-only rename is fine: on case-insensitive filesystems the new name is then the same file. If src is
        # missing, samefile raises FileNotFoundError, just as the rename itself would.
        for old, new in all_renames:
            if new.exists() and not old.samefile(new):
                raise FileExistsError(f"can't rename {old}: a different file already exists at {new}")
        # where exists misses a clash, e.g. a case change on some filesystems, rename raises FileExistsError itself on
        # Windows
        src_path.rename(dest_path)
        logger.info(f"renamed {src} to {dest}")
        changed = self._change_bin_files(lambda file: file.change_track_path(src, dest))
        # after the track and the library, so a stems file that fails to rename only loses its stems, which Serato
        # separates again, rather than leaving the track missing
        for old, new in stems_renames:
            old.rename(new)
            logger.info(f"renamed {old} to {new}")
        if stems_renames:
            self._reset_stems_finder()
        return RenameTrackFileResult(files_renamed=dict(all_renames), library_files_changed=changed)

    @_checks_serato_first
    def remove_track_files(
        self, filepaths: Collection[StrPath], *, delete_files: bool, missing_ok: bool = True
    ) -> RemoveTrackFilesResult:
        """Removes the tracks from the database and crates, then, with `delete_files=True`, deletes their files.

        With `delete_files=False`, the files are left as they are, so the tracks are only gone from the library. With
        `delete_files=True`, each track's stems files (see `find_stems_files`) are deleted too, even when the track's
        own file is already gone.

        Returns which files it deleted, and which library files it changed (see RemoveTrackFilesResult). Paths whose
        file is already gone are still removed from the library, which cleans up missing tracks. With
        `delete_files=True` and `missing_ok=False`, it raises `FileNotFoundError` naming them instead, before changing
        anything. Only the files that contain one of the tracks are saved, or, inside `batch()`, left for it to save
        once.
        """
        tracks = list(map(Path, filepaths))
        # os.path.exists, which is False for a path it can't stat, where Path.exists raises on Python 3.12 and 3.13 for
        # one in a folder the user may not read, or with too long a name
        if delete_files and not missing_ok and (missing := [t for t in tracks if not os.path.exists(t)]):  # noqa: PTH110
            raise FileNotFoundError(f"Track files not found: {', '.join(map(str, missing))}")
        changed = self._change_bin_files(lambda file: file.remove_tracks(tracks))
        deleted: list[Path] = []
        if delete_files:
            # one for every track, so each folder is listed once, however many of its tracks there are
            stems = StemsFinder()
            for track in tracks:
                for path in (track, *stems.find(track)):
                    if os.path.exists(path):  # noqa: PTH110
                        path.unlink()
                        logger.info(f"deleted {path}")
                        deleted.append(path)
            self._reset_stems_finder()
        return RemoveTrackFilesResult(files_deleted=deleted, library_files_changed=changed)

    def set_db_track_tags(
        self, filepath: StrPath, *, delete_tags_v1: bool = True, **tags: Unpack["DbTrackTags"]
    ) -> DbTrackTagsResult:
        """Sets values in the track file's tags and in the database, as set_db_tracks_tags does for many tracks."""
        return self.set_db_tracks_tags({filepath: tags}, delete_tags_v1=delete_tags_v1)

    @_checks_serato_first
    # generic in the key's type, since Mapping's key type is invariant: a caller's dict[str, ...] or dict[Path, ...]
    # isn't a Mapping[StrPath, ...]
    def set_db_tracks_tags[P: StrPath](
        self, tracks: Mapping[P, "DbTrackTags"], delete_tags_v1: bool = True
    ) -> DbTrackTagsResult:
        """Sets values in each track file's tags and in the database, so Serato shows them right away.

        `tracks` maps each file's path to the values to set (see DbTrackTags). Returns whether the database changed, and
        which files were written (see DbTrackTagsResult).

        - Needs the `track_tags` extra, and raises ImportError without it.
        - Only ID3 files (.mp3, .aiff, .aif) are currently supported.
        - A track whose tags don't have a value yet, since Serato hasn't analyzed it, gets it added as Serato writes it.
        - A bad key or value, or a file that can't be read, raises before any file or the database is changed.
        - A track given twice, under keys that are the same path however each is spelled, raises ValueError, changing
          nothing.
        - Every file is written before the database, which is saved once: here, or, inside `batch()`, when it ends.
        - A track that isn't in the database only has its file's tags set, with a warning.
        - See TrackCuesV2.save for `delete_tags_v1`.

        The rating and rating emoji are set in Serato 4's library database instead of `database V2`, which has no field
        for them: in the home library's location database (`root.sqlite`), which Serato syncs into `master.sqlite` when
        it next opens. It's written after the files and right away, even inside `batch()`. Without one (Serato 3, which
        has no rating, or a library on another drive, whose isn't known yet), only the files are set.
        """
        with _needs_track_tags_extra():
            from serato_tools import db_track_props as props  # noqa: PLC0415
        tracks_by_path = path_keys(tracks)
        # converted and checked before any file is written, so a value the database can't hold changes nothing
        db_values = {
            path_match_key(self.database.get_relative_path(filepath)): props.to_db_values(tags)
            for filepath, tags in tracks_by_path.items()
        }
        for values in db_values.values():
            for field, value in values.items():
                SeratoBinFile.check_value(field, value)
        ratings: dict[str, _RatingChange] = {
            path_match_key(self.database.get_relative_path(filepath)): rating
            for filepath, tags in tracks_by_path.items()
            if (rating := props.to_rating(tags)) is not None
        }
        # opened before any file is written, so an untested version changes nothing
        location_file = _LocationDatabase.get_file(self.track_root) if ratings else None
        with _LocationDatabase(location_file) if location_file is not None else nullcontext() as location_db:
            files_written = props.write_db_track_tags_to_files(tracks_by_path, delete_tags_v1)
            sqlite_changed = self._set_ratings(location_db, ratings, tracks_by_path)
        # only the tracks with a value database V2 holds, so a rating alone doesn't warn of a track missing from it
        tracks_by_path = {
            filepath: tags
            for filepath, tags in tracks_by_path.items()
            if db_values[path_match_key(self.database.get_relative_path(filepath))]
        }
        if not tracks_by_path:
            return DbTrackTagsResult(database_changed=False, files_written=files_written, sqlite_changed=sqlite_changed)

        found: set[str] = set()

        def set_values(track: SeratoBinFile.Track) -> SeratoBinFile.Track:
            # matched as modify_tracks matches `files`
            relpath = path_match_key(track.relpath)
            found.add(relpath)
            for field, value in db_values[relpath].items():
                track.set_value(field, value)
            return track

        changed = self.database.modify_tracks(set_values, files=tracks_by_path)
        for filepath in tracks_by_path:
            if path_match_key(self.database.get_relative_path(filepath)) not in found:
                logger.warning(f"track isn't in the database, so only its file's tags were set: {filepath}")
        if changed:
            self._save_unless_batching(self.database)
        return DbTrackTagsResult(database_changed=changed, files_written=files_written, sqlite_changed=sqlite_changed)

    def _set_ratings(
        self, location_db: _LocationDatabase | None, ratings: dict[str, _RatingChange], tracks: Mapping[Path, object]
    ) -> bool:
        """Sets the ratings in Serato 4's library database, if it has one, and returns whether it changed, warning of a
        track it doesn't hold."""
        if not ratings:
            return False
        if location_db is None:
            logger.info("no Serato 4 library database for this library, so ratings were set only in the track files")
            return False
        changed, found = location_db.set_ratings(ratings)
        for filepath in tracks:
            key = path_match_key(self.database.get_relative_path(filepath))
            if key in ratings and key not in found:
                logger.warning(
                    f"track isn't in Serato 4's library database, so its rating was set only in its file: {filepath}"
                )
        return changed

    @_checks_serato_first
    def delete_analysis(self, filepaths: Collection[StrPath], include_locked: bool = False) -> DeleteAnalysisResult:
        """Deletes the tracks' analysis from their files and marks them unanalyzed, so Serato analyzes them again.

        For tracks whose audio changed. The analysis is the waveform overview, beatgrid, autotags (BPM and autogain),
        and gain; cues, color, and the text tags are kept. Returns whether the database changed, and which files were
        written (see DeleteAnalysisResult).

        - A track whose beatgrid is locked raises ValueError, before any file or the database is changed, unless
          `include_locked`, which unlocks it too, in the file and the database.
        - Needs the `track_tags` extra, and raises ImportError without it. Only ID3 files (.mp3, .aiff, .aif) are
          currently supported.
        - Every file is written before the database, which is saved once: here, or, inside `batch()`, when it ends.
        """
        with _needs_track_tags_extra():
            from serato_tools.track import Track  # noqa: PLC0415
        paths = list(map(Path, filepaths))
        # every file is read and checked before any is written, so a locked or unreadable one changes nothing
        tracks = {path: Track(path, cues_v1=False, text_frames=False) for path in paths}
        locked = [path for path, track in tracks.items() if track.is_beatgrid_locked()]
        if locked and not include_locked:
            raise ValueError(
                f"these tracks' beatgrids are locked, so pass include_locked to clear them: {list(map(str, locked))}"
            )

        for path in locked:
            tracks[path].set_beatgrid_locked(False)
        files_written: list[Path] = []
        for path, track in tracks.items():
            track.delete_analysis()
            if track.save():
                files_written.append(path)

        changed = self.database.set_unanalyzed(paths)
        if locked:
            lock_field = SeratoBinFile.Fields.BEATGRID_LOCKED

            def unlock(track: SeratoBinFile.Track) -> SeratoBinFile.Track:
                track.set_value(lock_field, False)
                return track

            unlocked = self.database.modify_tracks(unlock, files=locked)
            changed = changed or unlocked
        if changed:
            self._save_unless_batching(self.database)
        return DeleteAnalysisResult(database_changed=changed, files_written=files_written)


def open_crate_file(file: StrPath) -> Crate | SmartCrate:
    """The crate or smart crate in `file`, opened as its extension says: a `Crate` for `.crate`, a `SmartCrate` for
    `.scrate`.

    Raises ValueError for a file with another extension, and FileNotFoundError if it doesn't exist.
    """
    match Path(file).suffix:
        case Crate.EXTENSION:
            return Crate(file)
        case SmartCrate.EXTENSION:
            return SmartCrate(file)
        case _:
            raise ValueError(f"not a crate file, should end with {Crate.EXTENSION} or {SmartCrate.EXTENSION}: {file}")


def split_crate_name(name: str) -> list[str]:
    """A crate's or smart crate's name split into its parents' names and its own, top-level first: `"Bass%%DnB"` (or
    `"Bass≫≫DnB"`) gives `["Bass", "DnB"]`.

    Splits on either kind's `SUBCRATE_SEPARATOR`, so it takes a name from a crate's filename or a pref file's list,
    whichever kind of crate it names.
    """
    return _SUBCRATE_SEPARATOR_RE.split(name)


def _renamed_stems_file(stems_file: Path, track: Path, dest: Path) -> Path:
    """Where the stems file of the track at `track` goes when the track is renamed to `dest`: beside it, named for it,
    with the same version and extension."""
    # its version, unless it's named without one, as the track: A.1.2.serato-stems belongs to A.mp3 by its version,
    # but to A.1.2.mp3 without one
    versioned = _VERSIONED_STEMS_NAME.fullmatch(stems_file.stem)
    version = (
        versioned["version"] if versioned and path_match_key(versioned["track"]) == path_match_key(track.stem) else ""
    )
    return dest.with_name(dest.stem + version + stems_file.suffix)


class StemsFinder:
    """Finds tracks' stems files, listing each folder once, the first time one of its tracks is looked up.

    Keep one for a pass over many tracks, which otherwise lists each track's folder once for every track in it. A
    folder's files are read only once, so a stems file added to it later isn't found.
    """

    def __init__(self):
        # each folder's stems files, by the path_match_key of the name of each track they can belong to
        self._folders: dict[str, dict[str, list[Path]]] = {}

    def find(self, track_path: StrPath) -> list[Path]:
        """The stems files beside the track at `track_path`, as `Library.find_stems_files` finds them."""
        # split as a str, rather than with a Path, since a caller may call find_stems_files for every track
        folder, filename = os.path.split(os.fspath(track_path))
        if folder not in self._folders:
            self._folders[folder] = self._stems_by_track_name(folder)
        name = os.path.splitext(filename)[0]  # noqa: PTH122
        return sorted(self._folders[folder].get(path_match_key(name), []))

    @staticmethod
    def _stems_by_track_name(folder: str) -> dict[str, list[Path]]:
        """Each stems file in `folder`, under the `path_match_key` of the name of each track it can belong to."""
        try:
            # listdir's names, rather than iterdir's Paths: a Path for every file in each track's folder made exporting
            # a 12,000-track library twice as slow, so only a stems file gets one
            filenames = os.listdir(folder or os.curdir)  # noqa: PTH208
        except OSError:
            # its folder is gone, so it has none
            return {}
        by_name: defaultdict[str, list[Path]] = defaultdict(list)
        for filename in filenames:
            name, extension = os.path.splitext(filename)  # noqa: PTH122
            # ignoring case, since Serato runs on case-insensitive filesystems, where the library's path for a track may
            # differ in case from its file's
            if extension.lower() != STEMS_EXTENSION:
                continue
            # a Path only for a stems file, rather than for every file in the folder
            path = Path(folder, filename)
            for track_name in _stems_track_names(name):
                by_name[track_name].append(path)
        return by_name


def _stems_track_names(stems_name: str) -> list[str]:
    """Which tracks a stems file can belong to: their names without an extension, given the stems file's the same way.

    `A.1.2` gives `A`, since Serato names a stems file after its track and the version of the separation
    (`A.1.2.serato-stems` for `A.mp3`), and also `A.1.2`, for a stems file named without a version (`A.1.2.mp3`'s).
    `A` gives only `A`. Each name is a `path_match_key`, to compare with a track's ignoring case and normalization.
    """
    # the name as it is: the stems of a track of that name, named without a version
    names = [path_match_key(stems_name)]
    # the name less a version on its end: the stems of a track of that name, named with the version
    if versioned := _VERSIONED_STEMS_NAME.fullmatch(stems_name):
        names.append(path_match_key(versioned["track"]))
    return names


def _orphaned_stems_files(folder: Path) -> list[Path]:
    """The stems files in `folder` with no other file beside them named for a track they can belong to."""
    try:
        # listdir's names, rather than iterdir's Paths, as StemsFinder lists a folder, so only a stems file gets a Path
        filenames = os.listdir(folder)  # noqa: PTH208
    except OSError:
        # its folder is gone, so it has none
        return []
    stems_files: list[tuple[str, str]] = []
    # every other file's name, as a track's, whatever its extension: Serato finds a track's stems by name alone, so a
    # track converted to another format still has them
    track_names: set[str] = set()
    for filename in filenames:
        name, extension = os.path.splitext(filename)  # noqa: PTH122
        if extension.lower() == STEMS_EXTENSION:
            stems_files.append((name, filename))
        else:
            track_names.add(path_match_key(name))
    # orphaned if no file in the folder is named for any track it can belong to: for `A.1.2.serato-stems`, neither
    # `A.1.2.*` nor `A.*`
    return [folder / filename for name, filename in stems_files if track_names.isdisjoint(_stems_track_names(name))]


def main():
    """The `serato_library` CLI: finds, or deletes, the stems files whose track is gone."""
    # ruff: disable[PLC0415, T201]
    import sys

    from serato_tools.utils.cli import ArgumentParser

    @dataclass
    class Args:
        serato_dir: Path
        find_orphaned_stems: bool
        delete_orphaned_stems: bool

    parser = ArgumentParser()
    parser.add_argument(
        "-s",
        "--source",
        dest="serato_dir",
        type=Path,
        default=DEFAULT_SERATO_DIR,
        help='The library: its _Serato_ folder, or the drive it\'s on (e.g. "D" on Windows, "/Volumes/Music" on macOS). Defaults to the home library, ~/Music/_Serato_',
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument(
        "--find_orphaned_stems",
        action="store_true",
        help="List the stems files whose track is gone, in the folders of the library's tracks",
    )
    action.add_argument(
        "--delete_orphaned_stems",
        action="store_true",
        help="Delete the stems files whose track is gone, in the folders of the library's tracks, listing each",
    )
    args = Args(**vars(parser.parse_args()))

    failed = False
    for stems_file in Library(args.serato_dir).find_orphaned_stems_files():
        print(stems_file)
        if args.delete_orphaned_stems:
            try:
                stems_file.unlink()
            except OSError as e:
                # keep going, so one that can't be deleted doesn't keep the rest
                print(f"couldn't delete it: {e}", file=sys.stderr)
                failed = True
    if failed:
        sys.exit(1)
    # ruff: enable[PLC0415, T201]


if __name__ == "__main__":
    main()
