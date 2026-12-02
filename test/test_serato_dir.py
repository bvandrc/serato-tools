import os

import pytest

from serato_tools.utils.serato_dir import find_serato_dir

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
def test_find_serato_dir_finds_the_library_folder(tmp_dir: str, name: str, given: str):
    mock_files({tmp_dir: [{name: []}]})
    found = find_serato_dir(os.path.join(tmp_dir, given))
    assert os.path.samefile(found, os.path.join(tmp_dir, name))


def test_find_serato_dir_raises_with_no_library_there(tmp_dir: str):
    with pytest.raises(FileNotFoundError, match="no Serato library folder"):
        find_serato_dir(tmp_dir)
