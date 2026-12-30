"""The blank drive a USB export check writes to."""

from pathlib import Path

# what a blank drive may already hold, put there by the OS
SYSTEM_ENTRIES = {"System Volume Information", "$RECYCLE.BIN", ".Spotlight-V100", ".fseventsd", ".Trashes", ".DS_Store"}


def ask_for_drive() -> Path:
    """Asks for a blank drive's top-level folder until it's given one."""
    while True:
        # without the quotes a path copied from Explorer or Finder may have
        drive = Path(input("\nThe blank drive's top-level folder, such as E:\\ or /Volumes/USB: ").strip().strip("'\""))
        if not drive.is_dir():
            print(f"Not a folder: {drive}")
        elif other := sorted(p.name for p in drive.iterdir() if p.name not in SYSTEM_ENTRIES):
            print(f"The drive isn't blank, it holds: {', '.join(other)}")
        else:
            return drive


def drive_files(drive: Path) -> list[str]:
    """Every file on `drive` but what the OS puts there, by its path from the drive's top, `/`-separated, sorted."""
    return sorted(
        path.relative_to(drive).as_posix()
        for path in drive.rglob("*")
        if path.is_file() and path.relative_to(drive).parts[0] not in SYSTEM_ENTRIES
    )
