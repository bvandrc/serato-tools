import logging
import platform
import re
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from serato_tools import (
    Crate,
    SeratoInstall,
    SeratoRunningError,
    SeratoRunningWarning,
    allow_serato_running,
    check_serato_closed,
    get_running_seratos,  # the real one, which the running_installs fixture stands in for
    serato_is_running,
)
from serato_tools.shared import serato_process

from test.helpers.serato_apps import make_app


def running(monkeypatch: pytest.MonkeyPatch, *processes: str):
    """Has Serato's processes be `processes`, as the OS lists them."""
    monkeypatch.setattr(serato_process, "_get_serato_processes", lambda: list(processes))


@pytest.mark.skipif(platform.system() not in {"Windows", "Darwin"}, reason="lists processes only where Serato runs")
def test_serato_is_running_lists_this_oss_processes():
    assert serato_is_running() is False, "the process list command runs, and Serato isn't open on a test machine"
    assert get_running_seratos() == [], "and so is none of its installs"


@pytest.mark.parametrize(
    "system, output, is_running",
    [
        pytest.param("Windows", '"Serato DJ Pro.exe","4242","Console","1","512,000 K"', True, id="Pro on Windows"),
        pytest.param("Windows", '"explorer.exe","4242","Console","1","51,000 K"', False, id="closed on Windows"),
        pytest.param(
            "Darwin", "/Applications/Serato DJ Lite.app/Contents/MacOS/Serato DJ Lite", True, id="Lite on macOS"
        ),
        pytest.param("Darwin", "/sbin/launchd", False, id="closed on macOS"),
    ],
)
def test_serato_is_running_finds_serato_among_the_oss_processes(
    monkeypatch: pytest.MonkeyPatch, system: str, output: str, is_running: bool
):
    monkeypatch.setattr(platform, "system", lambda: system)
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: mock.Mock(stdout=f"{output}\n"))
    assert serato_is_running() is is_running


def test_check_serato_closed_raises_while_serato_is_open(serato_running: mock.Mock):
    check_serato_closed()
    serato_running.return_value = True
    with pytest.raises(SeratoRunningError, match="allow_serato_running"):
        check_serato_closed()


@pytest.mark.parametrize(
    "error, logged",
    [
        pytest.param(NotImplementedError("Linux"), False, id="an OS it can't tell on"),
        pytest.param(subprocess.CalledProcessError(1, "ps"), True, id="processes it can't list"),
    ],
)
def test_check_serato_closed_passes_when_it_cant_tell(
    serato_running: mock.Mock, caplog: pytest.LogCaptureFixture, error: Exception, logged: bool
):
    serato_running.side_effect = error
    with caplog.at_level(logging.WARNING):
        check_serato_closed()
    assert ("couldn't tell whether Serato is open" in caplog.text) is logged


def test_allow_serato_running_passes_without_listing_processes(serato_running: mock.Mock):
    serato_running.return_value = True
    with allow_serato_running():
        check_serato_closed()
    assert serato_running.call_count == 0
    with pytest.raises(SeratoRunningError):
        check_serato_closed()


PRO_4, PRO_3 = SeratoInstall("Serato DJ Pro", "4.0.10.213"), SeratoInstall("Serato DJ Pro", "3.3.5.12")
LITE_3 = SeratoInstall("Serato DJ Lite", "3.3.5.12")


@pytest.mark.parametrize(
    "processes, installs, expected",
    [
        pytest.param(["Serato DJ Pro.exe"], [PRO_4, LITE_3], [PRO_4], id="Pro open, Lite installed too"),
        pytest.param(["Serato DJ Lite.exe"], [PRO_4, LITE_3], [LITE_3], id="Lite open, Pro installed too"),
        # Windows names only the open app, not which of its installs it is
        pytest.param(["Serato DJ Pro.exe"], [PRO_4, PRO_3], [PRO_4, PRO_3], id="two installs of the open app"),
        pytest.param([], [PRO_4, LITE_3], [], id="neither open"),
    ],
)
def test_running_seratos_on_windows_are_the_open_apps_installs(
    monkeypatch: pytest.MonkeyPatch,
    on_windows: mock.Mock,
    processes: list[str],
    installs: list[SeratoInstall],
    expected: list[SeratoInstall],
):
    running(monkeypatch, *processes)
    on_windows.return_value = installs
    assert sorted(get_running_seratos(), key=repr) == sorted(expected, key=repr)


def test_running_seratos_on_macos_is_the_open_app(monkeypatch: pytest.MonkeyPatch, on_macos: Path, tmp_path: Path):
    make_app(on_macos, "Serato DJ Pro.app", "Serato DJ Pro", "4.0.10")
    # an older copy, open from outside the apps folders
    old = make_app(tmp_path, "Serato DJ Pro 3.app", "Serato DJ Pro", "3.3.5")
    running(monkeypatch, str(old / "Contents" / "MacOS" / "Serato DJ Pro"))
    assert get_running_seratos() == [SeratoInstall("Serato DJ Pro", "3.3.5")]


@pytest.mark.parametrize(
    "seratos, saves_when",
    [
        pytest.param([PRO_4], "a few seconds after each change made in it", id="Serato 4"),
        pytest.param([PRO_3, LITE_3], "when it closes", id="Serato 3"),
        pytest.param([PRO_4, PRO_3], BOTH := "(Serato 4) or when it closes (Serato 3)", id="either"),
        pytest.param([], BOTH, id="unknown"),
    ],
)
def test_messages_say_when_the_open_serato_saves(
    serato_running: mock.Mock,
    running_installs: mock.Mock,
    new_crate: Crate,
    seratos: list[SeratoInstall],
    saves_when: str,
):
    check_serato_closed()
    assert running_installs.call_count == 0, "its installs are looked up only once Serato is found open"
    serato_running.return_value, running_installs.return_value = True, seratos
    with pytest.raises(SeratoRunningError, match=re.escape(saves_when)):
        check_serato_closed()
    with pytest.warns(SeratoRunningWarning, match=re.escape(saves_when)):
        new_crate.save()


def test_messages_say_both_when_the_open_seratos_installs_cant_be_listed(
    serato_running: mock.Mock, running_installs: mock.Mock
):
    serato_running.return_value = True
    running_installs.side_effect = OSError("no registry")
    with pytest.raises(SeratoRunningError, match=re.escape("(Serato 4) or when it closes (Serato 3)")):
        check_serato_closed()
