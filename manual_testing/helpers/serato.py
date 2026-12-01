"""Opening and closing Serato, waiting until it has."""

import os
import platform
import subprocess
import time
from pathlib import Path

from manual_testing.helpers.prompts import pause

# each edition, as its app and its process are named
_EDITIONS = ("Serato DJ Pro", "Serato DJ Lite")
_WINDOWS = platform.system() == "Windows"

# how long a closing Serato may take to save the library and exit, before asking you to close it
_CLOSE_TIMEOUT = 120


# serato_is_running, which serato_tools has from 6.1.0, for the checks on 6.0.x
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


def _installed_app(edition: str) -> Path | None:
    """The edition's app, where its installer puts it, or None if it isn't there."""
    if _WINDOWS:
        path = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Serato", edition, f"{edition}.exe")
    else:
        path = Path("/Applications", f"{edition}.app")
    return path if path.exists() else None


def open_serato() -> bool:
    """Starts the first edition of Serato installed, returning whether one was."""
    app = next(filter(None, map(_installed_app, _EDITIONS)), None)
    if app is None:
        return False
    if _WINDOWS:
        # left running when the check ends, as when you open it yourself
        subprocess.Popen([app])
    else:
        subprocess.run(["open", app], check=True)  # noqa: S607  # macOS's own, on PATH
    return True


def close_serato():
    """Asks each open edition of Serato to quit, as its window's close button does, so it saves the library."""
    # each edition, failing harmlessly for one that isn't open
    for edition in _EDITIONS:
        if _WINDOWS:
            # without /F, which would end it before it saves
            command = ["taskkill", "/IM", f"{edition}.exe"]
        else:
            # only if it's running, since quitting an app that isn't can launch it
            command = ["osascript", "-e", f'if application "{edition}" is running then quit app "{edition}"']
        subprocess.run(command, capture_output=True, check=False)


def wait_for_serato(running: bool):
    """Opens or closes Serato, if it isn't already, and waits until it is open, if `running`, or closed.

    Once closed, it has saved the library and holds none of it. Asks you to open or close it where it can't, such as
    when Serato isn't installed where its installer puts it, or a dialog holds it open.
    """
    if serato_is_running() == running:
        return
    if running:
        if open_serato():
            pause("Serato is opening. Wait until it has loaded your library.")
    else:
        close_serato()
        print("\nClosing Serato, and waiting for it to save the library (may need to answer exit prompt in Serato)...")
        # its process keeps saving the library for a few seconds after its window closes
        deadline = time.monotonic() + _CLOSE_TIMEOUT
        while serato_is_running() and time.monotonic() < deadline:
            time.sleep(1)
    while serato_is_running() != running:
        pause("Open Serato." if running else "Close Serato.")
