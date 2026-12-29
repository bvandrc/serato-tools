"""Running a console script with a command line."""

import contextlib
import io
from collections.abc import Callable, Iterator
from unittest import mock

from serato_tools.utils import StrPath


@contextlib.contextmanager
def cli_args(*argv: StrPath) -> Iterator[io.StringIO]:
    """Runs the block with `argv` as the command line, collecting what it prints to stdout in the given StringIO.

    What it prints to stderr, such as argparse's errors, is dropped.
    """
    stdout = io.StringIO()
    with (
        mock.patch("sys.argv", list(map(str, argv))),
        contextlib.redirect_stdout(stdout),
        contextlib.redirect_stderr(io.StringIO()),
    ):
        yield stdout


def cli_output(main: Callable[[], object], *argv: StrPath) -> str:
    """Runs `main` with `argv` as the command line, and returns what it printed to stdout."""
    with cli_args(*argv) as stdout:
        main()
    return stdout.getvalue()
