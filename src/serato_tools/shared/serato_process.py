"""Whether Serato is open, found in the OS's process list, and the check every save of a library file makes with it.

Serato keeps the library in memory and writes its database, crates, and pref files over any changes saved to them
meanwhile:
- Serato 3: when it closes.
- Serato 4: a few seconds after each change made in it, while still open.

So while Serato is open, a save of one (`SeratoBinFile.save`, the pref files' `save`) is skipped with a
`SeratoRunningWarning`, keeping its changes to save once Serato is closed, and loading one warns too.
`Library`'s methods that change track files, and `find_missing`, raise `SeratoRunningError` instead, before changing
anything. `allow_serato_running()` lets them all go ahead. The USB export doesn't check, since Serato never writes to a
drive.
"""

import csv
import platform
import subprocess
from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from serato_tools.shared.serato_install import SeratoInstall, get_installed_seratos, get_mac_install
from serato_tools.utils import logger
from serato_tools.utils.warn import warn_caller


class SeratoRunningError(RuntimeError):
    """Raised, before changing anything, by an operation that changes the library while Serato is open, which would
    write over it."""


class SeratoRunningWarning(UserWarning):
    """Warned by a save of a library file skipped while Serato is open, and by a load of one while Serato is open."""


def _get_serato_processes() -> list[str]:
    """Each open Serato's process: its executable's name on Windows (`Serato DJ Pro.exe`), and its path on macOS
    (`.../Serato DJ Lite.app/Contents/MacOS/Serato DJ Lite`). Raises as `serato_is_running` does."""
    # each found on PATH, as on every Windows and macOS install
    # each command's output, as a process per line
    split_processes: Callable[[list[str]], list[str]]
    match platform.system():
        case "Windows":
            command = ["tasklist", "/FO", "CSV", "/NH"]
            # its first column is the executable's name
            split_processes = lambda lines: [row[0] for row in csv.reader(lines) if row]  # noqa: E731
        case "Darwin":
            command = ["ps", "-A", "-o", "comm="]
            split_processes = list
        case system:
            raise NotImplementedError(f"can't tell whether Serato is open on {system or 'this OS'}")
    # errors="replace": tasklist writes in the console's code page, which may not be the locale's that text=True decodes
    # with, and a garbled character elsewhere can't change whether "serato dj" is in a process's name
    output = subprocess.run(command, capture_output=True, text=True, errors="replace", check=True).stdout
    return [process for process in split_processes(output.splitlines()) if "serato dj" in process.casefold()]


def serato_is_running() -> bool:
    """Whether Serato DJ Pro or Lite is open, which saves its library over any changes saved meanwhile.

    It stays True for a few seconds after Serato's window closes, while Serato saves the library, so a script waiting
    for Serato to close should wait until this returns False.

    Lists the running processes, taking about 50 ms on Windows. Raises `NotImplementedError` on any other OS, where it
    can't tell (Serato could run under Wine), and `OSError` or `subprocess.CalledProcessError` if the processes can't be
    listed.
    """
    return bool(_get_serato_processes())


def get_running_seratos() -> list[SeratoInstall]:
    """The installs the open Serato DJ Pro or Lite could be, empty if none is open.

    Usually one, but more if the open one can't be told apart, or if Pro and Lite are both open:
    - macOS: the app each process runs from, wherever it is.
    - Windows: every install of the open app (see `get_installed_seratos`), since Windows names only the app, not which
      version of it is open.

    Lists the running processes, and on Windows the installed apps too. Raises as `serato_is_running` and
    `get_installed_seratos` do.
    """
    processes = _get_serato_processes()
    if platform.system() == "Darwin":
        # the app the process runs from, wherever it is
        apps = {
            next((parent for parent in Path(process).parents if parent.suffix == ".app"), None) for process in processes
        }
        return [install for app in apps if app is not None and (install := get_mac_install(app)) is not None]
    names = {process.casefold().removesuffix(".exe") for process in processes}
    return [install for install in get_installed_seratos() if install.name.casefold() in names]


