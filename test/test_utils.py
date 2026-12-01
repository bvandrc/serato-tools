import importlib
import sys

import pytest


@pytest.mark.parametrize(
    "module, name", [("bin_file_base", "SeratoBinFile"), ("crate_base", "CrateBase"), ("track_tags", "SeratoGeobTag")]
)
def test_a_base_module_still_imports_from_utils_with_a_deprecation_warning(module, name, monkeypatch):
    new_module = importlib.import_module(f"serato_tools.base.{module}")
    old_name = f"serato_tools.utils.{module}"
    # imported afresh, since a module warns only when it first loads
    monkeypatch.delitem(sys.modules, old_name, raising=False)

    with pytest.warns(DeprecationWarning, match=f"import from serato_tools.base.{module}") as warned:
        # __import__ rather than importlib.import_module, whose own frame would be the one warned at
        old_module = __import__(old_name, fromlist=[name])

    assert getattr(old_module, name) is getattr(new_module, name)
    assert warned[0].filename == __file__, "the warning points at the code importing the old module"
