"""The pref file fixtures, and reading a saved one back."""

from pathlib import Path

# Serato's crate order file, trimmed from a real library's: UTF-16-BE with \n line endings, and a smart crate's
# subcrates separated with ≫≫
ORDER_FILE = Path("test/data/neworder.pref")
# Serato's collapsed crates file, from a real library: a record each for two crates, Pop, Rap, Rock, etc. and Sets
COLLAPSED_FILE = Path("test/data/collapsed.pref")


def pref_file_lines(path: Path) -> list[str]:
    """The order or collapsed file's lines, decoded as Serato writes it, so a byte out of place fails to decode."""
    return path.read_bytes().decode("utf-16-be").split("\n")
