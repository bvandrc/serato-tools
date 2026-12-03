"""Whether Serato is open, found in the OS's process list, and the check every save of a library file makes with it.

Serato keeps the library in memory and writes its database, crates, and pref files when it closes, over any changes
saved to them meanwhile. So every save of one (`SeratoBinFile.save`, the pref files' `save`) raises
`SeratoRunningError` while Serato is open, unless inside `allow_serato_running()`.
"""

import platform
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from serato_tools.utils import logger


class SeratoRunningError(RuntimeError):
    """Raised by a save of a library file while Serato is open, which would write over it when it closes."""


def serato_is_running() -> bool:
    """Whether Serato DJ Pro or Lite is open, which saves its library when it closes, over any changes saved meanwhile.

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
    """How saves inside an `allow_serato_running()` or `serato_checked_once()` block check for Serato."""

    allowed: bool = False
    checked: bool = False


# the innermost block's scope, or None outside any, where every check lists the processes. A ContextVar rather than a
# global, so a block covers only its own thread's saves.
_scope: ContextVar[_CheckScope | None] = ContextVar("serato_check_scope", default=None)


def check_serato_closed():
    """Raises `SeratoRunningError` if Serato is open, as every save of a library file does before writing.

    Does nothing inside `allow_serato_running()`, or inside `serato_checked_once()` once a check there passed. Lists the
    processes otherwise (see `serato_is_running`), except off Windows and macOS, where it can't tell, so passes. If the
    processes can't be listed, it logs a warning and passes, rather than stop every save.
    """
    scope = _scope.get()
    if scope is not None and (scope.allowed or scope.checked):
        return
    try:
        running = serato_is_running()
    except NotImplementedError:
        return
    except (OSError, subprocess.CalledProcessError) as e:
        logger.warning(f"couldn't tell whether Serato is open, so saving anyway: {e}")
        return
    if running:
        raise SeratoRunningError(
            "Serato is open, and saves its library when it closes, over this save: close Serato first, or save inside"
            " serato_tools.utils.serato_process.allow_serato_running() to save anyway"
        )
    if scope is not None:
        scope.checked = True


@contextmanager
def allow_serato_running() -> Generator[None]:
    """Lets saves inside the block write while Serato is open, rather than raise `SeratoRunningError`.

    For a file Serato doesn't write over, or a change you'll redo in Serato. Covers only this thread's saves.
    """
    token = _scope.set(_CheckScope(allowed=True))
    try:
        yield
    finally:
        _scope.reset(token)


@contextmanager
def serato_checked_once() -> Generator[None]:
    """Checks for Serato only at the block's first save (or `check_serato_closed()`), rather than at each one.

    For a run of saves, each of which would otherwise list the processes. A block inside another shares its check.
    `Library.save()` and `Library.batch()` use one.
    """
    if _scope.get() is not None:
        yield
        return
    token = _scope.set(_CheckScope())
    try:
        yield
    finally:
        _scope.reset(token)
