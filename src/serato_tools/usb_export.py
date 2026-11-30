"""Exports crates to a USB drive for Serato.

The crates' tracks are copied to one folder on the drive, with a library that points there.

Also the `serato_usb_export` CLI.
"""

import itertools
import logging
import os
import shutil
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, overload

from tqdm import tqdm

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library, StemsFinder, find_serato_dir, open_crate_file, split_crate_name
from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.smart_crate import SmartCrate
from serato_tools.utils import (
    SERATO_DIR as LOCAL_SERATO_DIR,
    SERATO_DIR_NAME,
    StrPath,
    logger,
)
from serato_tools.utils.bin_file_base import SeratoBinFile
from serato_tools.utils.cli import expand_drive_letter
from serato_tools.utils.files import (
    copy_if_changed,
    drive_path_key,
    files_not_in,
    is_inside_dir,
    remove_empty_folders,
)
from serato_tools.utils.warn import warn_deprecated

# the folder on the drive the tracks go in, unless the caller names another
DEFAULT_DEST_TRACKS_RELPATH = "Tracks"


@overload
def copy_crates_to_usb(
    crate_files: Iterable[StrPath],
    *,
    dest_drive_root: StrPath,
    dest_tracks_relpath: StrPath = DEFAULT_DEST_TRACKS_RELPATH,
    dest_root_crate: str | None = None,
    delete_unused_tracks: bool = False,
    library: Library | None = None,
) -> None: ...


# Deprecated calls, each in an overload so that a type checker still accepts it.
# TODO(breaking): remove these overloads, and the implementation's other positional arguments and deprecated names
# - by position after crate_files, as until 6.0.2: delete_unused_tracks and library, which came later, only by name
@overload
def copy_crates_to_usb(
    crate_files: Iterable[StrPath],
    dest_drive_root: StrPath,
    dest_tracks_relpath: StrPath = DEFAULT_DEST_TRACKS_RELPATH,
    dest_root_crate: str | None = None,
    *,
    delete_unused_tracks: bool = False,
    library: Library | None = None,
) -> None: ...


# - by the names until 6.0.2
@overload
def copy_crates_to_usb(
    crate_files: Iterable[StrPath],
    *,
    dest_drive_dir: StrPath,
    dest_tracks_dir: StrPath = DEFAULT_DEST_TRACKS_RELPATH,
    root_crate: str | None = None,
    delete_unused_tracks: bool = False,
    library: Library | None = None,
) -> None: ...


def copy_crates_to_usb(*args: Any, **kwargs: Any) -> None:
    """Copies the crates in `crate_files`, and their tracks, to the drive whose top-level folder is `dest_drive_root`.

    - Every track goes in `dest_tracks_relpath`, a folder relative to `dest_drive_root` (or an absolute path on it),
      `Tracks` by default. Of tracks that share a filename, a later one goes in a subfolder named after its own folder.
      Raises ValueError, before writing anything, if it isn't on the drive.
    - The drive's library (its database, crates, crate order, and collapsed crates) is replaced by one holding these
      crates and a database of just their tracks, all pointed at the new paths. The rest of its `_Serato_` folder, such
      as the History of sets played from it, is kept.
    - Smart crates become regular crates of the tracks they hold, keeping their sort, columns, and place in the crate
      order but not their rules, since Serato can't use a smart crate on a drive.
    - A track whose file is already on the drive, unchanged, isn't copied again. Its stems files are copied too.
    - Given `dest_root_crate`, every crate goes inside a crate of that name on the drive.
    - Given `delete_unused_tracks`, every other file under `dest_tracks_relpath`, such as a track since taken out of
      the crates, is deleted. Raises ValueError, before writing anything, if `dest_tracks_relpath` isn't a folder inside
      the drive or there's no track to export, since that would delete more than unused tracks.
    - A track whose file is missing is skipped, logging an error. Raises FileNotFoundError if every one is missing, such
      as when the library's music is on a drive that isn't plugged in.
    - The database, stems crate, crate order, and collapsed crates are `library`'s, the default library if not given,
      as saved in its folder: call `library.save()` first to export changes it holds that aren't saved. The export
      changes only the copies it writes to the drive, never `library` or its files.

    Pass each argument after `crate_files` by name: passing them by position, or by the names they had until 6.0.2
    (`dest_drive_dir`, `dest_tracks_dir`, and `root_crate`), still works, with a `DeprecationWarning`, until the next
    major release. Raises TypeError for an argument given by both names, or a drive given by neither.
    """
    # crate_files may come by position, the others only by name
    if len(args) > 1:
        warn_deprecated(
            "passing copy_crates_to_usb's arguments after crate_files by position is deprecated, and the next major "
            "version will take them only by name: pass each by name, such as dest_drive_root=..."
        )
    _copy_crates_to_usb(*args, **kwargs)


