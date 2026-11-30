"""Whether Serato is open, found in the OS's process list."""

import platform
import subprocess


def serato_is_running() -> bool:
    """Whether Serato DJ Pro or Lite is open, which saves its library when it closes, over any changes saved meanwhile.

    Lists the running processes, taking about 50 ms on Windows. Always False on other OSes than Windows and macOS, where
    Serato doesn't run. Raises `OSError` or `subprocess.CalledProcessError` if the processes can't be listed.
    """
    # each found on PATH, as on every Windows and macOS install
    match platform.system():
        case "Windows":
            command = ["tasklist", "/FO", "CSV", "/NH"]
        case "Darwin":
            command = ["ps", "-A", "-o", "comm="]
        case _:
            return False
    # errors="replace": tasklist writes in the console's code page, which may not be the locale's that text=True decodes
    # with, and a garbled character elsewhere can't change whether "serato dj" is in the list
    processes = subprocess.run(command, capture_output=True, text=True, errors="replace", check=True).stdout
    # an executable's name on Windows ("Serato DJ Pro.exe"), and its path on macOS (".../MacOS/Serato DJ Lite")
    return "serato dj" in processes.casefold()
