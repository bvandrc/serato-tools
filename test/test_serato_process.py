import platform
import subprocess
from unittest import mock

import pytest

from serato_tools.utils.serato_process import serato_is_running

# what each OS's process list prints, a line per process: tasklist's CSV on Windows, and each executable's path on macOS
WINDOWS_PROCESSES = [
    '"System Idle Process","0","Services","0","8 K"',
    '"explorer.exe","5432","Console","1","120,404 K"',
]
MACOS_PROCESSES = [
    "/sbin/launchd",
    "/System/Library/CoreServices/Finder.app/Contents/MacOS/Finder",
]


def processes_run(system: str, processes: list[str]):
    """Runs serato_is_running() as on `system`, listing `processes`, giving its result and the mocked subprocess.run."""
    output = subprocess.CompletedProcess(args=[], returncode=0, stdout="\n".join(processes))
    with (
        mock.patch("serato_tools.utils.serato_process.platform.system", return_value=system),
        mock.patch("serato_tools.utils.serato_process.subprocess.run", return_value=output) as run,
    ):
        return serato_is_running(), run


@pytest.mark.parametrize(
    "system, processes, running",
    [
        ("Windows", [*WINDOWS_PROCESSES, '"Serato DJ Pro.exe","9876","Console","1","812,332 K"'], True),
        ("Windows", [*WINDOWS_PROCESSES, '"Serato DJ Lite.exe","9876","Console","1","812,332 K"'], True),
        ("Windows", WINDOWS_PROCESSES, False),
        ("Darwin", [*MACOS_PROCESSES, "/Applications/Serato DJ Pro.app/Contents/MacOS/Serato DJ Pro"], True),
        ("Darwin", [*MACOS_PROCESSES, "/Applications/Serato DJ Lite.app/Contents/MacOS/Serato DJ Lite"], True),
        ("Darwin", MACOS_PROCESSES, False),
    ],
)
def test_serato_is_running_finds_serato_dj_in_the_process_list(system: str, processes: list[str], running: bool):
    result, run = processes_run(system, processes)
    assert result is running
    assert run.call_args.args[0][0] == ("tasklist" if system == "Windows" else "ps"), "lists processes as the OS does"


def test_serato_is_running_is_false_on_linux_without_listing_processes():
    result, run = processes_run("Linux", [])
    assert result is False
    run.assert_not_called()


@pytest.mark.skipif(platform.system() not in {"Windows", "Darwin"}, reason="lists processes only where Serato runs")
def test_serato_is_running_lists_this_oss_processes():
    assert serato_is_running() is False, "the process list command runs, and Serato isn't open on a test machine"
