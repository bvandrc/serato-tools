import ast
import subprocess
import sys
from pathlib import Path

import pytest

import serato_tools


@pytest.mark.parametrize("name", serato_tools._MODULES)
def test_each_export_is_its_modules_own(name: str):
    exported = getattr(serato_tools, name)
    assert exported is getattr(sys.modules[f"serato_tools.{serato_tools._MODULES[name]}"], name)


def test_type_checkers_see_the_same_exports():
    # the imports under `if TYPE_CHECKING:`, which don't run
    assert serato_tools.__file__ is not None
    tree = ast.parse(Path(serato_tools.__file__).read_text(encoding="utf-8"))
    [type_checking] = [node for node in tree.body if isinstance(node, ast.If)]
    imported = {
        alias.asname: f"{node.module}"
        for node in type_checking.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    assert imported == {name: f"serato_tools.{module}" for name, module in serato_tools._MODULES.items()}


def test_a_name_not_exported_raises():
    with pytest.raises(ImportError, match="cannot import name 'Missing'"):
        from serato_tools import Missing  # noqa: F401  # pyright: ignore[reportAttributeAccessIssue]


def test_importing_the_package_loads_no_module_and_needs_no_extra():
    # a fresh interpreter, with mutagen blocked as if the track_tags extra weren't installed
    code = """if True:
        import sys
        sys.modules["mutagen"] = None
        import serato_tools
        print([name for name in sys.modules if name.startswith("serato_tools.")])
        from serato_tools import Library, copy_crates_to_usb
        try:
            from serato_tools import Track
        except ImportError as error:
            print(error)
    """
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    loaded, error = result.stdout.splitlines()
    assert loaded == "[]"
    assert error == 'Track needs the track_tags extra: pip install "serato-tools[track_tags]"'
