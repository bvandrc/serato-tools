import logging
import platform
import subprocess
from unittest import mock

import pytest

from serato_tools.utils.serato_process import (
    SeratoRunningError,
    allow_serato_running,
    check_serato_closed,
    serato_checked_once,
    serato_is_running,
)


@pytest.mark.skipif(platform.system() not in {"Windows", "Darwin"}, reason="lists processes only where Serato runs")
def test_serato_is_running_lists_this_oss_processes():
    assert serato_is_running() is False, "the process list command runs, and Serato isn't open on a test machine"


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
    with allow_serato_running(), serato_checked_once():
        check_serato_closed()
    assert serato_running.call_count == 0
    with pytest.raises(SeratoRunningError):
        check_serato_closed()


def test_serato_checked_once_lists_processes_at_its_first_check_only(serato_running: mock.Mock):
    with serato_checked_once():
        assert serato_running.call_count == 0, "not until a check"
        check_serato_closed()
        with serato_checked_once():
            check_serato_closed()
        check_serato_closed()
    assert serato_running.call_count == 1, "once for the block, and the block inside it"
    check_serato_closed()
    assert serato_running.call_count == 2, "checked again after the block"


def test_serato_checked_once_gives_its_first_answer_to_every_check(serato_running: mock.Mock):
    serato_running.return_value = True
    with serato_checked_once():
        for _ in range(2):
            with pytest.raises(SeratoRunningError):
                check_serato_closed()
        serato_running.return_value = False
        with pytest.raises(SeratoRunningError):
            check_serato_closed()
    assert serato_running.call_count == 1
