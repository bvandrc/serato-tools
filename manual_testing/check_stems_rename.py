"""Checks how Serato finds a track's stems after the track is renamed, and what it does with its Stems crate, for
`Library.rename_track_file` (#257) and `remove_track_files` (#276).

A stems file holds no track name or path (its chunks are a header and one per stem), so Serato can only find one by
its name. The tracks, each separated first by dragging it onto Serato's Stems crate, then changed with Serato closed:
- Unchanged: to compare with, showing how a track whose stems Serato finds looks.
- Stems left behind: renamed, leaving its stems files under the old name, and the Stems crate pointing at it, as
  `rename_track_file` did before #257 and #276.
- Stems renamed too: its stems files renamed with it, keeping their version, but the Stems crate left as it was.
- Stems left behind, Stems crate too, and Stems renamed, Stems crate too: as the two above, with the Stems crate
  pointed at the new path as well, to show whether the Stems crate matters. The second is what `rename_track_file`
  does now.
- Removed: removed from the database and crates with `remove_track_files`, leaving its file and stems, and left in the
  Stems crate, as `remove_track_files` did before #276.

You then load each track, and the check reads Serato's log to tell whether it used the track's stems file or separated
it again: the only place Serato says so, as the Stems crate's analyzed icon and the database's `bstm` stay as they were
through a rename either way.

Adds the tracks to your own library, restoring the library, the Stems crate included, at the end.

Run from the repo root: `python -m manual_testing.check_stems_rename`.
"""

from pathlib import Path

from serato_tools.crate import Crate
from serato_tools.database_v2 import DatabaseV2
from serato_tools.library import Library
from serato_tools.utils.bin_file_base import SeratoBinFile

from manual_testing.helpers.library import DEFAULT_SERATO_DIR, reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_ARTIST, CHECKS_DIR, SHORT_MP3, empty_dir, make_track

TITLE = "Stems after a rename"
FOLDER = CHECKS_DIR / "stems-rename"

UNCHANGED = "Unchanged"
LEFT_BEHIND = "Stems left behind"
RENAMED = "Stems renamed too"
LEFT_BEHIND_WITH_CRATE = "Stems left behind, Stems crate too"
RENAMED_WITH_CRATE = "Stems renamed, Stems crate too"
REMOVED = "Removed"
TITLES = (UNCHANGED, LEFT_BEHIND, RENAMED, LEFT_BEHIND_WITH_CRATE, RENAMED_WITH_CRATE, REMOVED)


def track_file(title: str) -> Path:
    return FOLDER / f"{title}.mp3"


def renamed_file(title: str) -> Path:
    return FOLDER / f"{title}, renamed.mp3"


def stems_files() -> list[str]:
    """The stems files in the check's folder, by name."""
    return sorted(p.name for p in FOLDER.iterdir() if p.suffix.lower() == ".serato-stems")


def stems_crate_file(library: Library) -> Path:
    """The library's Stems crate file, whether or not it exists."""
    return Path(library.serato_dir, Crate.SERATO_STEMS_CRATE_PATH)


def in_folder(relpaths: list[str], file: DatabaseV2 | Crate) -> list[str]:
    """The filenames of the paths in `relpaths` in the check's folder."""
    folder = file.get_relative_path(FOLDER).upper() + "/"
    return [p.rsplit("/", 1)[-1] for p in relpaths if p.upper().startswith(folder)]


def describe_library(library: Library) -> list[str]:
    """The database's and the Stems crate's entries for the check's tracks: each track's has-stems flag (`bstm`), and
    which paths the Stems crate lists."""
    database = DatabaseV2(str(Path(library.serato_dir, DatabaseV2.FILENAME)))
    folder = database.get_relative_path(FOLDER).upper() + "/"
    flags = [
        f"{t.relpath.rsplit('/', 1)[-1]} ({DatabaseV2.Fields.HAS_STEMS}: "
        + (str(t.get_value(DatabaseV2.Fields.HAS_STEMS, bool)) if DatabaseV2.Fields.HAS_STEMS in t.fields else "none")
        + ")"
        for t in database.get_tracks()
        if t.relpath.upper().startswith(folder)
    ]
    stems_crate = (
        "; ".join(in_folder(Crate(str(stems_crate_file(library))).get_track_paths(), database)) or "none of them"
        if stems_crate_file(library).exists()
        else "no Stems crate"
    )
    return [f"Database: {'; '.join(flags) or 'none of them'}", f"Stems crate: {stems_crate}"]


def serato_log() -> str:
    """The log of the last time Serato ran, which it writes in the library folder's `Logs`, a file per run."""
    log = max((DEFAULT_SERATO_DIR / "Logs").glob("*.log"), key=lambda path: path.stat().st_mtime)
    return log.read_text(encoding="utf-8", errors="replace")


def stems_used(log: str, path: Path) -> str:
    """What Serato's `log` says it did for the track at `path`'s stems when it was loaded."""
    if f"Attempting to create a temporary stems file for {path}" in log:
        return "separated its stems again"
    if f"cache://stem-{path}-" in log:
        return "used its stems file"
    return "not loaded, by the log"


