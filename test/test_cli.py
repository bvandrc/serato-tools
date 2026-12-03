from pathlib import Path
from unittest import mock

import pytest

from serato_tools.track_autotags import TrackAutotags
from serato_tools.utils import cli
from serato_tools.utils.cli import (
    ArgumentParser,
    expand_drive_letter,
    open_tag_file_or_data,
    save_tag_file_or_data,
)

from test.helpers.files import copy_into
from test.helpers.track_tags import DATA_FILES, GEOB_DATA, TEST_MP3


@pytest.mark.parametrize("tag_class", GEOB_DATA, ids=lambda cls: cls.__name__)
def test_open_tag_file_or_data_reads_an_audio_file_or_the_tags_own_bytes(tag_class):
    data_file = GEOB_DATA[tag_class]
    tags = open_tag_file_or_data(tag_class, data_file)
    assert tags.tagfile is None, "read as bytes"
    assert tags._raw_data == data_file.read_bytes()
    assert open_tag_file_or_data(tag_class, TEST_MP3).tagfile is not None, "read as audio"


def test_save_tag_file_or_data_writes_a_changed_data_file_back(tmp_path: Path):
    data_file = copy_into(tmp_path, DATA_FILES.AUTOTAGS, "Serato Autotags.octet-stream")
    tags = open_tag_file_or_data(TrackAutotags, data_file)
    assert save_tag_file_or_data(tags, data_file) is False, "unchanged"
    tags.set(bpm=128)
    assert save_tag_file_or_data(tags, data_file) is True
    assert TrackAutotags(data_file.read_bytes()).bpm == 128


def test_save_tag_file_or_data_saves_an_audio_file(mp3: Path):
    tags = open_tag_file_or_data(TrackAutotags, mp3)
    tags.set(bpm=128)
    assert save_tag_file_or_data(tags, mp3) is True
    assert TrackAutotags(mp3).bpm == 128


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
    """A parser with an option added with hyphens, one with underscores, and a positional."""
    parser = ArgumentParser()
    parser.add_argument("--hyphen-option", action="store_true")
    parser.add_argument("--underscore_option")
    parser.add_argument("rest", nargs="*")
    return parser


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["--hyphen-option", "--underscore_option", "A"], id="as added"),
        pytest.param(["--hyphen_option", "--underscore-option", "A"], id="the other way"),
        pytest.param(["--hyphen_option", "--underscore-option=A"], id="with its value after ="),
        pytest.param(["--hyphen_opt", "--underscore-opt", "A"], id="abbreviated"),
    ],
)
def test_parser_takes_options_with_hyphens_or_underscores(parser: ArgumentParser, argv: list[str]):
    args = parser.parse_args(argv)
    assert args.hyphen_option is True
    assert args.underscore_option == "A"
    assert args.rest == []


def test_parser_leaves_values_spelled_as_given(parser: ArgumentParser):
    args = parser.parse_args(["--underscore-option=a-b_c", "x_y-z", "--", "--hyphen_option"])
    assert args.underscore_option == "a-b_c"
    assert args.rest == ["x_y-z", "--hyphen_option"], "a positional, and anything after --, as given"
    assert args.hyphen_option is False
