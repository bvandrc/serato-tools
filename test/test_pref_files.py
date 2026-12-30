from pathlib import Path
from unittest import mock

import pytest

from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.shared.serato_process import SeratoRunningWarning

from test.helpers.files import copy_into

# Serato's crate order file, trimmed from a real library's: UTF-16-BE with \n line endings, and a smart crate's
# subcrates separated with ≫≫
ORDER_FILE = Path("test/data/neworder.pref")
# Serato's collapsed crates file, from a real library: a record each for two crates
COLLAPSED_FILE = Path("test/data/collapsed.pref")


@pytest.fixture
def order_file(tmp_path: Path) -> Path:
    """A copy of the order fixture, to change and save."""
    return copy_into(tmp_path, ORDER_FILE)


def saved_lines(path: Path) -> list[str]:
    """The file's lines, decoded as Serato writes it, so a byte out of place fails to decode."""
    return path.read_bytes().decode("utf-16-be").split("\n")


def test_crates_are_the_files_crate_names_in_order():
    assert CrateOrder(ORDER_FILE).crates == [
        "Stems",
        "House & Techno",
        "House & Techno≫≫Disco House",
        "Bass",
        "Bass%%Riddim",
        "Bass≫≫Riddim≫≫Wonky Monxxy Riddim",
        "Pop, Rap, Rock, etc.",
        "Sets",
        "Sets%%Riddim TODO",
        "Sets%%Riddim TODO%%Riddim MIX",
        "All Tagged",
    ]


def test_saving_unchanged_writes_the_same_bytes(tmp_path: Path):
    dest = tmp_path / CrateOrder.FILENAME
    CrateOrder(ORDER_FILE).save(dest)
    assert dest.read_bytes() == ORDER_FILE.read_bytes(), "Serato's line endings kept on every OS"


def test_saving_writes_the_changed_crates_between_the_other_lines(order_file: Path):
    order = CrateOrder(order_file)
    order.crates = ["Sets", "New", "Bass"]
    order.save()

    assert saved_lines(order_file) == ["[begin record]", "[crate]Sets", "[crate]New", "[crate]Bass", "[end record]", ""]


def test_crates_added_to_an_order_with_none_go_after_its_first_line(order_file: Path):
    order = CrateOrder(order_file)
    order.crates = []
    order.save()
    order = CrateOrder(order_file)
    order.crates = ["House"]
    order.save()

    assert saved_lines(order_file) == ["[begin record]", "[crate]House", "[end record]", ""]


def test_while_serato_is_open_loading_warns_and_saving_writes_nothing(order_file: Path, serato_running: mock.Mock):
    serato_running.return_value = True
    with pytest.warns(SeratoRunningWarning, match="loaded"):
        order = CrateOrder(order_file)
    order.crates.reverse()
    with pytest.warns(SeratoRunningWarning, match="didn't save"):
        assert order.save() is False
    serato_running.return_value = False
    assert CrateOrder(order_file).crates == order.crates[::-1], "as it was"
    assert order.save() is True
    assert CrateOrder(order_file).crates == order.crates, "saved once Serato is closed"


def test_collapsed_crates_are_the_files_crate_names():
    assert CollapsedCrates(COLLAPSED_FILE).crates == ["Pop, Rap, Rock, etc.", "Sets"]


def test_saving_unchanged_collapsed_crates_writes_the_same_bytes(tmp_path: Path):
    dest = tmp_path / CollapsedCrates.FILENAME
    CollapsedCrates(COLLAPSED_FILE).save(dest)
    assert dest.read_bytes() == COLLAPSED_FILE.read_bytes()


def test_saving_collapsed_crates_writes_a_record_for_each(tmp_path: Path):
    collapsed_file = copy_into(tmp_path, COLLAPSED_FILE)
    collapsed = CollapsedCrates(collapsed_file)
    collapsed.crates = ["Sets", "New"]
    collapsed.save()

    assert saved_lines(collapsed_file) == [
        "[begin record]",
        "[playlist]Sets",
        "[end record]",
        "[begin record]",
        "[playlist]New",
        "[end record]",
        "",
    ]


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param(["[crate]Sets", ""], id="no record"),
        pytest.param(["[begin record]", "[playlist]Sets", "[end record]"], id="no final newline"),
        pytest.param(["[begin record]", "Sets", "[end record]", ""], id="no crate key"),
        pytest.param(["[begin record]", "[playlist]Sets", "[playlist]Bass", "[end record]", ""], id="two crates"),
    ],
)
def test_collapsed_crates_refuse_a_file_unlike_seratos(tmp_path: Path, lines: list[str]):
    path = tmp_path / CollapsedCrates.FILENAME
    path.write_bytes("\n".join(lines).encode("utf-16-be"))
    with pytest.raises(ValueError, match="not a record per crate"):
        CollapsedCrates(path)
