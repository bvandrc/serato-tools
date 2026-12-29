"""Backs up Serato's library and settings before installing a new Serato version, with a set of test tracks and a
snapshot of every file, for step 1 of serato_vNEW_findings.md.

Everything goes in `~/serato-backups/<label>/`, such as `v3`, outside the music folder and off any drive's root, where
Serato doesn't look for a `_Serato_` folder:
- `music/_Serato_`: the library in your music folder;
- `drives/<drive>/_Serato_`: each external drive's library;
- `settings/<folder>`: Serato's settings folders;
- `test-tracks`:
  - `library/`: copies of the 5 MP3s in your library with the most kinds of tag, numbered from the most;
  - `never analyzed.mp3`: a copy of the first of them without Serato's tags;
  - a track with stems, beside its stems files;
  - `sources.json`: the path in your library of each copied track, by the copy's, to compare them after the upgrade;
- `snapshot.json`: every file above's size and SHA-256 hash, by where it's kept in the backup.

Run from the repo root: `python -m manual_testing.backup_serato v3`.
"""

import dataclasses
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

from mutagen import MutagenError
from mutagen.mp3 import MP3

from serato_tools.library import Library
from serato_tools.track import Track
from serato_tools.track_gain import TrackGain
from serato_tools.utils.cli import ArgumentParser
from serato_tools.utils.serato_dir import DEFAULT_SERATO_DIR, SERATO_DIR_NAME
from serato_tools.utils.track_colors import TrackColors
from serato_tools.utils.track_tags import GeobKeys, del_tag, get_geob

from manual_testing.helpers.prompts import print_summary, run
from manual_testing.helpers.serato import wait_for_serato

BACKUPS_DIR = Path.home() / "serato-backups"

# how many of the library's tracks with the most kinds of tag are copied, to compare with after the upgrade
LIBRARY_TRACK_COUNT = 5
NEVER_ANALYZED_NAME = "never analyzed.mp3"
# where Serato 4 records what it has analyzed, which it doesn't analyze again
ANALYSIS_FLAGS_KEY = "TXXX:Serato Analysis Flags"


def settings_dirs() -> dict[str, Path]:
    """Serato's settings folders outside `_Serato_`, by the name each is backed up under."""
    if sys.platform == "win32":
        return {
            "Local": Path(os.environ["LOCALAPPDATA"], "Serato"),
            "Roaming": Path(os.environ["APPDATA"], "Serato"),
        }
    return {"Application Support": Path.home() / "Library" / "Application Support" / "Serato"}


def drive_serato_dirs() -> dict[str, Path]:
    """Each external drive's `_Serato_` folder, by the drive's name (its letter on Windows)."""
    if sys.platform == "win32":
        system_drive = Path(os.environ.get("SYSTEMDRIVE", "C:") + "\\")
        drives = {Path(d).drive.rstrip(":"): Path(d) for d in os.listdrives() if Path(d) != system_drive}
    else:
        volumes = Path("/Volumes")
        # the boot volume is listed there too, as a link to /
        drives = {v.name: v for v in volumes.iterdir() if not v.is_symlink()} if volumes.is_dir() else {}
    found: dict[str, Path] = {}
    for name, root in drives.items():
        try:
            if (root / SERATO_DIR_NAME).is_dir():
                found[name] = root / SERATO_DIR_NAME
        except OSError:
            # a drive that isn't ready, such as an empty card reader
            continue
    return found


def missing_tags(track: Track) -> list[str]:
    """The kinds of tag Serato writes that `track` doesn't have, of those the test tracks need."""
    info = track.cues_v2._from_entries()
    has = {
        "hot cues": bool(info.cues),
        "saved loops": bool(info.loops),
        "a flip": bool(info.flips),
        "BPM lock": info.bpm_lock is not None and info.bpm_lock.enabled,
        "a track color": info.color is not None and info.color.color != TrackColors.WHITE.value,
        "an edited beatgrid": track.beatgrid.is_dynamic,
        "an overview": get_geob(track.tagfile, GeobKeys.WAVEFORM) is not None,
        "autotags": get_geob(track.tagfile, GeobKeys.AUTOTAGS) is not None,
        "gain": track.gain.gain is not None,
        "a comment": bool(track.text_frames.get(track.text_frames.Fields.COMMENT)),
        "a key": bool(track.text_frames.get(track.text_frames.Fields.KEY)),
    }
    return [name for name, present in has.items() if not present]


def find_most_tagged_tracks(track_paths: list[Path], count: int) -> list[tuple[Path, list[str]]]:
    """The `count` MP3s among `track_paths` missing the fewest kinds of tag, fewest first, each with what it's missing."""
    found: list[tuple[Path, list[str]]] = []
    for path in track_paths:
        if path.suffix.lower() != ".mp3" or not os.path.isfile(path):  # noqa: PTH113  # False rather than raising
            continue
        try:
            missing = missing_tags(Track(path))
        except (MutagenError, ValueError, OSError):
            # an unreadable file, or a tag serato-tools can't parse
            continue
        found.append((path, missing))
        if sum(not m for _, m in found) == count:
            # enough with every kind, which no other track can beat
            break
    if not found:
        raise SystemExit("No readable MP3 in your library.")
    # sorted is stable, so tracks missing as many keep the library's order
    return sorted(found, key=lambda track: len(track[1]))[:count]