def _get_when_serato_saves_warning(seratos: list[SeratoInstall]) -> str:
    """When the open Serato, one of `seratos` (any, if empty), saves its library, as a message says it."""
    majors = {serato.major for serato in seratos}
    # Serato 4 moved the library into a database, which it exports from after each change
    if majors and all(major is not None and major >= 4 for major in majors):
        return "a few seconds after each change made in it"
    if majors and all(major is not None and major < 4 for major in majors):
        return "when it closes"
    return "soon after each change made in it (Serato 4) or when it closes (Serato 3)"


@dataclass
class _CheckScope:
    """How saves inside an `allow_serato_running()` or `_serato_checked_once()` block check for Serato."""

    allowed: bool = False
    # whether the block's first check has run, and its answer (`_get_open_seratos`)
    checked: bool = False
    open_seratos: list[SeratoInstall] | None = None


# the innermost block's scope, or None outside any, where every check lists the processes. A ContextVar rather than a
# global, so a block covers only its own thread's saves.
_scope: ContextVar[_CheckScope | None] = ContextVar("serato_check_scope", default=None)


def check_serato_closed():
    """Raises `SeratoRunningError` if Serato is open, as `Library`'s methods that change track files do before starting.

    Passes inside `allow_serato_running()`, and within one of `Library`'s calls gives the call's first answer again.
    Lists the processes otherwise (see `serato_is_running`), except off Windows and macOS, where it can't tell, so
    passes. If the processes can't be listed, it logs a warning and passes, rather than stop every save.
    """
    if (seratos := _get_open_seratos()) is not None:
        raise SeratoRunningError(
            f"Serato is open, and saves its library {_get_when_serato_saves_warning(seratos)}, over any change made"
            " now: close Serato first, or work inside serato_tools.allow_serato_running() to go"
            " ahead anyway"
        )


def _get_open_seratos() -> list[SeratoInstall] | None:
    """The installs the open Serato could be (none if it can't tell), or None if it counts Serato as closed, as
    `check_serato_closed` does, within one of `Library`'s calls giving the call's first answer again."""
    scope = _scope.get()
    if scope is not None and scope.allowed:
        return None
    if scope is not None and scope.checked:
        return scope.open_seratos
    # its installs only once it's found open, since finding them lists the processes again
    seratos = _get_installs_of_open_serato() if _list_processes() else None
    if scope is not None:
        scope.checked, scope.open_seratos = True, seratos
    return seratos


def _get_installs_of_open_serato() -> list[SeratoInstall]:
    """The installs the open Serato could be (`get_running_seratos`), or none if its processes or installs can't be
    listed."""
    try:
        return get_running_seratos()
    except (NotImplementedError, OSError, subprocess.CalledProcessError):
        return []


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


def warn_if_serato_open_at_load(path: Path):
    """Warns, as a `SeratoRunningWarning`, if Serato is open while `path`, a file of its library, is loaded."""
    _warn_if_serato_open(
        lambda saves_when: (
            f"loaded {path} while Serato is open, which saves its library {saves_when}: a save while"
            " Serato is open is skipped, and one after would write over what Serato saved since, so close Serato and load"
            " it again to change it"
        )
    )


def warn_if_serato_open_at_save(path: Path) -> bool:
    """Warns, as a `SeratoRunningWarning`, and returns True, if Serato is open, so `path`, a file of its library,
    mustn't be saved."""
    return _warn_if_serato_open(
        lambda saves_when: (
            f"didn't save {path}, since Serato is open and saves its library over it {saves_when}:"
            " close Serato, then save again"
        )
    )


def _warn_if_serato_open(message: Callable[[str], str]) -> bool:
    """Warns, as a `SeratoRunningWarning`, and returns True, if Serato is open (see `check_serato_closed`), with the
    message `message` makes from when Serato saves its library."""
    if (seratos := _get_open_seratos()) is None:
        return False
    warn_caller(message(_get_when_serato_saves_warning(seratos)), SeratoRunningWarning)
    return True
