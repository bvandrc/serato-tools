"""Serato's apps as each OS lists them, for tests of finding which are installed and which is open."""

import plistlib
from pathlib import Path


def make_app(apps_dir: Path, filename: str, executable: str, version: str) -> Path:
    """A macOS app at `apps_dir / filename`, holding only the Info.plist naming its executable and version."""
    app = apps_dir / filename
    (app / "Contents").mkdir(parents=True)
    plist = {"CFBundleExecutable": executable, "CFBundleShortVersionString": version}
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(plist))
    return app
