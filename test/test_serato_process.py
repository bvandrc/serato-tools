import platform

import pytest

from serato_tools.utils.serato_process import serato_is_running


@pytest.mark.skipif(platform.system() not in {"Windows", "Darwin"}, reason="lists processes only where Serato runs")
def test_serato_is_running_lists_this_oss_processes():
    assert serato_is_running() is False, "the process list command runs, and Serato isn't open on a test machine"
