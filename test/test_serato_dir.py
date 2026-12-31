import platform
from pathlib import Path

import pytest

from serato_tools import containing_serato_dir, find_serato_dir
from serato_tools.shared.serato_dir import get_settings_dir

from test.helpers.files import mock_files


@pytest.mark.parametrize(
    "name, given",
    [
        pytest.param("_Serato_", "_Serato_", id="the folder itself"),
        pytest.param("_serato_", "_serato_", id="the folder itself, named in another case"),
        pytest.param("_Serato_", "", id="the drive or folder it's in"),
        pytest.param("Music/_Serato_", "Music/_Serato_", id="the folder itself, in a subfolder"),
        pytest.param("Music/_Serato_", "Music", id="the subfolder it's in"),
    ],
)
def test_find_serato_dir_finds_the_library_folder(tmp_path: Path, name: str, given: str):
    mock_files({tmp_path: [{name: []}]})
    found = find_serato_dir(tmp_path / given)
    assert found.samefile(tmp_path / name)


def test_find_serato_dir_raises_with_no_library_there(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="no Serato library folder"):
        find_serato_dir(tmp_path)


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("_Serato_", id="the folder itself"),
        pytest.param("_Serato_/database V2", id="a file in it"),
        pytest.param("_Serato_/Subcrates/Bass.crate", id="a file in a subfolder of it"),
        pytest.param("_serato_/database V2", id="a file in it, named in another case"),
    ],
)
def test_containing_serato_dir_finds_the_library_folder(tmp_path: Path, path: str):
    serato_dir = tmp_path / Path(path).parts[0]
    assert containing_serato_dir(tmp_path / path) == serato_dir


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("Music/track.mp3", id="a file outside it"),
        pytest.param("_Serato_/../Music/track.mp3", id="a path through it and back out with '..'"),
    ],
)
def test_containing_serato_dir_is_none_outside_a_library(tmp_path: Path, path: str):
    assert containing_serato_dir(tmp_path / path) is None


@pytest.mark.parametrize(
    "system, local_app_data, expected",
    [
        pytest.param("Windows", "Local", "Local/Serato", id="Windows"),
        pytest.param("Windows", None, "home/AppData/Local/Serato", id="Windows, without LOCALAPPDATA"),
        pytest.param("Darwin", None, "home/Library/Application Support/Serato", id="macOS"),
    ],
)
def test_settings_dir_is_the_oss_app_data_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, system: str, local_app_data: str | None, expected: str
):
    monkeypatch.setattr(platform, "system", lambda: system)
    # the home folder's variable on POSIX, and on Windows
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    if local_app_data:
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / local_app_data))
    assert get_settings_dir() == tmp_path / expected
