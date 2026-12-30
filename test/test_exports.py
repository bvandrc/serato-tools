import ast
import subprocess
import sys
from pathlib import Path

import pytest


def test_the_package_imports_without_the_track_tags_extra():
    # a fresh interpreter, with mutagen blocked as if the extra weren't installed
    code = """if True:
        import sys
        sys.modules["mutagen"] = None
        from serato_tools import Library
        print(Library.__name__)
    """
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "Library"


@pytest.mark.parametrize("path", sorted(Path("src/serato_tools/utils").glob("*.py")), ids=lambda path: path.name)
def test_utils_imports_nothing_else_of_the_packages(path: Path):
    imported = [
        name
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, (ast.Import, ast.ImportFrom))
        # `from serato_tools import shared` names what it imports after the module
        for name in (
            [f"{node.module}.{alias.name}" for alias in node.names]
            if isinstance(node, ast.ImportFrom)
            else [alias.name for alias in node.names]
        )
    ]
    outside = [n for n in imported if n.split(".")[0] == "serato_tools" and not n.startswith("serato_tools.utils.")]
    assert outside == [], "general helpers, which the Serato-specific code is built on, not the reverse"