def _copy_crates_to_usb(
    crate_files: Iterable[StrPath],
    dest_drive_root: StrPath | None = None,
    dest_tracks_relpath: StrPath | None = None,
    dest_root_crate: str | None = None,
    *,
    delete_unused_tracks: bool = False,
    library: Library | None = None,
    dest_drive_dir: StrPath | None = None,
    dest_tracks_dir: StrPath | None = None,
    root_crate: str | None = None,
) -> None:
    """`copy_crates_to_usb`, taking its arguments by position or by name, and by the deprecated names."""

    def renamed_arg[T](name: str, value: T | None, old_name: str, old_value: T | None) -> T | None:
        """The argument `name`, given by it or by its deprecated `old_name`, warning for the old one."""
        if old_value is None:
            return value
        if value is not None:
            raise TypeError(f"copy_crates_to_usb() got {name} and its deprecated name, {old_name}: pass only {name}")
        warn_deprecated(
            f"copy_crates_to_usb's {old_name} is deprecated and will be removed in the next major version, "
            f"pass {name} instead"
        )
        return old_value

    dest_drive_root = renamed_arg("dest_drive_root", dest_drive_root, "dest_drive_dir", dest_drive_dir)
    dest_tracks_relpath = renamed_arg("dest_tracks_relpath", dest_tracks_relpath, "dest_tracks_dir", dest_tracks_dir)
    dest_root_crate = renamed_arg("dest_root_crate", dest_root_crate, "root_crate", root_crate)
    if dest_drive_root is None:
        raise TypeError("copy_crates_to_usb() missing required argument: 'dest_drive_root'")
    _UsbExport(
        library=library or Library(LOCAL_SERATO_DIR),
        crate_files=crate_files,
        dest_drive_root=dest_drive_root,
        dest_tracks_relpath=DEFAULT_DEST_TRACKS_RELPATH if dest_tracks_relpath is None else dest_tracks_relpath,
        dest_root_crate=dest_root_crate,
        delete_unused_tracks=delete_unused_tracks,
    ).write()


@dataclass(frozen=True)
class _ExportedCrate:
    """A crate the export writes to the drive."""

    crate: Crate | SmartCrate
    # its name on the drive, under the root crate if given
    dest_name: str

    @property
    def dest_path(self) -> Path:
        """Its path in the drive's `_Serato_` folder."""
        return Path(Crate.DIR, self.dest_name + Crate.EXTENSION)


