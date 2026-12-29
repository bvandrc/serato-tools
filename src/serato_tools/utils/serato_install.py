"""Which Serato DJ apps are installed, and their versions."""

import platform
import plistlib
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from xml.parsers.expat import ExpatError

SERATO_APP_NAMES = ("Serato DJ Pro", "Serato DJ Lite")
"""The Serato apps that keep a library: those whose installs `get_installed_seratos` lists, and whose processes
`serato_tools.utils.serato_process.serato_is_running` looks for."""
# where macOS keeps apps, for all users and for the user's own
_MAC_APP_DIRS = (Path("/Applications"), Path.home() / "Applications")
# where Windows lists installed apps, for all users (64-bit and 32-bit installers) and for the user's own
_WINDOWS_UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
_WINDOWS_UNINSTALL_KEY_32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"


@dataclass(frozen=True)
class SeratoInstall:
    """An installed Serato DJ Pro or Lite."""

    name: str
    """`Serato DJ Pro` or `Serato DJ Lite`."""
    version: str
    """As the OS lists it: `4.0.10.213` on Windows, its build number included, and `4.0.10` on macOS."""
    path: Path | None = None
    """The app on macOS (`/Applications/Serato DJ Pro.app`). None on Windows, whose list of installed apps doesn't say
    where Serato is."""

    @classmethod
    def from_mac_app(cls, app: Path) -> "SeratoInstall | None":
        """The Serato install that `app`, a macOS `.app`, is, or None if it isn't one, or its `Info.plist` can't be
        read."""
        try:
            with (app / "Contents" / "Info.plist").open("rb") as file:
                info = plistlib.load(file)
        except (OSError, ValueError, ExpatError):
            # ValueError for a file that isn't a plist, and ExpatError for malformed XML, such as a file cut short
            return None
        if not isinstance(info, dict):
            return None
        # the executable's name, which is the process's too, rather than the app's, which a renamed copy changes
        name, version = info.get("CFBundleExecutable"), info.get("CFBundleShortVersionString")
        if name in SERATO_APP_NAMES and isinstance(version, str):
            return cls(name, version, app)
        return None

    @property
    def major(self) -> int | None:
        """The version's first number (4 for `4.0.10`), or None if it doesn't start with one."""
        first = self.version.split(".", 1)[0]
        return int(first) if first.isdigit() else None


def get_installed_seratos() -> list[SeratoInstall]:
    """Every Serato DJ Pro and Lite installed, sorted by name, then oldest version first.

    More than one can be installed: Pro and Lite, or on macOS, a copy of the app under another name, such as an older
    version kept beside the new one.

    On Windows, they're the ones its list of installed apps (in the registry) lists, for all users or the user's own. On
    macOS, they're the apps in `/Applications` and `~/Applications` whose name starts `Serato DJ`. Raises
    `NotImplementedError` on any other OS.
    """
    match platform.system():
        case "Windows":
            installs = set(_windows_installs())
        case "Darwin":
            installs = {install for apps_dir in _MAC_APP_DIRS for install in _mac_installs(apps_dir)}
        case system:
            raise NotImplementedError(f"can't find Serato's installs on {system or 'this OS'}")
    return sorted(installs, key=lambda i: (i.name, _version_key(i.version), str(i.path)))


def _version_key(version: str) -> tuple[int, ...]:
    """A version's numbers, to sort it by (`4.0.10` after `4.0.9`), stopping at the first part that isn't one."""
    numbers: list[int] = []
    for part in version.split("."):
        if not part.isdigit():
            break
        numbers.append(int(part))
    return tuple(numbers)


def _windows_installs() -> Iterator[SeratoInstall]:
    """The Serato apps Windows' list of installed apps lists, in the registry, some more than once."""
    # pyright reads winreg's stubs only for Windows, and the check lets it skip the rest elsewhere
    if sys.platform != "win32":
        return
    import winreg  # noqa: PLC0415  # only on Windows

    for root, key_path in (
        (winreg.HKEY_LOCAL_MACHINE, _WINDOWS_UNINSTALL_KEY),
        (winreg.HKEY_LOCAL_MACHINE, _WINDOWS_UNINSTALL_KEY_32),
        (winreg.HKEY_CURRENT_USER, _WINDOWS_UNINSTALL_KEY),
    ):
        try:
            key = winreg.OpenKey(root, key_path)
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    with winreg.OpenKey(key, winreg.EnumKey(key, i)) as app_key:
                        # Serato's installer ends its name with a space ("Serato DJ Pro ")
                        name = str(winreg.QueryValueEx(app_key, "DisplayName")[0]).strip()
                        version = str(winreg.QueryValueEx(app_key, "DisplayVersion")[0])
                except OSError:
                    # an app without a name or version, or a key removed meanwhile
                    continue
                if name in SERATO_APP_NAMES:
                    yield SeratoInstall(name, version)


def _mac_installs(apps_dir: Path) -> Iterator[SeratoInstall]:
    """The Serato apps in `apps_dir`."""
    try:
        apps = list(apps_dir.glob("Serato DJ*.app"))
    except OSError:
        return
    for app in apps:
        if (install := SeratoInstall.from_mac_app(app)) is not None:
            yield install
