"""Whether Serato is open, found in the OS's process list, and the check every save of a library file makes with it.

Serato keeps the library in memory and writes its database, crates, and pref files over any changes saved to them
meanwhile: Serato 4 a few seconds after each change made in it, while still open, and Serato 3 when it closes. So while
Serato is open, a save of one (`SeratoBinFile.save`, the pref files' `save`) is skipped with a `SeratoRunningWarning`,
keeping its changes to save once Serato is closed, and loading one warns too.
`Library`'s methods that change track files, and `find_missing`, raise `SeratoRunningError` instead, before changing
anything. `allow_serato_running()` lets them all go ahead. The USB export doesn't check, since Serato never writes to a
drive.
"""

import platform
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from serato_tools.utils import logger


class SeratoRunningError(RuntimeError):
    """Raised, before changing anything, by an operation that changes the library while Serato is open, which would
    write over it."""


class SeratoRunningWarning(UserWarning):
    """Warned by a save of a library file skipped while Serato is open, and by a load of one while Serato is open."""


def serato_is_running() -> bool:
    """Whether Serato DJ Pro or Lite is open, which saves its library over any changes saved meanwhile.

    It stays True for a few seconds after Serato's window closes, while Serato saves the library, so a script waiting
    for Serato to close should wait until this returns False.

    Lists the running processes, taking about 50 ms on Windows. Raises `NotImplementedError` on any other OS, where it
    can't tell (Serato could run under Wine), and `OSError` or `subprocess.CalledProcessError` if the processes can't be
    listed.
    """
    # each found on PATH, as on every Windows and macOS install
    match platform.system():
        case "Windows":
            command = ["tasklist", "/FO", "CSV", "/NH"]
        case "Darwin":
            command = ["ps", "-A", "-o", "comm="]
        case system:
            raise NotImplementedError(f"can't tell whether Serato is open on {system or 'this OS'}")
    # errors="replace": tasklist writes in the console's code page, which may not be the locale's that text=True decodes
    # with, and a garbled character elsewhere can't change whether "serato dj" is in the list
    processes = subprocess.run(command, capture_output=True, text=True, errors="replace", check=True).stdout
    # an executable's name on Windows ("Serato DJ Pro.exe"), and its path on macOS (".../MacOS/Serato DJ Lite")
    return "serato dj" in processes.casefold()


@dataclass
class _CheckScope:
    """How saves inside an `allow_serato_running()` or `_serato_checked_once()` block check for Serato."""

    allowed: bool = False
    # whether the block's first check found Serato open; None until then
    running: bool | None = None


# the innermost block's scope, or None outside any, where every check lists the processes. A ContextVar rather than a
# global, so a block covers only its own thread's saves.
_scope: ContextVar[_CheckScope | None] = ContextVar("serato_check_scope", default=None)


def check_serato_closed():
    """Raises `SeratoRunningError` if Serato is open, as `Library`'s methods that change track files do before starting.

    Passes inside `allow_serato_running()`, and within one of `Library`'s calls gives the call's first answer again.
    Lists the processes otherwise (see `serato_is_running`), except off Windows and macOS, where it can't tell, so
    passes. If the processes can't be listed, it logs a warning and passes, rather than stop every save.
    """
    scope = _scope.get()
    if scope is not None and scope.allowed:
        return
    if scope is not None and scope.running is not None:
        running = scope.running
    else:
        running = _list_processes()
        if scope is not None:
            scope.running = running
    if running:
        raise SeratoRunningError(
            "Serato is open, and saves its library over any change made now: close Serato first, or work inside"
            " serato_tools.utils.serato_process.allow_serato_running() to go ahead anyway"
        )


def _list_processes() -> bool:
    """Whether Serato is open, as `serato_is_running` says, or False where it can't tell."""
    try:
        return serato_is_running()
    except NotImplementedError:
        return False
    except (OSError, subprocess.CalledProcessError) as e:
        logger.warning(f"couldn't tell whether Serato is open, so going ahead: {e}")
        return False


@contextmanager
def allow_serato_running() -> Generator[None]:
    """Lets loads, saves, and `Library`'s methods inside the block go ahead while Serato is open, without warning.

    For a file Serato doesn't write over, or a change you'll redo in Serato. Covers only this thread's.
    """
    token = _scope.set(_CheckScope(allowed=True))
    try:
        yield
    finally:
        _scope.reset(token)


@contextmanager
def _serato_checked_once() -> Generator[None]:
    """Lists the processes only at the block's first check, and gives its answer to every other check in the block.

    For a run of loads or saves, each of which would otherwise list the processes. A block inside another shares its
    answer. `Library` uses one wherever it loads or saves many files.
    """
    if _scope.get() is not None:
        yield
        return
    token = _scope.set(_CheckScope())
    try:
        yield
    finally:
        _scope.reset(token)
