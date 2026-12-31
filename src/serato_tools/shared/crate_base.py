# This is from this repo: https://github.com/sharst/seratopy
"""What crates and smart crates share: their file extension and folder, track paths, and how they print."""

import os
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar, Self

from serato_tools.shared.bin_file_base import SeratoBinFile
from serato_tools.utils import StrPath
from serato_tools.utils.files import path_match_key


class CrateBase(SeratoBinFile):
    """A crate or smart crate file: a list of track paths, which subclasses give an `EXTENSION` and a `LIB_DIR`."""

    EXTENSION: str
    SUBCRATE_SEPARATOR: str
    """What joins a subcrate's name to its parents' before it, in its filename and Serato's pref files."""
    LIB_DIR: Path
    DEFAULT_DIR: Path
    TRACK_PATH_FIELD = SeratoBinFile.Fields.TRACK_PATH

    # the sort and columns Serato gives a new crate or smart crate, which follow the version (and a smart crate's
    # settings) in each one's DEFAULT_ENTRIES
    DEFAULT_VIEW_ENTRIES: ClassVar[SeratoBinFile.EntryList] = [
        (
            SeratoBinFile.Fields.SORTING,
            [(SeratoBinFile.Fields.COLUMN_NAME, "key"), (SeratoBinFile.Fields.REVERSE_ORDER, False)],
        ),
        *(
            (
                SeratoBinFile.Fields.COLUMN,
                [(SeratoBinFile.Fields.COLUMN_NAME, column), (SeratoBinFile.Fields.COLUMN_WIDTH, "0")],
            )
            for column in ("song", "playCount", "artist", "bpm", "key", "album", "length", "comment", "added")
        ),
    ]

    def _stringify_entry(self, entry: SeratoBinFile.EntryFull, indent: int = 0) -> str:
        _field, _fieldname, value = entry
        return self._stringify_entries(value, indent) if isinstance(value, list) else str(value)

    def _stringify_entries(self, entries: Iterable[SeratoBinFile.EntryFull], indent: int = 0) -> str:
        lines: list[str] = []

        for field, fieldname, value in entries:
            if isinstance(value, list):
                field_lines = [
                    f"[ {entry[0]} ({entry[1]}): {self._stringify_entry(entry, indent + 1)} ]" for entry in value
                ]
                print_val = ", ".join(field_lines)
            else:
                print_val = str(value)
            lines.append(f"{field} ({fieldname}): {print_val}")

        return "\n".join(lines)

    def print_track_paths(self, filenames_only: bool = False):
        """Prints each track's absolute path, or with `filenames_only`, its filename without the extension."""
        track_paths = self.get_track_abspaths()
        print(*(t.stem if filenames_only else t for t in track_paths), sep="\n")  # noqa: T201

    def save(self, file: StrPath | None = None, force: bool = False) -> bool:
        """As `SeratoBinFile.save`, but raises ValueError if `file` doesn't end with this class's `EXTENSION`."""
        path = self.filepath if file is None else Path(file)
        if path.suffix != self.EXTENSION:
            raise ValueError(f"file should end with {self.EXTENSION}: {path}")
        return super().save(path, force)

    def add_tracks(self, filepaths: Iterable[StrPath]):
        """Adds the tracks not already in the crate. Filepaths must include the containing dir.

        A track already in the crate in another case or Unicode normalization isn't added again, as `remove_tracks`
        matches paths.

        A track the library doesn't have isn't added to `database V2`: Serato 4 adds it to its own library on opening,
        but writes it to `database V2` only after a change made in Serato, so `Library`'s methods don't find it until
        then.
        """
        # build the existing-path set once: checking get_track_relpaths() per added file costs a pass over
        # the whole crate per file
        existing = set(map(path_match_key, self.get_track_relpaths()))
        for filepath in filepaths:
            relpath = self.get_relative_path(filepath)
            if (key := path_match_key(relpath)) not in existing:
                self._entries.append((CrateBase.Fields.TRACK, [(CrateBase.Fields.TRACK_PATH, relpath)]))
                existing.add(key)

    def add_tracks_from_dir(self, dir: StrPath, replace: bool = False):  # noqa: A002
        """Adds every file directly in `dir` but hidden ones, such as `.DS_Store`; with `replace`, first removes every
        track that isn't one of them.

        As with `add_tracks`, a track the library doesn't have isn't added to `database V2`.
        """
        dir_tracks = [
            self.get_relative_path(path)
            for path in Path(dir).iterdir()
            # not a subfolder, which isn't a track
            if not path.name.startswith(".") and path.is_file()
        ]

        if replace:
            # one filter pass instead of a full scan per removed track; matched as add_tracks matches them, so a track
            # in the crate in another case or Unicode normalization is kept rather than removed and added again
            dir_track_set = set(map(path_match_key, dir_tracks))
            self._filter_entry_lists(
                CrateBase.Fields.TRACK, lambda value: path_match_key(self._get_track_relpath(value)) in dir_track_set
            )

        self.add_tracks(dir_tracks)

    @classmethod
    def new(cls, file: StrPath) -> Self:
        """A new, empty crate at `file`, with the sort and columns Serato gives one, which `save()` creates.

        Raises FileExistsError if `file` already exists, rather than replace it on save.
        """
        return cls(file, _new=True)

    @classmethod
    def get_crate_files(cls, file_or_dir: StrPath | None = None) -> list[Path]:
        """This class's crate files directly in `file_or_dir`, or just `file_or_dir` if it's a file.

        Defaults to this class's folder in the default library (`DEFAULT_DIR`). Raises FileNotFoundError if
        `file_or_dir` doesn't exist.
        """
        path = Path(cls.DEFAULT_DIR if file_or_dir is None else file_or_dir)
        if path.is_dir():
            # normpath, which unlike Path collapses "..", for the same paths the crates were always listed by
            return [
                crate
                for crate in Path(os.path.normpath(path)).iterdir()
                if crate.is_file() and crate.suffix == cls.EXTENSION
            ]
        if path.is_file():
            return [path]
        raise FileNotFoundError(f"does not exist: {path}")
