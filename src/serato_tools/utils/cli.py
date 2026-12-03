"""What the CLIs share: their argument parser, reading and saving a tag's file, and taking a drive."""

import argparse
import platform
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

from serato_tools.utils import StrPath

if TYPE_CHECKING:
    # only for annotations, so this module doesn't need the track_tags extra (mutagen) to import
    from serato_tools.utils.track_tags import SeratoGeobTag


def open_tag_file_or_data[T: SeratoGeobTag](tag_class: type[T], path: StrPath) -> T:
    """The tag read from `path`, for a CLI: an audio file, or any other file as the tag's own bytes.

    A file of the tag's own bytes is one `serato_tagdump` writes (`Serato Markers2.octet-stream`), or a test fixture.
    Write it back with `save_tag_file_or_data`.
    """
    # imported here, not at the top, so the module imports without the track_tags extra (mutagen)
    from serato_tools.utils.track_tags import TAGFILE_EXTENSIONS  # noqa: PLC0415

    path = Path(path)
    if path.suffix.lower() in TAGFILE_EXTENSIONS:
        return tag_class(path)
    return tag_class(path.read_bytes())


def save_tag_file_or_data(tag: "SeratoGeobTag", path: StrPath) -> bool:
    """Saves a tag `open_tag_file_or_data` read from `path`, if it changed, and returns whether it wrote.

    A tag read from an audio file is saved to it; one read from the tag's own bytes writes its bytes back to `path`.
    """
    if tag.tagfile:
        return tag.save()
    if not tag.has_changed:
        return False
    Path(path).write_bytes(tag._raw_data or b"")  # noqa: SLF001  # pyright: ignore[reportPrivateUsage]
    return True


def expand_drive_letter(path: Path) -> Path:
    """`path` as given on the command line, with a bare drive letter like "D" taken as that drive's root on Windows."""
    if platform.system() == "Windows" and len(str(path)) == 1:
        return Path(f"{path}:\\")
    return path


class ArgumentParser(argparse.ArgumentParser):
    """The CLIs' argument parser: an `argparse.ArgumentParser` whose long options take hyphens or underscores between
    words.

    Add each option with underscores (`--delete_orphaned_stems`), which `--delete-orphaned-stems` gives too. One added
    with hyphens can't be given at all.
    """

    @override
    def parse_known_args(  # pyright: ignore[reportIncompatibleMethodOverride]  # one signature for typeshed's overloads
        self, args: Iterable[str] | None = None, namespace: Any = None
    ) -> tuple[Any, list[str]]:
        args = sys.argv[1:] if args is None else list(args)
        # up to a `--`, after which everything is positional, even what looks like an option
        end = args.index("--") if "--" in args else len(args)
        args[:end] = map(_with_underscores, args[:end])
        return super().parse_known_args(args, namespace)


def _with_underscores(arg: str) -> str:
    """`arg` from the command line, with a long option's name spelled with underscores rather than hyphens."""
    if not arg.startswith("--"):
        return arg
    name, sep, value = arg.partition("=")
    return "--" + name[2:].replace("-", "_") + sep + value