class _UsbExport:
    """One export of crates to a drive, as `copy_crates_to_usb` describes it.

    Constructing one opens the crates, works out where each track goes on the drive, and checks the export can run,
    without writing to the drive. `write()` then reads the rest of the library and writes the drive.

    What more than one method uses is an attribute; what one step of `write()` makes for the next is passed to it.
    """

    def __init__(
        self,
        *,
        library: Library,
        crate_files: Iterable[StrPath],
        dest_drive_root: StrPath,
        dest_tracks_relpath: StrPath,
        dest_root_crate: str | None,
        delete_unused_tracks: bool,
    ):
        self.library: Final = library
        # the root of the library's drive, which Serato stores its track paths relative to
        self.local_drive_root: Final = Path(library.serato_path.drive, os.sep)

        self.dest_drive_root: Final = Path(dest_drive_root)
        if not self.dest_drive_root.is_dir():
            raise FileNotFoundError(f"destination drive directory does not exist: {self.dest_drive_root}")
        self.dest_serato_dir: Final = self.dest_drive_root / SERATO_DIR_NAME
        # relative to the drive, as its library stores the tracks' paths, though the caller may have given it absolute.
        # Both resolved first, so a drive given through a symlink, or spelled otherwise, still holds a tracks folder
        # given by its real path
        resolved_dest_drive_root = self.dest_drive_root.resolve()
        resolved_dest_tracks_path = (self.dest_drive_root / dest_tracks_relpath).resolve()
        if not resolved_dest_tracks_path.is_relative_to(resolved_dest_drive_root):
            raise ValueError(
                f"the tracks folder has to be on the drive ({resolved_dest_drive_root}), not {resolved_dest_tracks_path}"
            )
        dest_tracks_relpath = resolved_dest_tracks_path.relative_to(resolved_dest_drive_root)
        self.dest_tracks_path: Final = self.dest_drive_root / dest_tracks_relpath

        # the crate on the drive every exported crate goes inside, if any
        self.dest_root_crate: Final = dest_root_crate
        self.delete_unused_tracks: Final = delete_unused_tracks

        # their names on the drive need dest_root_crate
        self.crates: Final = tuple(
            _ExportedCrate(crate=open_crate_file(file), dest_name=self._dest_crate_name(file.stem))
            for file in map(Path, crate_files)
            if not file.is_dir()
        )
        # the names of the exported crates on the drive, and of every crate they're subcrates of
        self.dest_crate_names: Final = frozenset(self._with_parent_crates(c.dest_name for c in self.crates))
        # where on the drive each track goes, relative to its root, by its path as Serato stores it
        self.dest_paths: Final[Mapping[str, str]] = self._dest_track_paths(
            [os.path.normpath(p) for c in self.crates for p in c.crate.get_track_paths()], dest_tracks_relpath
        )

        # checked before anything is written, so deleting what the export doesn't hold deletes only unused tracks
        if delete_unused_tracks:
            # not the drive itself, which holds its _Serato_ folder
            if not is_inside_dir(self.dest_tracks_path, self.dest_drive_root):
                raise ValueError(
                    f"delete_unused_tracks needs a tracks folder inside the drive, not {self.dest_tracks_path.resolve()}"
                )
            if not self.dest_paths:
                raise ValueError(
                    "delete_unused_tracks needs a track to export, or it would delete every track on the drive"
                )

    def write(self):
        """Replaces the drive's library with the export's, copies the tracks, and deletes the unused ones if asked to.

        Reads the rest of the library first, so a file that can't be read leaves the drive as it was.
        """
        # read the rest of the library before touching the drive
        # each crate to write to the drive, with its path in the drive's _Serato_ folder
        dest_crates = [(c.crate, c.dest_path) for c in self.crates]
        # parsed afresh rather than taken from library.database and library.crates: the export filters and re-points
        # the tracks of what it parses, which in the Library's own copies a later library.save() would write over its
        # files
        if (stems_crate_path := self.library.serato_path / Crate.SERATO_STEMS_CRATE_PATH).exists():
            dest_crates.append((Crate(stems_crate_path), Path(Crate.SERATO_STEMS_CRATE_PATH)))
        database = DatabaseV2(self.library.serato_path / DatabaseV2.FILENAME)
        crate_order = self._load_pref_file(CrateOrder, missing_level=logging.WARNING)
        # unlike the crate order, a library doesn't necessarily have one
        collapsed_crates = self._load_pref_file(CollapsedCrates, missing_level=logging.INFO)

        self._remove_drive_library()

        # create the crates' folders: `Subcrates` even with no crates, and the stems crate's own
        for folder in {Path(Crate.DIR), *(path.parent for _, path in dest_crates)}:
            (self.dest_serato_dir / folder).mkdir(parents=True, exist_ok=True)

        # copy crate files over
        for crate, path in dest_crates:
            dest_crate_file = self.dest_serato_dir / path
            regular_crate = crate.to_regular_crate(dest_crate_file) if isinstance(crate, SmartCrate) else crate
            self._export_library_file(regular_crate, dest_crate_file)
            logger.info(f"copied crate file {dest_crate_file}")

        # copy db file over
        dest_db_file = self.dest_serato_dir / DatabaseV2.FILENAME
        self._export_library_file(
            database, dest_db_file, edit_track=lambda track: track.set_value(DatabaseV2.Fields.PLAYED, False)
        )
        logger.info(f"created database file {dest_db_file}")

        # copy pref files over
        for pref_file in (crate_order, collapsed_crates):
            if pref_file is not None:
                self._export_pref_file(pref_file)

        # copy tracks over, and delete unused ones if asked to
        copied = self._copy_tracks()
        if self.delete_unused_tracks:
            self._delete_unused_tracks(copied)

    def _remove_drive_library(self):
        """Removes the files the export writes from the drive's `_Serato_` folder, keeping the rest, such as its
        History."""
        for folder in (Crate.DIR, SmartCrate.DIR):
            if (path := self.dest_serato_dir / folder).is_dir():
                shutil.rmtree(path)
        for filename in (DatabaseV2.FILENAME, CrateOrder.FILENAME, CollapsedCrates.FILENAME):
            (self.dest_serato_dir / filename).unlink(missing_ok=True)

    def _dest_crate_name(self, name: str) -> str:
        """The name on the drive of the crate named `name` in the local library, as its filename and Serato's files say
        it.

        A smart crate's is the regular crate's it's exported as.
        """
        # exported as a regular crate, so a smart crate's separators become a regular crate's
        parts = split_crate_name(name)
        if self.dest_root_crate:
            parts.insert(0, self.dest_root_crate)
        return Crate.SUBCRATE_SEPARATOR.join(parts)

    def _load_pref_file[T: (CrateOrder, CollapsedCrates)](self, cls: type[T], missing_level: int) -> T | None:
        """The library's crate order or collapsed crates, or None if it has none, logged at `missing_level`, or if it
        can't be read, logging a warning.

        The drive then gets no such file, and Serato lists its crates in its default order, or shows them all expanded.
        """
        file = self.library.serato_path / cls.FILENAME
        if not file.is_file():
            logger.log(missing_level, f"no {cls.FILENAME} to copy: {file}")
            return None
        try:
            return cls(file)
        except ValueError as e:
            logger.warning(f"can't read {cls.FILENAME}, so not copying it: {file}: {e}")
            return None

    def _export_library_file(
        self,
        file: SeratoBinFile,
        dest_file: Path,
        edit_track: Callable[[SeratoBinFile.Track], None] | None = None,
    ):
        """Writes the database or crate to `dest_file`, keeping only the exported tracks, pointed at their paths on
        the drive.

        `edit_track` makes any other change to each track kept. `dest_file`'s folder must already exist.
        """
        file.filter_tracks(lambda track: os.path.normpath(track.relpath) in self.dest_paths)

        def move_track(track: SeratoBinFile.Track) -> SeratoBinFile.Track:
            track.set_path(Crate.get_relative_path(self.dest_paths[os.path.normpath(track.relpath)]))
            if edit_track is not None:
                edit_track(track)
            return track

        file.modify_tracks(move_track)
        file.remove_duplicates()
        file.save(dest_file)

    def _export_pref_file(self, pref_file: CrateOrder | CollapsedCrates):
        """Writes the crate order or collapsed crates to the drive, with only the exported crates and their parents,
        each named as it is on the drive.

        Given a root crate, a crate order also gets that crate, first.
        """
        crates: list[str] = []
        for crate in pref_file.crates:
            # never inside a root crate
            if crate == Library.STEMS_CRATE_NAME:
                crates.append(crate)
            elif (name := self._dest_crate_name(crate)) in self.dest_crate_names:
                crates.append(name)
        if self.dest_root_crate and isinstance(pref_file, CrateOrder):
            # first, where Serato puts it when it rewrites the drive's order file
            crates.insert(0, self.dest_root_crate)
        pref_file.crates = crates
        dest_file = self.dest_serato_dir / pref_file.FILENAME
        pref_file.save(dest_file)
        logger.info(f"copied {dest_file}")

    def _copy_tracks(self) -> set[Path]:
        """Copies each track, and its stems files, to its path on the drive, unless it's there unchanged.

        Returns the paths on the drive of the tracks and stems files it's meant to hold, copied now or before, or whose
        track is missing.
        """
        logger.info("copying files over...")

        not_found: list[Path] = []
        meant_to_hold: set[Path] = set()
        # one each for the library's folders and the drive's, so each folder is listed once, however many of its
        # tracks there are, rather than once for every track
        src_stems, dest_stems = StemsFinder(), StemsFinder()
        # each file on the drive copied once, from the first of the paths that go to it, which differ only in case
        dest_sources: dict[str, str] = {}
        for track_path, dest_relpath in self.dest_paths.items():
            dest_sources.setdefault(dest_relpath, track_path)

        for dest_relpath, track_path in tqdm(dest_sources.items(), desc="Copying tracks", unit="track"):
            src_path = self.local_drive_root / track_path
            dest_path = self.dest_drive_root / dest_relpath
            # kept whether or not it's copied now, as a track missing from the library still is
            meant_to_hold.add(dest_path)
            found = copy_if_changed(src_path, dest_path)
            if not found:
                not_found.append(src_path)

            stems_files = src_stems.find(src_path)
            for stems_file in stems_files:
                stems_dest = dest_path.parent / stems_file.name
                meant_to_hold.add(stems_dest)
                if not copy_if_changed(stems_file, stems_dest):
                    # found just now, so gone since; not counted with the tracks, which it isn't one of
                    logger.error(f"does not exist - {stems_file}")
            if not stems_files and not found:
                # a missing track's file on the drive is kept, so its stems files there are too
                meant_to_hold.update(dest_stems.find(dest_path))

        if dest_sources and len(not_found) == len(dest_sources):
            uniq_dirs = sorted({str((self.local_drive_root / d).parent) for d in self.dest_paths})
            raise FileNotFoundError("none of the tracks were found, in these folders:\n    " + "\n    ".join(uniq_dirs))

        for n in not_found:
            logger.error(f"does not exist - {n}")
        return meant_to_hold

    def _delete_unused_tracks(self, keep: Iterable[Path]):
        """Deletes every file in the drive's tracks folder that isn't in `keep`, and any folder left empty.

        A file or folder it can't delete is logged as an error and left, and the rest are still deleted.
        """
        for path in files_not_in(self.dest_tracks_path, keep):
            logger.info(f"deleting {path}, which no exported crate holds")
            try:
                path.unlink()
            except OSError as e:
                logger.error(f"couldn't delete {path}: {e}")
        remove_empty_folders(self.dest_tracks_path)

    @staticmethod
    def _dest_track_paths(track_paths: list[str], dest_tracks_relpath: StrPath) -> dict[str, str]:
        """Where on the drive each of `track_paths` goes, relative to its root, by its path as Serato stores it.

        Each goes in `dest_tracks_relpath`, unless an earlier one has its filename, when it goes in a subfolder named after
        its own folder. Paths that differ only in case, which Serato keeps as separate tracks, are one file, so they go
        to the same place. Paths and filenames are compared as a drive compares them, ignoring case and Unicode
        normalization.
        """
        # strings, as Serato's stored track paths stay: three Paths per track made this four times slower
        dest_paths: dict[str, str] = {}
        # each path placed, as a drive compares it, with where it goes
        placed: dict[str, str] = {}
        taken: set[str] = set()
        for path in track_paths:
            # a repeat of a path placed already, in any case
            if (dest := placed.get(drive_path_key(path))) is not None:
                dest_paths[path] = dest
                continue
            basename = os.path.basename(path)  # noqa: PTH119
            dest = os.path.join(dest_tracks_relpath, basename)  # noqa: PTH118
            folder = os.path.basename(os.path.dirname(path)) or "_"  # noqa: PTH119, PTH120
            subfolders = itertools.chain([folder], (f"{folder} ({n})" for n in itertools.count(2)))
            while drive_path_key(dest) in taken:
                dest = os.path.join(dest_tracks_relpath, next(subfolders), basename)  # noqa: PTH118
            taken.add(drive_path_key(dest))
            dest_paths[path] = placed[drive_path_key(path)] = dest
        return dest_paths

    @staticmethod
    def _with_parent_crates(names: Iterable[str]) -> set[str]:
        """`names`, and the names of every crate they're subcrates of, each a regular crate's name on the drive."""
        sep = Crate.SUBCRATE_SEPARATOR
        result: set[str] = set()
        for name in names:
            parts = name.split(sep)
            result.update(sep.join(parts[:i]) for i in range(1, len(parts) + 1))
        return result


