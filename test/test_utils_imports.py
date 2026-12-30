from pathlib import Path

import pytest


@pytest.mark.parametrize("path", sorted(Path("src/serato_tools/utils").glob("*.py")), ids=lambda path: path.name)
def test_utils_imports_nothing_else_of_the_packages(path: Path):
    lines = map(str.strip, path.read_text(encoding="utf-8").splitlines())
    imports = [line for line in lines if line.startswith(("from serato_tools", "import serato_tools"))]
    outside = [
        line for line in imports if not line.startswith(("from serato_tools.utils", "import serato_tools.utils"))
    ]
    assert outside == [], "general helpers, which the Serato-specific code is built on, not the reverse"
