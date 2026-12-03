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
    words, whichever the option was added with.

    `--delete-orphaned-stems` and `--delete_orphaned_stems` give the same option, as does an abbreviation of either
    (`--delete_orph`). Help and errors show the option as it was added.
    """

    @override
    def parse_known_args(  # pyright: ignore[reportIncompatibleMethodOverride]  # one signature for typeshed's overloads
        self, args: Iterable[str] | None = None, namespace: Any = None
    ) -> tuple[Any, list[str]]:
        args = sys.argv[1:] if args is None else list(args)
        long_options = [option for action in self._actions for option in action.option_strings if option[:2] == "--"]
        respelled: list[str] = []
        for i, arg in enumerate(args):
            if arg == "--":
                # everything after it is positional, even what looks like an option
                respelled.extend(args[i:])
                break
            respelled.append(_respell_option(arg, long_options) if arg[:2] == "--" else arg)
        return super().parse_known_args(respelled, namespace)


def _respell_option(arg: str, long_options: list[str]) -> str:
    """`arg`, a long option on the command line, with its name spelled as the parser's option it names, if one does."""
    name, sep, value = arg.partition("=")
    key = _hyphenated(name)
    exact = [option for option in long_options if _hyphenated(option) == key]
    # an abbreviation takes the spelling of the options it can abbreviate, which are the same length up to its end;
    # left as it is if they're spelled differently there, for argparse to match or reject
    spellings = {option[: len(name)] for option in exact or long_options if _hyphenated(option).startswith(key)}
    return spellings.pop() + sep + value if len(spellings) == 1 else arg


def _hyphenated(option: str) -> str:
    return option.replace("_", "-")