# TODO(breaking): remove, as deprecated in favor of Library.find_crate_files
def get_crate_files(pattern: str) -> list[str]:
    """The crate and smart crate files in the default Serato folder whose name matches `pattern`, as `str`s.

    Deprecated, to be removed in the next major version: call `Library().find_crate_files(pattern)` instead, which gives
    `Path`s.
    """
    warn_deprecated(
        "usb_export.get_crate_files is deprecated and will be removed in a future major version, call Library().find_crate_files instead"
    )
    return list(map(str, Library(LOCAL_SERATO_DIR).find_crate_files(pattern)))


def main():
    """The `serato_usb_export` CLI: exports the crates matching the patterns given to a drive, under `Tracks`."""
    # ruff: disable[PLC0415]
    import argparse

    @dataclass
    class Args:
        dest_dir: Path
        source_dir: Path
        crate_matcher: list[str]
        root_crate: str | None
        delete_unused_tracks: bool

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-d",
        "--drive",
        "--drive_dir",
        dest="dest_dir",
        type=Path,
        required=True,
        help='Directory of the destination drive. Example: "E" on Windows, "/Volumes/USB" on macOS',
    )
    parser.add_argument(
        "-s",
        "--source",
        "--source_dir",
        dest="source_dir",
        type=Path,
        required=False,
        default=Path(LOCAL_SERATO_DIR),
        help='The library to export from: its _Serato_ folder, or the drive it\'s on (e.g. "D" on Windows, "/Volumes/Music" on macOS). Defaults to the home library, ~/Music/_Serato_',
    )
    parser.add_argument(
        "-c",
        "--crates",
        "--crate_matcher",
        dest="crate_matcher",
        nargs="+",
        type=str,
        required=True,
        help='Glob or Regex matcher for crate and smartcrate names, without the file extension. Example: "*house*". Can pass multiple to OR them. To copy all, pass "*"',
    )
    parser.add_argument(
        "-r",
        "--root_crate",
        type=str,
        required=False,
        default=None,
        help="Not required, but is very nice when plugging your drive into another DJ's laptop. Sets all crates to be within this crate on the destination drive",
    )
    parser.add_argument(
        "--delete_unused_tracks",
        action="store_true",
        help=f"Delete every other file in the drive's {DEFAULT_DEST_TRACKS_RELPATH} folder, such as tracks since taken out of the crates",
    )
    args = Args(**vars(parser.parse_args()))

    try:
        args.source_dir = find_serato_dir(expand_drive_letter(args.source_dir))
    except FileNotFoundError as e:
        parser.error(str(e))

    library = Library(args.source_dir)
    crate_files: list[Path] = []
    for cm in args.crate_matcher:
        crate_files += library.find_crate_files(cm)

    args.dest_dir = expand_drive_letter(args.dest_dir)

    copy_crates_to_usb(
        library=library,
        crate_files=crate_files,
        dest_drive_root=args.dest_dir,
        dest_root_crate=args.root_crate,
        delete_unused_tracks=args.delete_unused_tracks,
    )
    # ruff: enable[PLC0415]


if __name__ == "__main__":
    main()
