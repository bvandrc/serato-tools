"""What the CLIs share: their argument parser, and taking a drive."""

import argparse
import platform
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any, override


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
        for i, arg in enumerate(args[:end]):
            if arg.startswith("--"):
                # only the option's name, not a value after =
                name, sep, value = arg.partition("=")
                args[i] = "--" + name[2:].replace("-", "_") + sep + value
        return super().parse_known_args(args, namespace)