def find_stems_track(library: Library, track_paths: list[Path]) -> tuple[Path, list[Path]] | None:
    """The first track in `track_paths` with stems files, and its stems files, or None."""
    for path in track_paths:
        if (stems := library.find_stems_files(path, use_cached=True)) and path.is_file():
            return path, stems
    return None


def make_never_analyzed(source: Path, dest: Path):
    """A copy of `source` at `dest` without any of Serato's GEOB tags, its gain, or its analysis flags, as a track Serato
    never analyzed."""
    shutil.copyfile(source, dest)
    tagfile = MP3(dest)
    assert tagfile.tags is not None, f"no ID3 tags: {dest}"
    # listed first, as deleting changes the tags
    for key in [key for key in tagfile.tags if key.startswith("GEOB:Serato ")]:
        del_tag(tagfile, key)
    del_tag(tagfile, TrackGain.RVA2_KEY)
    del_tag(tagfile, ANALYSIS_FLAGS_KEY)
    tagfile.save()


def copy_test_tracks(library: Library, dest_dir: Path) -> list[str]:
    """Copies the test tracks into `dest_dir`, returning what to record about them."""
    dest_dir.mkdir(parents=True)
    print(f"\nSearching {len(library.database.get_track_relpaths())} tracks for the test tracks...")
    track_paths = library.database.get_track_abspaths()

    # each copy's path in dest_dir, by the track it's a copy of
    sources: dict[str, str] = {}
    lines: list[str] = []
    library_dir = dest_dir / "library"
    library_dir.mkdir()
    tracks = find_most_tagged_tracks(track_paths, LIBRARY_TRACK_COUNT)
    for i, (path, missing) in enumerate(tracks, start=1):
        # numbered, so that tracks from different folders can't share a name
        copy = library_dir / f"{i} {path.name}"
        shutil.copyfile(path, copy)
        sources[copy.relative_to(dest_dir).as_posix()] = str(path)
        lines.append(f"{copy.name}" + (f", without {', '.join(missing)}" if missing else ", with every kind of tag"))
    make_never_analyzed(tracks[0][0], dest_dir / NEVER_ANALYZED_NAME)
    lines.append(f"{NEVER_ANALYZED_NAME}: a copy of {tracks[0][0].name} without Serato's tags")

    stems_track = find_stems_track(library, track_paths)
    if stems_track is None:
        lines.append("No track with stems in the library")
    else:
        track, stems = stems_track
        for path in (track, *stems):
            shutil.copyfile(path, dest_dir / path.name)
            sources[path.name] = str(path)
        lines.append(f"{track.name}, with {len(stems)} stems files")

    (dest_dir / "sources.json").write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
    return lines


def snapshot(backup_dir: Path) -> dict[str, dict[str, int | str]]:
    """Each file in `backup_dir`, by its path there, with its size and SHA-256 hash."""
    files: dict[str, dict[str, int | str]] = {}
    for path in sorted(p for p in backup_dir.rglob("*") if p.is_file()):
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        files[path.relative_to(backup_dir).as_posix()] = {"size": path.stat().st_size, "sha256": digest}
    return files


def main():
    parser = ArgumentParser(
        description="Backs up Serato's library and settings, with test tracks and a snapshot of every file."
    )
    parser.add_argument("label", help="the folder in ~/serato-backups to back up into, named for the version, e.g. v3")

    @dataclasses.dataclass
    class Args:
        label: str

    args = Args(**vars(parser.parse_args()))
    backup_dir = BACKUPS_DIR / args.label
    if backup_dir.exists():
        raise SystemExit(f"Already backed up: {backup_dir}. Delete it, or pick another label, to back up again.")

    # named as the backup only once it's complete, so one that failed part way isn't taken for it
    partial_dir = backup_dir.with_name(f"{backup_dir.name}.partial")
    if partial_dir.exists():
        print(f"\nDeleting a backup that didn't finish: {partial_dir}")
        shutil.rmtree(partial_dir)

    # so the backup is what Serato last saved, and nothing changes while it copies
    wait_for_serato(running=False)

    sources = {
        f"music/{SERATO_DIR_NAME}": DEFAULT_SERATO_DIR,
        **{f"drives/{name}/{SERATO_DIR_NAME}": path for name, path in drive_serato_dirs().items()},
        **{f"settings/{name}": path for name, path in settings_dirs().items()},
    }
    lines: list[str] = []
    for name, source in sources.items():
        if not source.is_dir():
            lines.append(f"{source}: not found")
            continue
        print(f"\nCopying {source}...")
        shutil.copytree(source, partial_dir / name)
        lines.append(f"{name}: {source}")

    lines.extend(copy_test_tracks(Library(), partial_dir / "test-tracks"))

    print("\nHashing every file...")
    snapshot_file = partial_dir / "snapshot.json"
    files = snapshot(partial_dir)
    snapshot_file.write_text(json.dumps(files, indent=2, ensure_ascii=False), encoding="utf-8")
    lines.append(f"{snapshot_file.name}: {len(files)} files")
    partial_dir.rename(backup_dir)

    print_summary(f"Backed up to {backup_dir}", lines)


if __name__ == "__main__":
    run(main)
