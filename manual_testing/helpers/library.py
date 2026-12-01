"""Reverting your own Serato library to how it was before a check changed it."""

import shutil
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

from serato_tools.database_v2 import DatabaseV2
from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.utils.serato_dir import DEFAULT_SERATO_DIR

from manual_testing.helpers.serato import wait_for_serato

# the library files a check, or Serato during one, may change
LIBRARY_FILES = (DEFAULT_SERATO_DIR / DatabaseV2.FILENAME, CrateOrder.DEFAULT_FILE, CollapsedCrates.DEFAULT_FILE)


def backup_path(path: Path) -> Path:
    """Where a library file's backup is kept until it's restored: beside it, as `<name>.backup`."""
    return path.with_name(path.name + ".backup")


@contextmanager
def reverting_library(created: Iterable[Path] = ()) -> Generator[None]:
    """Puts the library's database and pref files back as they were before the block, once it ends and Serato is
    closed, and deletes the files and folders in `created`, even if the block raises.

    Waits for Serato to be closed first, so the backup is what Serato last saved. Refuses to run while a backup that
    wasn't restored is left over from an earlier check.
    """
    if leftover := [backup_path(p) for p in LIBRARY_FILES if backup_path(p).exists()]:
        raise SystemExit(
            "An earlier check didn't restore your library. Rename each of these back, without .backup, replacing the"
            f" file there: {', '.join(map(str, leftover))}"
        )
    wait_for_serato(running=False)
    # kept in memory too, so restoring doesn't depend on the backups' being readable
    originals = {path: path.read_bytes() if path.exists() else None for path in LIBRARY_FILES}
    for path, data in originals.items():
        if data is not None:
            backup_path(path).write_bytes(data)
    try:
        yield
    finally:
        # once Serato is closed, so it doesn't write over them
        wait_for_serato(running=False)
        for path, data in originals.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
                backup_path(path).unlink()
        for path in created:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        print("\nRestored your library as it was before the check.")
