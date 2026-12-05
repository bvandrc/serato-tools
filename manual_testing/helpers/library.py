"""Reverting your own Serato library to how it was before a check changed it."""

import shutil
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library
from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.smart_crate import SmartCrate
from serato_tools.sqlite_library import SqliteLibrary
from serato_tools.utils.serato_dir import DEFAULT_SERATO_DIR

from manual_testing.helpers.prompts import ask
from manual_testing.helpers.serato import wait_for_serato

# where Serato keeps a history session file for each time it plays tracks
HISTORY_SESSIONS_DIR = DEFAULT_SERATO_DIR / "History" / "Sessions"
# Serato 4's library databases, beside each other: master.sqlite with its WAL files, which hold changes it hasn't
# written into it yet, and the home library's location database
SQLITE_DIR = SqliteLibrary.DEFAULT_FILE.parent
SQLITE_FILES = [
    SQLITE_DIR / name for name in ("master.sqlite", "master.sqlite-wal", "master.sqlite-shm", "root.sqlite")
]


def library_files() -> list[Path]:
    """The library files a check, or Serato during one, may change.

    Includes every smart crate, since Serato saves the paths a smart crate matched, and adds any of them missing from
    the database back to it, and Serato 4's databases, if it's installed, which it keeps the library in.
    """
    smart_crates_dir = DEFAULT_SERATO_DIR / SmartCrate.LIB_DIR
    return [
        DEFAULT_SERATO_DIR / DatabaseV2.FILENAME,
        DEFAULT_SERATO_DIR / Library.STEMS_CRATE_RELPATH,
        CrateOrder.DEFAULT_FILE,
        CollapsedCrates.DEFAULT_FILE,
        DEFAULT_SERATO_DIR / "History" / "history.database",
        *(SmartCrate.get_crate_files(smart_crates_dir) if smart_crates_dir.is_dir() else []),
        *(SQLITE_FILES if SQLITE_DIR.is_dir() else []),
    ]


def backup_path(path: Path) -> Path:
    """Where a library file's backup is kept until it's restored: beside it, as `<name>.backup`."""
    return path.with_name(path.name + ".backup")


def restore_leftover_backups():
    """Restores the library files from backups an earlier check left, if you agree, and exits if you don't.

    Call with Serato closed, so it doesn't write over the restored files.
    """
    leftover = [path for path in library_files() if backup_path(path).exists()]
    if not leftover:
        return
    print("\nAn earlier check didn't restore your library. It left these backups:")
    for path in leftover:
        print(f"  {backup_path(path)}")
    if not ask("Restore them now, replacing the current files?"):
        raise SystemExit(
            "Not restored. Rename each backup back, without .backup, replacing the file there, before running a check."
        )
    for path in leftover:
        backup_path(path).replace(path)
    print("Restored your library from the backups.")


@contextmanager
def reverting_library(created: Iterable[Path] = ()) -> Generator[None]:
    """Puts the library's files (see `library_files`) back as they were before the block, once it ends and Serato is
    closed, and deletes the files and folders in `created` and the history sessions Serato made, even if the block
    raises.

    Waits for Serato to be closed first, so the backup is what Serato last saved. If an earlier check left backups it
    didn't restore, offers to restore them first, and refuses to run otherwise.
    """
    wait_for_serato(running=False)
    restore_leftover_backups()
    # kept in memory too, so restoring doesn't depend on the backups' being readable
    originals = {path: path.read_bytes() if path.exists() else None for path in library_files()}
    sessions = set(HISTORY_SESSIONS_DIR.iterdir()) if HISTORY_SESSIONS_DIR.is_dir() else set()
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
                # Serato 4's export rewrites the Stems crate's folder, deleting its backup
                backup_path(path).unlink(missing_ok=True)
        # the tracks the check played, which nothing else plays while it runs
        if HISTORY_SESSIONS_DIR.is_dir():
            for path in set(HISTORY_SESSIONS_DIR.iterdir()) - sessions:
                path.unlink()
        for path in created:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        print("\nRestored your library as it was before the check.")
