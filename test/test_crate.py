import os
from pathlib import Path

import pytest

from serato_tools.crate import Crate, main
from serato_tools.utils import StrPath

from test.helpers.bin_files import MP3_FILENAMES, TEST_CRATE, TRACKS_DIR
from test.helpers.cli import cli_args
from test.helpers.files import copy_into, mock_files
from test.helpers.platforms import MACOS_ONLY, NOT_MACOS

# the test crate parsed, as its __str__ prints it
TEST_CRATE_TXT_FILE = Path("test/data/crate.txt")


def test_parse():
    crate = Crate(TEST_CRATE)
    assert crate.to_bytes() == TEST_CRATE.read_bytes(), "round-trips byte-exact"
    assert crate.__str__() == TEST_CRATE_TXT_FILE.read_text(encoding="utf-8")


def test_add_tracks():
    crate = Crate(TEST_CRATE)
    expected = TEST_CRATE_TXT_FILE.read_text(encoding="utf-8")

    # as Serato stores a track's path
    RELPATH = f"{TRACKS_DIR}/{MP3_FILENAMES.SOULACYBIN_ZEU}"
    # absolute in this OS's form: C:\Users\... on Windows, /Users/... elsewhere
    crate.add_tracks([os.path.abspath("/" + RELPATH)])
    expected += f"\notrk (Track): [ ptrk (Track Path): {RELPATH} ]"
    assert crate.__str__() == expected, "track added"

    same_track_paths = [os.path.abspath("/" + RELPATH), RELPATH, "/" + RELPATH]
    if os.name == "nt":
        # backslashes are only separators on Windows
        same_track_paths += ["C:\\" + RELPATH.replace("/", "\\"), RELPATH.replace("/", "\\"), "C:/" + RELPATH]
    crate.add_tracks(same_track_paths)
    assert crate.__str__() == expected, "duplicate tracks not added"

    OTHER_RELPATH = f"{TRACKS_DIR}/{MP3_FILENAMES.THUNDERCAT_THEMCHANGES}"
    crate.add_tracks([os.path.abspath("/" + OTHER_RELPATH)])
    expected += f"\notrk (Track): [ ptrk (Track Path): {OTHER_RELPATH} ]"
    assert crate.__str__() == expected, "track added"


def test_add_tracks_skips_a_track_already_there_in_another_case(new_crate: Crate):
    sharp_s = "Stra\N{LATIN SMALL LETTER SHARP S}e.mp3"
    new_crate.add_tracks(["/music/A.mp3", f"/music/{sharp_s}"])
    new_crate.add_tracks(["/MUSIC/a.MP3", "/music/B.mp3", "/music/b.mp3", "/music/STRASSE.mp3"])
    assert new_crate.get_track_relpaths() == ["music/A.mp3", f"music/{sharp_s}", "music/B.mp3", "music/STRASSE.mp3"], (
        "each as first added, and STRASSE added, as filesystems keep it apart from Straße"
    )


@pytest.mark.parametrize(
    "matches", [pytest.param(True, marks=MACOS_ONLY, id="macOS"), pytest.param(False, marks=NOT_MACOS, id="not macOS")]
)
def test_add_tracks_skips_a_track_already_there_in_another_normalization_only_on_macos(new_crate: Crate, matches: bool):
    composed, decomposed = "Caf\N{LATIN SMALL LETTER E WITH ACUTE}.mp3", "Cafe\N{COMBINING ACUTE ACCENT}.mp3"
    new_crate.add_tracks([f"/music/{composed}"])
    new_crate.add_tracks([f"/music/{decomposed}"])
    assert new_crate.get_track_relpaths() == [f"music/{composed}"] + ([] if matches else [f"music/{decomposed}"])


def test_add_tracks_from_dir(new_crate: Crate, tmp_path: Path):
    music = tmp_path / "Music"
    # a hidden file, which isn't a track any more than the subfolder is
    a, b, _ = mock_files({music: ["A.mp3", "B.mp3", ".DS_Store", {"Subfolder": []}]})
    in_music = list(map(Crate.get_relative_path, [a, b]))
    elsewhere = Crate.get_relative_path(tmp_path / "Elsewhere.mp3")

    new_crate.add_tracks([elsewhere, a])
    new_crate.add_tracks_from_dir(music)
    assert sorted(new_crate.get_track_relpaths()) == sorted([elsewhere, *in_music]), (
        "the folder's files added, each once"
    )

    new_crate.add_tracks_from_dir(music, replace=True)
    assert sorted(new_crate.get_track_relpaths()) == sorted(in_music), "replace drops the tracks not in the folder"


def test_add_tracks_from_dir_replacing_keeps_a_track_there_in_another_case(new_crate: Crate, tmp_path: Path):
    music = tmp_path / "Music"
    mock_files({music: ["a.mp3"]})
    in_crate = music / "A.MP3"
    new_crate.add_tracks([in_crate])

    new_crate.add_tracks_from_dir(music, replace=True)

    assert new_crate.get_track_relpaths() == [Crate.get_relative_path(in_crate)], "kept, not removed and added again"


def test_saving_needs_the_crate_extension(new_crate: Crate, tmp_path: Path):
    with pytest.raises(ValueError, match=r"should end with \.crate"):
        new_crate.save(tmp_path / "Test.txt")


def test_get_crate_files_lists_a_folders_crates(tmp_path: Path):
    mock_files({tmp_path: ["A.crate", "B.crate", "Smart.scrate", "Notes.txt", {"Sub.crate": []}]})

    paths = Crate.get_crate_files(tmp_path)

    assert sorted(path.name for path in paths) == ["A.crate", "B.crate"], "only this class's crate files"


def test_get_crate_files_of_a_file_is_just_it(tmp_path: Path):
    mock_files({tmp_path: ["A.crate", "B.crate"]})
    file = tmp_path / "A.crate"

    assert Crate.get_crate_files(file) == [file]


def run_cli(*args: StrPath) -> str:
    """Runs `serato_crate` with `args`, and returns what it printed."""
    with cli_args("serato_crate", *args) as stdout:
        main()
    return stdout.getvalue()


def test_cli_lists_a_crates_tracks():
    crate = Crate(TEST_CRATE)
    assert run_cli(TEST_CRATE, "-l").splitlines() == list(map(str, crate.get_track_abspaths())), "absolute paths"
    assert run_cli(TEST_CRATE, "-f").splitlines() == [
        os.path.splitext(os.path.basename(path))[0] for path in crate.get_track_relpaths()
    ], "filenames without their extension"
    assert os.path.splitext(MP3_FILENAMES.TRIPPST_ENLIGHTEN)[0] in run_cli(TEST_CRATE, "-f").splitlines()


def test_cli_prints_each_crate_in_a_folder(tmp_path: Path):
    for name in ["A.crate", "B.crate"]:
        copy_into(tmp_path, TEST_CRATE, name)
    copy_into(tmp_path, TEST_CRATE, "Not A Crate.txt")
    printed = run_cli(tmp_path)
    assert printed.count(str(Crate(TEST_CRATE))) == 2


def test_cli_without_a_crate_lists_the_crates_and_exits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(Crate, "DEFAULT_DIR", tmp_path)
    crate = copy_into(tmp_path, TEST_CRATE)
    with cli_args("serato_crate") as stdout, pytest.raises(SystemExit):
        main()
    assert stdout.getvalue().splitlines() == ["must pass a file or dir, or --all!", f"files in {tmp_path}:", str(crate)]