def rename(library: Library, title: str, *, stems: bool, stems_crate: bool):
    """Renames the track with `rename_track_file`, then undoes the part of it that `stems` or `stems_crate` leaves out:
    renaming its stems files, and pointing the Stems crate at its new path, as it did before #257 and #276."""
    stems_before = library.find_stems_files(track_file(title))
    library.rename_track_file(track_file(title), renamed_file(title))
    if not stems:
        # each renamed for the new name, keeping its version, as library.find_stems_files now finds them
        for old, new in zip(stems_before, library.find_stems_files(renamed_file(title)), strict=True):
            new.rename(old)
    if not stems_crate:
        assert library.stems_crate is not None

        # through set_path, since change_track_path refuses a path whose file is gone, as the old path's is
        def to_old_path(track: SeratoBinFile.Track) -> SeratoBinFile.Track:
            track.set_path(track_file(title))
            return track

        library.stems_crate.modify_tracks(to_old_path, files=[renamed_file(title)])


def check():
    empty_dir(FOLDER)
    for title in TITLES:
        # short, since separating stems takes Serato a long time for a whole track
        make_track(track_file(title), title, SHORT_MP3)

    wait_for_serato(running=True)
    pause(
        f"In Serato, drag the folder {FOLDER} into the library (onto All...). Show the filename column, if it isn't"
        f' already (right-click a column header). Search for "{CHECKS_ARTIST}", and drag its 6 tracks onto the Stems'
        " crate, which separates their stems. Wait until each shows as analyzed there."
        f" If Serato can't separate \"{REMOVED}\", that's fine: it only needs to be in the Stems crate."
    )
    print("\nClose Serato, so it saves the database and the Stems crate.")
    wait_for_serato(running=False)

    library = Library()
    # the removed track only needs to be in the Stems crate. Adding a track there is what starts its separation, and it
    # stays there unanalyzed if that never finishes, as it didn't for one of five copies of the test mp3 in one run
    missing = [t for t in TITLES if not library.find_stems_files(track_file(t))]
    if needed := [t for t in missing if t != REMOVED]:
        raise SystemExit(f"Serato didn't separate stems for: {', '.join(needed)}. Run the check again.")
    stems_crate_names = (
        in_folder(Crate(str(stems_crate_file(library))).get_track_paths(), library.database)
        if stems_crate_file(library).exists()
        else []
    )
    if track_file(REMOVED).name not in stems_crate_names:
        raise SystemExit(f'The Stems crate doesn\'t list "{REMOVED}". Run the check again.')
    results = [
        f"Stems files Serato made: {', '.join(stems_files())}",
        f"Not separated: {', '.join(missing) or 'none'}",
    ]
    results += [f"Before, {line}" for line in describe_library(library)]

    with library.batch():
        rename(library, LEFT_BEHIND, stems=False, stems_crate=False)
        rename(library, RENAMED, stems=True, stems_crate=False)
        rename(library, LEFT_BEHIND_WITH_CRATE, stems=False, stems_crate=True)
        rename(library, RENAMED_WITH_CRATE, stems=True, stems_crate=True)
        library.remove_track_files([track_file(REMOVED)], delete_files=False)
        # put back in the Stems crate, which remove_track_files has removed it from since #276
        assert library.stems_crate is not None
        library.stems_crate.add_tracks([track_file(REMOVED)])
    renamed_stems = stems_files()
    results += [f"Changed, {line}" for line in describe_library(library)]
    results.append(f"Stems files after renaming: {', '.join(renamed_stems)}")

    # each track's file as it's named now, which the prompts, and Serato's log, name it by
    loaded = {title: track_file(title) if title in {UNCHANGED, REMOVED} else renamed_file(title) for title in TITLES}

    wait_for_serato(running=True)
    pause(
        f'In Serato, without loading any track, open the Stems crate, then search All... for "{CHECKS_ARTIST}". Take a'
        " screenshot of each, showing which tracks are analyzed (a white bars icon, not grey), and any missing (?)"
        " rows, to share with the summary."
    )
    for title in (UNCHANGED, LEFT_BEHIND_WITH_CRATE, RENAMED_WITH_CRATE):
        analyzed = ask(f'In the Stems crate, is "{loaded[title].name}" analyzed (its bars icon white, not grey)?')
        results.append(f"{title}: {'analyzed' if analyzed else 'not analyzed'} in the Stems crate")
    shown = ask(f'Does "{REMOVED}" show anywhere, in All... or the Stems crate, after it was removed?')
    results.append(f"{REMOVED}: {'still' if shown else 'not'} shown")

    pause(
        "Load each of these files onto a deck, one at a time, waiting a few seconds after each. Find them by the"
        " filename column: a renamed file's title in Serato is still the old one.\n"
        + "\n".join(f"- {path.name}" for path in loaded.values())
    )
    print("\nClose Serato, so it saves the database and the Stems crate.")
    wait_for_serato(running=False)
    # only for this check: the log is the only place Serato says whether it separated a track again or used its stems
    log = serato_log()
    results += [f"{title}: {stems_used(log, path)} when loaded" for title, path in loaded.items()]
    results += [f"After, {line}" for line in describe_library(Library())]
    new_stems = sorted(set(stems_files()) - set(renamed_stems))
    results.append(f"Stems files Serato made since the rename: {', '.join(new_stems) or 'none'}")
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
