from pathlib import Path
from unittest import mock

import pytest

from serato_tools.utils import cli
from serato_tools.utils.cli import (
    ArgumentParser,
    expand_drive_letter,
)


@pytest.mark.parametrize(
    "given, system, root",
    [
        pytest.param("D", "Windows", "D:\\", id="a drive letter on Windows"),
        pytest.param("D:\\", "Windows", "D:\\", id="a drive root on Windows"),
        pytest.param("D:\\Music\\_Serato_", "Windows", "D:\\Music\\_Serato_", id="a folder in subfolders on Windows"),
        pytest.param("Music", "Windows", "Music", id="a relative folder on Windows"),
        pytest.param("D", "Darwin", "D", id="a one-letter folder elsewhere"),
        pytest.param("/Volumes/USB", "Darwin", "/Volumes/USB", id="a drive's folder"),
        pytest.param("/Users/me/Music/_Serato_", "Darwin", "/Users/me/Music/_Serato_", id="a folder in subfolders"),
    ],
)
def test_expand_drive_letter_takes_a_bare_letter_as_its_drive_root_on_windows(given: str, system: str, root: str):
    with mock.patch.object(cli.platform, "system", return_value=system):
        assert expand_drive_letter(Path(given)) == Path(root)


@pytest.fixture
def parser() -> ArgumentParser:
    """A parser with a flag, an option taking a value, and a positional, the options added with underscores."""
    parser = ArgumentParser()
    parser.add_argument("--a_flag", action="store_true")
    parser.add_argument("--an_option")
    parser.add_argument("rest", nargs="*")
    return parser


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["--a_flag", "--an_option", "A"], id="with underscores"),
        pytest.param(["--a-flag", "--an-option", "A"], id="with hyphens"),
        pytest.param(["--a-flag", "--an-option=A"], id="with its value after ="),
    ],
)
def test_parser_takes_options_with_hyphens_or_underscores(parser: ArgumentParser, argv: list[str]):
    args = parser.parse_args(argv)
    assert args.a_flag is True
    assert args.an_option == "A"
    assert args.rest == []


def test_parser_leaves_values_spelled_as_given(parser: ArgumentParser):
    args = parser.parse_args(["--an-option=a-b_c", "x-y", "--", "--a-flag"])
    assert args.an_option == "a-b_c"
    assert args.rest == ["x-y", "--a-flag"], "a positional, and anything after --, as given"
    assert args.a_flag is False
