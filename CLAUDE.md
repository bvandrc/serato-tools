# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Conventions

The repo's conventions live in `conventions/` and are imported here in full — they apply to all work in this repo, and everything below extends them. Keep this file consistent with them: nothing here should ever contradict a convention.

@conventions/all.md
@conventions/python.md
@conventions/pypi-publishing.md

`conventions/` is synced automatically from `bvandrc/bvandrc-conventions` by `.github/workflows/sync-conventions.yml`. The workflow deletes and recreates the directory on every run, so edits made here are lost — change them upstream. When a sync adds a new file to `conventions/`, add a matching `@conventions/<file>` import to this section.

## Commands

Requires Python 3.12+ (the code uses PEP 695 `type` statements, which are a syntax error on 3.11).

Set up the `.venv` with every extra:

```bash
python -m venv .venv
source .venv/Scripts/activate                                     # Git Bash on Windows; .venv/bin/activate elsewhere
pip install -e ".[all,dev]"                                  # all optional deps + pytest, ruff, pyright
```

```bash
python -m pytest                                                  # full suite
python -m pytest test/test_crate.py                               # one module
python -m pytest test/test_crate.py::test_saving_needs_the_crate_extension  # one test
pyright                                                           # type check (config in pyproject.toml); private access is allowed in test/
ruff check --fix .                                                # lint, and sort imports (config in pyproject.toml); private access is allowed in test/
ruff format .                                                     # format, line-length 120
```

```bash
python -m pytest benchmarks                                       # the benchmark suite, each benchmark run once, which the full suite leaves out
python -m pytest benchmarks --codspeed                            # ...timed, in wall-clock time (CI counts instructions instead)
```

Tests import the installed `serato_tools` (editable locally, a regular install in CI) and open fixtures by paths relative to the repo root, so `python -m pytest` only works from there.

CI (`.github/workflows/ci.yml`) runs two jobs: `Lint` (pyright, plus Ruff's lint and format checks once) on ubuntu-latest, and `Test` on windows-latest, macos-latest, and ubuntu-latest, both across Python 3.12-3.15. It runs on every push to `main` and on every PR, whatever its base, so a PR stacked on another PR's branch is checked before that one merges.
- **Required checks:** the `main` ruleset requires these checks by name, so renaming a job or matrix entry means updating the ruleset too.
- **Releases:** `release.yml` publishes only if `ci.yml` passes, which it calls (its `workflow_call` trigger), and if CodSpeed's check on the release's commit passed, which its `benchmark` job waits for (`lewagon/wait-on-check-action`). For a slowdown that's intended, accept it or raise the threshold in CodSpeed, then re-run that job.
- **Benchmarks:** `.github/workflows/benchmark.yml` runs `benchmarks/` under [CodSpeed](https://codspeed.io) on every push to `main`, and on a PR only once it has the `run benchmarks` label (then on each push to it), on one job (ubuntu-latest, Python 3.13). A run takes several times longer than any CI job, which is why a PR has to ask for one. A push to a PR cancels that PR's run still going.
  - **Counts, not times:** CodSpeed's simulation mode counts each benchmark's CPU instructions under Valgrind, which barely varies between runs or runners, where times on GitHub's runners varied by up to a third. It doesn't count system calls either, such as time waiting on the disk, so the USB export's copying and its calls to the drive aren't measured: a test counts those instead (see Performance rules in the tests), such as each track and its copy statted once when nothing changed.
  - **Regressions:** CodSpeed compares a commit's counts with `main`'s, comments the change on a PR, and fails its check on a regression. Runs on `main` keep the history it compares with, and are what a release is checked against, so a regression a PR didn't benchmark still stops the release.
  - **Library size:** 1,000 tracks (`TRACK_COUNT`) and 25 crates, fewer than a large library's. Nearly all of a run's time is the measured calls under Valgrind, which grows with the library's size, and halving it from 2,000 tracks and 50 crates halved that. An instruction count shows a slowdown at any size, though one that grows faster than the library shows less at a smaller one.
- **OS-specific tests** (drive letters, backslash separators, POSIX mount points): a parametrized test marks just its OS-specific cases, with `WINDOWS_ONLY` / `POSIX_ONLY` from `test.helpers.platforms`.

Action labels, which a workflow reads (see `all.md`'s Labels):

| Label | What adding it does | Workflow |
| --- | --- | --- |
| `run benchmarks` | Runs the benchmarks under CodSpeed on the PR, now and on each push to it. | `benchmark.yml` |

A version's `CHANGELOG.md` entries are grouped by the part of the package they're in, so a reader can skip the parts they don't use. Follow these guidelines in a PR's entries; the maintainer may make exceptions in review, as some past versions' entries are:
- **Sections:** a version's entries are grouped under `###` headings, in title case, for the part of the package they're in (`Library`, `Database / Crates`, `Track Cues`, `USB Export`, ...). A change to one tag class goes in that tag's section (`Track Cues`, `Track Beatgrid`, ...), and one to the tag classes as a whole in `Track Tags`, before them. Every version has sections, however few its entries. There's no section for CLIs: a CLI change goes in the section for what it works on. A change spanning several parts goes in one section naming them all (`Database / Crates / Track Tags`), placed before the sections of each, rather than repeated in each.
- **Prefixes:** every top-level bullet opens with a bold prefix: `**Feature:**`, `**Performance:**`, `**Fix:**`, `**Deprecated:**`, or `**Docs:**`, or `**[BREAKING]**` for a breaking change, which can name its kind (`**[BREAKING] Removed:**`, ...). A CLI change adds `(CLI)` to it (`**Fix (CLI):**`).
- **Order:** a section lists its entries most significant first, whatever their prefix, as `pypi-publishing.md`'s Order says, and a version lists its sections the same way, keeping a section that names several parts before each of theirs. For example, in 6.0.0 the new metadata `set_db_track_tags` sets leads Library, and in Database / Crates, removing the widely used `add_track` comes before making `entries` internal, with an error's new type near the end. A related pair can sit together, such as a removal right after the feature that replaces it.
- **Brevity:** an entry says what changed for a user in one short sentence. Put any further effect in a sub-bullet rather than a longer sentence, and keep how it works out of it. Leave out a change a user wouldn't notice, such as a message logged at a different level, or an error that names a file the log already named.

The README is mainly examples, with a sentence or two of what each does where the code doesn't show it. What a function returns, the errors it raises, and how it works go in its docstring, where a reader goes for them, not in the README.

Releasing follows `pypi-publishing.md`.

## Architecture

The package handles two unrelated Serato binary formats. Nearly everything else is a subclass of one of the two base classes.

### 1. Serato bin container — `shared/bin_file_base.py`

`SeratoBinFile` parses the format used by the library database and crate files (`database V2`, `.crate`, `.scrate`).
- **Entries:** the container is a flat/nested sequence of entries: an 8-byte header (`>4sI` — 4-char ASCII field name, big-endian length) followed by the payload.
- **Value types:** **the value type is derived from the first character of the field name**, not from any type byte: `o`/`r` → nested struct, `p`/`t` → UTF-16-BE text, `b` → bool, `s` → u16, `u` → u32. `vrsn` is special-cased as text.

Subclasses (`DatabaseV2`, `CrateBase` → `Crate` / `SmartCrate`):
- **Required attributes:** they must define `TESTED_VERSIONS`, `TRACK_PATH_FIELD`, and `DEFAULT_ENTRIES`; the constructor raises `AttributeError` if any is missing.
- **Field names:**
  - Common ones live in the `SeratoBinFile.Fields` StrEnum. Fields whose meaning is only guessed are listed in a comment there, unnamed, rather than given a name that may be wrong.
  - The smart-crate-only fields (rules and their values) live in `SmartCrate.RuleFields`.
  - Each class lists its valid set in `FIELD_ENUMS`, so a rule field in a database or regular crate is rejected. `__init_subclass__` derives the `FIELDS` frozenset and the `FIELD_NAMES` dict of readable names from it, so a subclass sets only `FIELD_ENUMS`.
- **Smart crate rule values:** a rule holds exactly one of the `RULE_VALUE_FIELDS`, picked by its comparison's type suffix (`cond_*_str`/`_time`/`_uint`), never by the value's Python type. `set_rule` and `Rule.set_value` coerce the value to match, as Serato does.

The lifecycle is `parse → self._entries → change through the class's methods → to_bytes() → save()`:

- The file's bytes aren't stored. Each `to_bytes()` call serializes `_entries` from scratch, so changes cost nothing and each `save()` pays for one serialization. (The `SeratoGeobTag` classes below do store theirs, in the internal `_raw_data`.)
- `_entries` is internal: callers change a file through its methods (`modify_tracks`, `modify`, `filter_tracks`, `add_tracks`, ...) and read it through `get_entries`, `get_tracks`, and `to_json_object`. Point callers and docs at those methods too.
- **Value types:** every value in `_entries` has the type its field holds, so code reading one types it rather than checking it: `get_value(field, str)` on a track or rule, or a `cast` on a raw entry.
  - It's checked wherever a value comes in: parsing gives each field its type, and raises `ValueError` for bytes that don't fit it (a boolean that isn't 0 or 1, a number that isn't 2 or 4 bytes, text that isn't UTF-16), `from_json_object` serializes the entries before taking them, `EntryListCls.set_value` calls `check_value`, and `modify_tracks` checks each track it replaces, for a value that skipped `set_value` (assigned straight to an attribute, or in a `Track` built by hand). A new way in has to check too.
  - `modify_tracks` checks only the tracks that changed, not every track it builds, since a `Track` built from loaded entries holds values already checked and checking them all made building one several times slower.
  - `expect_type(value, type, field)` does those checks: it raises `DataTypeError` or returns the value, typed, so one call checks and narrows.
- The read-only `has_changed` property compares a hash of `to_bytes()` with one of the bytes the file was loaded from or last saved to its own path (`_saved_hash`).
  - It sees in-place edits too, and a file that didn't exist yet counts as changed.
  - Load hashes the bytes it already read rather than copying `_entries`, so a read-only use pays next to nothing for it, and each `has_changed` call pays one serialization instead.
  - A file loaded from JSON is serialized once at load for its hash.
- `save(file=None, force=False)` writes to the file's own path only if its bytes differ from that hash, unless `force`, and returns whether it wrote. Saving to another path ("save as", e.g. `usb_export`) always writes. It serializes once, to check and to write. `CrateBase` overrides it to also check the file's extension. While Serato is open, it writes nothing, warning and returning False (see `serato_is_running()` below).
- `modify_tracks` replaces the tracks only once `func` has run for every one, so a `func` that raises changes nothing.
- `modify_tracks`, `modify`, `change_track_path`, `filter_tracks`, `remove_tracks`, and `remove_duplicates` return whether anything changed. Methods that save on the caller's behalf (`modify_and_save`, `find_missing`, and `Library`'s methods) use that to skip even `save()`'s serialization when nothing changed.
- `modify()` takes a list of `ModifyRule` dicts (`{"field": ..., "func": (filename, prev_val) -> new_val | None, "files": [...]}`); returning `None` from `func` means "leave unchanged". A `func` returning `""` removes the field, as does a track entry's `set_value` with `""` (through its `remove_field`), since Serato removes a tag's field when the tag is cleared rather than storing it empty.
- `modify_tracks(func, files=...)` and `modify()` with every rule limited to `files` skip every other track after reading only its path, which keeps single-track edits fast on a large library.
- `add_tracks` / `remove_tracks` are the batch track APIs, each one pass over the file.
- Files can also round-trip through JSON (`to_json_object` / `from_json_object` / `write_json`), with bytes base64-encoded.

### 2. GEOB tags inside audio files — `shared/track_tags.py`

- **`ID3File`** is the open mutagen file type (an `ID3FileType` such as `MP3`, an `AIFF`, or bare `ID3` tags; none is a subclass of another).
- **`ID3FileTag`** is a value stored in an `ID3File`'s tags: it only holds the file (`tagfile`, opened by `open_tagfile`), and has nothing Serato-specific.
- **Module functions** (`get_geob`, `set_geob`, `del_geob`, `del_tag`) read and write frames on any open file, for code that needs a frame other than its own (`TrackCuesV2` deleting `Serato Markers_`, `track_tagdump.py`).
- **Saving:** every tag class's `save()` writes only if the tag changed since it was read or last saved (`has_changed`), unless `force`, and returns whether it wrote.
  - It's `ID3FileTag.save()`, which writes through the class's `_write_to_tagfile()`. A forced save of an unchanged tag puts nothing in the tagfile, so it can't restore a frame another tag sharing it deleted.
  - Only `TrackCuesV2` overrides it, for `delete_tags_v1`. Its forced save puts its own frame back even unchanged, so that it also deletes a stale `Serato Markers_`.
  - So other unsaved changes to a tagfile a caller passed in (frames set on it directly, or by another tag object sharing it) are only written along with one of the tag's own. The `save()` docstrings and README say to save the tagfile when `save()` returns False; there's no way to detect them, as mutagen has no unsaved-changes flag.
- **`SeratoGeobTag`** subclasses `ID3FileTag`, holding everything GEOB-specific (its own frame, the version check and packing, `_readbytes`). There's one class per GEOB tag, each declaring `GEOB_KEY` and `VERSION` and implementing `_parse` / `_serialize`:

| Class | GEOB tag | Module |
| --- | --- | --- |
| `TrackCuesV2` | `Serato Markers2` — hotcues, loops, flips, track color, BPM lock | `track_cues_v2.py` |
| `TrackCuesV1` | `Serato Markers_` — legacy equivalent | `track_cues_v1.py` |
| `TrackBeatgrid` | `Serato BeatGrid` | `track_beatgrid.py` |
| `TrackAutotags` | `Serato Autotags` — BPM/gain | `track_autotags.py` |
| `TrackWaveform` | `Serato Overview` | `track_waveform.py` |

Each of these accepts *either* a file path / mutagen tagfile *or* raw `bytes` (`SeratoGeobTag.FileOrData`). The bytes path is what lets tests feed the `.bin` fixtures in `test/data/` without an audio file, and it's why `self.tagfile` may be `None` — `save()` raises in that case.

`TrackGain` (`track_gain.py`) subclasses `ID3FileTag` directly, since Serato stores gain as an ID3 `RVA2:SeratoGain` frame rather than a GEOB.

`TrackRating` (`track_rating.py`) also subclasses `ID3FileTag`: Serato 4 keeps a track's star rating in a `POPM:Serato` frame (writing 1, 64, 128, 196, or 255 for 1 to 5 stars, and 0 when cleared, keeping the frame), and the emoji it shows the rating with in a `TXXX:Serato Rating Emoji` frame. It reads any other value in that frame as Serato shows it, the nearest star count, but not another app's `POPM`, such as Windows', which Serato shows too (#367). `database V2` has no field for either: `set_db_track_tags` sets them in the home library's Serato 4 location database instead (see `sqlite_library.py` below).

`TrackTextFrames` (`track_text_frames.py`) also subclasses `ID3FileTag`: it gets and sets ID3 text frames (`TIT2`, `TBPM`, ...), adding a missing frame, and writes only frames whose text changed.
- **Naming a frame:** by its ID, or through its `Fields` StrEnum, named as `DatabaseV2.Fields` names the field holding the same value (`Fields.TITLE` is `"TIT2"`).
- **Setting:** `""` removes the frame, and setting a frame replaces all its values. `set` takes only a text frame stored under its bare ID (not `TXXX`, which its description keys too), or `COMM` for the comment. It raises for the length (`TLEN`, `Fields.LENGTH`), which is read-only since Serato works it out from the audio, and for text it wouldn't read back, such as:
  - a `TDRC` that isn't a date;
  - a numeric `TCON` genre, which loading turns into a name;
  - an ID3v2.3-only frame, which loading converts or drops.
- **The comment (`COMM`, `Fields.COMMENT`):**
  - `get` gives the file's first comment frame, as Serato shows it.
  - `set` puts the comment in the `COMM` frames Serato writes, found by setting one in Serato: `('', 'eng')`, Latin-1 when the text fits and UTF-16 otherwise, plus `('ID3v1 Comment', 'eng')` only for Latin-1 text.
  - `read_comment` / `write_comment` read and change the comment in `tagfile` directly, without saving, for code such as an `EasyID3` key's getter and setter.

`Track` (`track.py`) isn't a tag itself (no base class): it parses each of these, `TrackGain`, `TrackRating`, and `TrackTextFrames`, from one open `ID3File` in its constructor.
- **Which tags:** a keyword flag per tag chooses which it parses (`cues_v2`, `cues_v1`, `beatgrid`, `autotags`, `gain`, `rating`, `text_frames` default True, `waveform` False). A tag passed False is never constructed, so it's neither parsed nor saved, and its property raises ValueError naming the flag.
- **Saving:** its `save()` writes every change in one `tagfile.save()`, skipping it when nothing changed, and its read-only `has_changed` says beforehand whether it would write.
- **What each tag class implements:**
  - the read-only `has_changed` property;
  - `_write_to_tagfile()`, which puts its unsaved changes into the shared tagfile without saving and returns whether it had any. A `SeratoGeobTag` compares its data (`_raw_data`) with what it read or last saved (`_tagged_raw_data`) rather than with the tagfile, so an unchanged `Serato Markers_` that `TrackCuesV2` deleted isn't put back. `TrackCuesV2._write_to_tagfile` alone takes an argument, `delete_tags_v1`, which `Track.save()` passes it.
- **Adding a tag class:** implement both (`ID3FileTag`'s raise `NotImplementedError`; it isn't an ABC, so it can still be instantiated), which `save()` is built on, and add it to `Track`: a flag, a property, and an entry in `save()`'s tuple of parsed tags. Also add it to `TAG_CLASSES` in `test_track_tags.py`, whose save test calls both; `test_every_tag_class_is_tested` fails until you do, since no linter checks that a subclass implements them.

**v1/v2 interaction:** current Serato reads `Serato Markers2`, but a stale `Serato Markers_` shadows changes made to it.
- That's why `TrackCuesV2.save()` and `Track.save()` (and `Library.set_db_tracks_tags`, which passes it on) take `delete_tags_v1=True` by default: writing `Serato Markers2` deletes the v1 tag rather than keeping the two in sync.
- It's a save option, not an edit option, because the deletion happens only when `TrackCuesV2` writes (in its `_put_in_tagfile`, which `_write_to_tagfile` and `save` pass it to). So an edit that changed nothing, or was changed back, can't have it written by another tag's save.

`TrackCuesV2` exposes each entry kind (`CueEntry`, `LoopEntry`, `ColorEntry`, `FlipEntry`, `BpmLockEntry`) as a dataclass, aggregated into `TrackCuesInfo`.
- **Editing:** `modify_entries(callback)` hands the callback the whole `TrackCuesInfo` and expects a new one back (use `dataclasses.replace`) or `None` for no change.
- **Converting:** each entry class (and `TrackCuesV1.Entry`) converts with `_parse()` / `_serialize()`, which are internal to its module. Callers go through `modify_entries` and `save()`, so the tag class is the only user, and each call is marked `# noqa: SLF001  # pyright: ignore[reportPrivateUsage]`, Ruff's and pyright's checks for access to another class's private members.

### Version gating

Both bases refuse unknown formats: `SeratoBinFile._check_version` rejects any `vrsn` not in `TESTED_VERSIONS`, and `SeratoGeobTag._check_version` rejects any tag version != `VERSION`. This is deliberate — writing a misparsed file would corrupt a user's library. Adding support for a new version means adding the version string *and* a fixture + round-trip test, not just widening the check.

`SqliteLibrary` only warns for an untested version, since it never writes what it reads. Code that writes to Serato's SQLite databases has to refuse one.

### Where code goes

- **The top level** (`src/serato_tools/`) is the modules callers use directly (`Library`, `Crate`, `Track`, each tag class, ...), and the CLIs.
- **`shared/`** is Serato-specific code those are built on: the base classes, where Serato keeps its library, and whether Serato is open. It's internal, not part of the API, so a name callers need from it is exported from `serato_tools`, and moving or renaming any other isn't a breaking change. What callers reach through an exported class still is one, such as the methods `DatabaseV2` and `Crate` inherit from `SeratoBinFile`.
- **`utils/`** is general helpers (`cli`, `files`, `warn`, the logger, and `StrPath`), which know little or nothing about Serato. It imports nothing else of the package's, as `test_utils_imports.py` checks: `shared/` and the top level import from it, never the reverse.
- **Exports:** `serato_tools/__init__.py` exports what most callers need, so `from serato_tools import Library` works. The README's examples and error messages name that path, never one in `shared/`, whose modules can then move.
  - Importing any module of the package runs `__init__.py`, so nothing it imports may import an extra's packages (`pillow`, `librosa`, `numpy`) at the top level: the feature that needs them imports them when it's used.
  - The package's own modules import from each other's paths, not from `serato_tools`.
  - The tests, benchmarks, and manual checks import what it exports from `serato_tools`, as callers do, and anything else from its module.

### Cross-module dependencies

- Each tag class reads and writes only its own tag: one that needs another tag's data is passed that tag, never reads it from its own file.
  - **Cue snapping** is `TrackCuesV2.snap_cues_to_beats(beatgrid, ...)`, which moves the cues through `modify_entries` to where the `TrackBeatgrid` passed in puts them. `get_snapped_position`, which reads only the beatgrid, lives on `TrackBeatgrid`, and `track_cues_v2.py` imports `TrackBeatgrid` only for type checking.
  - **`Track.snap_cues_to_beats`** passes the track's own beatgrid, so both tags come from one open file, as `Track`'s other cue edits pass through to `cues_v2`.
  - **The `serato_snap_cues_v2` CLI** (`track_cues_v2:main`) reads a `TrackBeatgrid` from its open file only for `--snap_cues`.
- `Library` (`library.py`) holds one library folder's `DatabaseV2`, `Crate`s, `SmartCrate`s, and Stems crate (`stems_crate`, kept apart from `crates`, so code treating those as the user's own crates leaves it out), each parsed on first use and then kept.
  - **Whole-library operations:** `rename_track_file` and `remove_track_files` change the files on disk (`remove_track_files` only with `delete_files=True`, which callers must pass, so each call says whether it deletes) and update every one of them that contains the track, saving only those.
    - With `delete_files=True`, `remove_track_files` deletes each track's stems files too, found as `find_stems_files` finds them: Serato finds a track's stems only by name, beside the track, as `<track name>.<version>.serato-stems`. The lookup is `StemsFinder`, beside `Library` in `library.py`, which lists each folder once however many of its tracks are looked up; `find_stems_files`, `remove_track_files`, `rename_track_file`, and the USB export all use it, keeping one for a pass over many tracks. `find_stems_files(use_cached=True)` uses one the `Library` keeps, made on its first call, which `remove_track_files` and `rename_track_file` drop when they delete or rename stems files, since its listings may hold the old names.
    - `find_orphaned_stems_files` finds the stems files with no track beside them, listing each folder of the database's tracks once. It matches names as `StemsFinder` does, through `_stems_track_names`, but against every other file in the folder, whatever its extension, rather than one track's.
    - `rename_track_file` renames each stems file with the track, keeping its version (`A.1.2.serato-stems` → `B.1.2.serato-stems`), since Serato finds a track's stems only by name, and separates them again for a track renamed without them (`manual_testing/results.md`). It checks every new name is free before renaming anything, and renames the stems files last, after the track and the library, so one failing loses only its stems.
    - Each returns the paths of the library files it changed, which inside `batch()` aren't written until the block ends, as its result's `library_files_changed`: `rename_track_file`'s `RenameTrackFileResult`, beside `files_renamed`, and `remove_track_files`' `RemoveTrackFilesResult`, beside `files_deleted`. `rename_track_file` raises `FileExistsError` rather than overwrite a different file at `dest` or a stems file's new name.
    - Smart crates and the Stems crate are included because Serato adds a path either holds back to the database, as a blank "?" entry if its file is gone (`manual_testing/results.md`).
    - New operations that have to reach the whole library (database and every crate) belong on `Library`, not on `DatabaseV2`.
    - Pass `Library(database=...)` an already-loaded database so the two don't overwrite each other's saves.
  - **Saving:** `Library.save()` writes each parsed file whose `has_changed` is true.
    - It saves changes made through `library.database`'s or the crates' own methods, such as `modify`.
    - **Batching:** inside `with library.batch():`, `Library`'s methods change the database and crates in memory without writing them (`_save_unless_batching`), and `batch()` calls `save()` when the outermost block ends, so many changes write each file once.
      - It saves in a `finally`, even when the block raises, since the track files were already changed on disk and the library has to point at them.
      - Nested batches count depth (`_batch_depth`), so only the outermost one saves.
      - A new `Library` method that saves has to go through `_save_unless_batching` too.
  - **Values in both the track file and the database:** `set_db_track_tags` / `set_db_tracks_tags` set values that live in both (Serato shows the database, and only rescans a file's tags when the track is loaded or on "Rescan File Tags").
    - **Which values:** the keys of the `DbTrackTags` TypedDict in `db_track_props.py`, each backed by an entry in its `_DB_TRACK_PROPS` table, so adding a value means adding to both. Each entry gives:
      - the database field, or None for the rating and its emoji, which only Serato 4's location database holds (see `sqlite_library.py`, below);
      - the conversion to the database's form, if it differs (e.g. a `TrackColors` value as its `0xRRGGBB` int, `as_int`, for `COLOR`);
      - how to write it through the file's `Track`.
    - **Order of writes:**
      - Each file is opened once, as a `Track`, and written with its one `save()`.
      - Every value is converted for the database, and every file read and changed in memory, before any file is saved, so a bad value or unreadable file changes nothing.
      - Every file is written before the database, which is saved once, in one `modify_tracks` pass.
    - **A track not in the database** only has its file's tags set, with a warning.
- **Crate names:** a subcrate's name holds its parents' before it, as its filename and the pref files say it, joined by the class's `SUBCRATE_SEPARATOR` (`Crate`'s `%%`, `SmartCrate`'s `≫≫`). Code splits one with `library.py`'s `split_crate_name`, which takes either kind's, and joins with the separator, rather than repeating the strings.
- `sqlite_library.py` reads Serato 4's library database, `master.sqlite` in its settings folder, which it exports to `database V2` and the crates. It's neither base above: `SqliteLibrary` opens it read-only (SQLite's `mode=ro`), reads it into memory, and closes it, warning for a schema version (`PRAGMA user_version`) not in `TESTED_VERSIONS`.
  - **Tracks:** each a `SqliteTrack`, a row of the `asset` table, read through `get_value` with its `Fields` (the columns, named as `DatabaseV2.Fields` names the same value). Its path (`portable_id`) is stored as `database V2`'s `pfil` is, relative to the root of its location's drive (the `location` table; NULL for the home library's). A streaming track (`is_streaming`), which Serato 4 keeps only here, not in `database V2` or the crates, has a `streaming://<service>/<id>` path and no file, so its `abspath` raises.
  - **Crates:** `container` rows of type 1 (crate) or 2 (smart crate), nested by `parent_id` under a space's root (type 0), in `list_order`. `crates` holds the Serato Library space's, each followed by its subcrates, as the sidebar shows them, and `stems_crate` the Stems space's, a smart crate. A smart crate's name ends in U+105E8A and its location's UUID, which `name` drops. `full_name` joins its parents' names with its own kind's separator, as Serato names its exported file (`dj_container_metadata.filename`), even for a smart crate inside a regular one. Its tracks are in `container_asset`, a smart crate's too, through `location_container`.
  - **Location databases:** Serato syncs `master.sqlite` from a database for each location (drive) it has tracks on, by revision: the home library's is `root.sqlite`, beside it, which a library on another drive doesn't use (whose is unknown). Each track (`asset`) has a `revision`, and the database's is in its one-row `serato` table; a change raises both, and Serato syncs a track whose revision is above the one it last synced when it next opens.
  - **The one write:** `_LocationDatabase` sets a track's rating and emoji there, raising the revision, for `Library.set_db_tracks_tags` (its `rating` and `rating_emoji` keys, which `db_track_props.py` gives no `database V2` field). It's opened before any file is written, so an untested schema version changes nothing, and written after the files, right away, even inside `batch()`. Nothing else in serato-tools writes Serato 4's databases. Tests point it at a `root.sqlite` in `tmp_path` (the autouse `location_database` fixture), so none writes the machine's.
  - **Tests** build a database from Serato's own schema for those tables (`test/data/master_sqlite_schema.sql`, `root_sqlite_schema.sql`), with `test/helpers/sqlite_library.py`'s `MasterSqlite` and `RootSqlite`, since a real one holds a user's paths.
- `pref_files.py` holds Serato's pref files that list crates by name: `CrateOrder` for its crate order file, `neworder.pref`, and `CollapsedCrates` for which crates its sidebar shows collapsed, `collapsed.pref`.
  - **Base:** they're UTF-16-BE text, not the bin container, so they subclass neither base above but their own, `_SeratoPrefFile`. It reads and writes them in binary, since a `\n` written as `\r\n` on Windows misaligns every UTF-16 character after it.
  - **A subclass** sets `FILENAME` (which sets `DEFAULT_FILE`, the default library's, as a `Path`) and implements `_parse` (the file's lines to its fields) and `_to_lines` (back). A loaded file keeps its own path, as a `Path`, in the read-only `filepath`, as the database and crates do.
- `usb_export.py` composes `Crate`, `SmartCrate` (each opened by `library.py`'s `open_crate_file`, which picks the class by extension), `DatabaseV2`, `CrateOrder`, and `CollapsedCrates`: it flattens all tracks into one folder on the drive, dedupes by basename, rewrites crate/database paths to the new layout, and copies only changed files.
  - **Structure:** `copy_crates_to_usb` is the public entry point, and the private `_UsbExport` does the work. Its constructor opens the crates, works out where each track goes, and checks the export can run; `write()` reads the rest of the library (database, stems crate, pref files) before touching the drive, so a file it can't read leaves the drive as it was, then writes it.
    - **Attribute or argument:** what's set up once and used by more than one method (the library, the drive's paths, the root crate, the crates and their names, where each track goes) is an attribute, read-only (`Final`). What one step of `write()` makes for the next (the database, the pref files, the files copied) is passed to it instead. Helpers that need none of the export's state are static methods on it, as only it uses them.
  - **Which library:** it exports the `Library` passed as `library` (the default one if not), which tests pass rather than patching the default. It takes the folder's paths from it but parses its own copies of the database and crates, since it filters and re-points their tracks, which in the `Library`'s own copies a later `library.save()` would write over the library.
  - **Track paths:** it keys each track by its path as stored, and finds the track's file from `Library.track_root`, so it finds the tracks of a library on an external drive. Every file of one library shares that root, so it's read once, rather than resolving each track's `abspath`, a `Path` per track of every file it writes, which made the export a quarter slower. The paths it stores on the drive are relative to the drive's root, which `set_path` keeps as they are.
  - Its file handling that knows nothing about Serato (copying a file only if it changed, finding the files a folder no longer needs, comparing paths as a drive does, and removing empty folders) is in `utils/files.py`, which is internal: its docstring says its names aren't API, though they have no `_`.
- `shared/serato_dir.py` holds where Serato keeps its settings (`get_settings_dir()`) and its library: `SERATO_DIR_NAME` (`_Serato_`), `is_serato_dir`, which checks a folder's name against it, `find_serato_dir`, which finds a library folder given it or the drive or folder it's in, `containing_serato_dir`, which finds the library folder a path is in, and `DEFAULT_SERATO_DIR` (`~/Music/_Serato_`), the default root for all library lookups.
- `shared/track_colors.py` holds `TrackColors`, the colors of Serato's track color picker, as the RGB bytes a track's tags store, with `as_int` / `from_int` for the 0xRRGGBB int the database and SQLite library store. Code reading either can name a color with it.
- `shared/serato_install.py` lists the installed Serato DJ Pro and Lite apps (`get_installed_seratos()`, each a `SeratoInstall` with its version): from the registry's list of installed apps on Windows, and the `Info.plist` of each `Serato DJ*.app` in `/Applications` and `~/Applications` on macOS, named by its executable, which a renamed copy keeps.
- `serato_is_running()`, in `shared/serato_process.py`, looks for `serato dj` (DJ Pro and Lite) in the OS's process list (`tasklist` on Windows, `ps` on macOS), and raises `NotImplementedError` elsewhere, where it can't know for sure (Serato may run under Wine). Its test runs the real command on CI's Windows and macOS runners, where Serato isn't open, so whether it finds an open Serato is only checked by hand.
  - **Loads and saves check it** (#299): Serato writes its library over a save made while it's open.
    - **When Serato saves:**
      - **Serato 3:** when it closes.
      - **Serato 4:** a few seconds after each change made in it, while still open.
    - **Saves skip, warning:** `SeratoBinFile.save()` and the pref files' `save()` write nothing while Serato is open, warning with `SeratoRunningWarning` (through `serato_process.py`'s `warn_if_serato_open_at_save`, which holds the message, so every file kind says the same) and returning False. They don't raise, so a script that doesn't catch it keeps its changes in memory, to save once Serato is closed. `SeratoBinFile.save()` checks only once it's going to write, so a save that writes nothing doesn't list the processes (50 ms on Windows).
    - **Loads warn:** loading one while Serato is open warns (through `warn_if_serato_open_at_load`), since a save after Serato closes would write over what it saved since. A file loaded from JSON or made new doesn't.
    - **Methods that change track files raise:** `Library`'s `rename_track_file`, `remove_track_files`, `set_db_tracks_tags`, and `delete_analysis` are wrapped in `library.py`'s `_checks_serato_first`, which raises `SeratoRunningError` (through `check_serato_closed()`) before they change anything, rather than skip their saves after renaming or deleting files. A new such method needs it too. `find_missing` calls `check_serato_closed()` itself before prompting, so a skipped save doesn't lose the answers.
    - **Not the USB export:** `copy_crates_to_usb` runs inside `allow_serato_running()`, since Serato never writes to a drive, so the export's saves to it aren't skipped and its loads don't warn.
    - Where it can't tell (off Windows and macOS, or the processes can't be listed, which logs a warning), it counts Serato as closed.
    - **Messages say when Serato saves:** once a check finds Serato open, `_get_open_seratos` gives the installs it could be (`get_running_seratos()`; none if they can't be listed), and each message picks its wording from their versions where it's built (`_get_when_serato_saves_warning`), giving both versions' when they differ or there are none. It looks them up only then, since that lists the processes again, and once per `_serato_checked_once()` block. Windows names only the open app (Pro or Lite), so every install of it could be the one open; macOS gives the open app's path, so just its own.
    - **Checking once:** inside `_serato_checked_once()`, the first check lists the processes and every other check in the block gets its answer. `Library`'s `database`, `crates`, and `smart_crates`, its `save()` and `batch()`, and `_checks_serato_first` each open one, so they check once however many files they load or write. It's a `ContextVar`, so a block covers only its own thread.
    - **Opting out:** inside `allow_serato_running()`, everything goes ahead without checking.
    - **In the tests and benchmarks**, an autouse fixture patches `serato_is_running` to return False, so none lists the machine's processes, and in the tests another patches `get_running_seratos` to return none, so none reads the machine's Serato.
- **Track roots:** Serato stores track paths relative to the root of the drive the library's `_Serato_` folder is on.
  - Each bin file finds that root from its own location (the read-only `track_root`, from `bin_file_base.get_track_root`), as does a `Library` from its folder, without parsing a file: the drive's mount point for a library on an external drive (`E:\`, `/Volumes/USB`), else the system drive's root for the home library (`DEFAULT_TRACK_ROOT`). A file outside any `_Serato_` folder counts as the home library's.
  - Convert a track path through the file's own `get_relative_path` / `get_abspath`, which use its `track_root`. There's deliberately no form that assumes a root, since one would be wrong for an external drive's library. Both call `bin_file_base`'s private `_relpath_str` / `_abspath_str`, which a `Track` also uses with the root it keeps (a `str`, for speed) for `abspath` and `set_path`.
  - Tests stand in for an external drive by patching `os.path.ismount`, which `Path.is_mount` calls, to report a temp folder as mounted (`conftest.py`'s `as_mount`, which `test_usb_export.py`'s `external_export` uses too).
- **Paths:** code working on files and folders uses `pathlib`, which Ruff's `PTH` rules check outside `test/`, except:
  - **Track paths as Serato stores them** stay strings (`get_relative_path`, `get_track_relpaths()`, `bin_file_base.py`'s `_relpath_str` and `_abspath_str`, which a file's `get_relative_path` and `get_abspath` call and per-track code calls directly, the USB export's `_dest_track_paths`, and wherever they're matched): they aren't local paths, and `Path` doesn't collapse `..` as `os.path.normpath` does. Each `os.path` call there is marked `# noqa` saying so.
  - **Checking that a track's or a caller's path exists** (`find_missing`, `remove_track_files`) uses `os.path.exists` / `isfile` / `isdir`, which are False for a path they can't stat, where `Path`'s raise on Python 3.12 and 3.13 for one in a folder the user may not read, or with too long a name. `copy_if_changed` catches the same errors from `Path.stat`.
  - **A `Path` per track** costs about 8 µs (100 ms for 12,000 tracks, a large library). That's fine in a function run infrequently, such as the USB export, `find_missing`, `remove_track_files`, or `add_tracks_from_dir`, but not in one a caller may run in their own loop, such as `modify` on the database or a tag's edits. Those use `str` paths:
    - `StemsFinder`, which `find_stems_files` uses, lists each folder with `os.listdir` and makes a `Path` only for each stems file: a `Path` per listed file made a USB export twice as slow.
    - `modify` checks a track's new path with `os.path.exists`.
- **Matching paths ignoring case** (track paths, stems names, and the USB export's) goes through `utils/files.py`'s `path_match_key`: NFC normalization, since a macOS drive lists names decomposed, then `upper()`, as NTFS, FAT32, and exFAT compare names. `casefold()` is only for other text, such as a CLI's option names. A file extension is compared lowercased, against a lowercase constant (`.mp3`), as filesystems usually show them. No string method matches a drive exactly (`upper()` matches `ß` with `SS`): #283 lists each place where that could pick the wrong file.
  - **Serato doesn't ignore Unicode normalization, and Serato 3 doesn't ignore case** (`manual_testing/results.md`):
    - **Case:** the database and a crate can list one file under paths that differ only in case, though the drive opens one file for both.
      - **Serato 3:** keeps each as its own track, a row of its own. It drops only a repeat of the exact same path, when it saves.
      - **Serato 4:** merges them, keeping the one listed last.
    - **Normalization:** a path in the other Unicode normalization is kept as its own track, by Serato 3 and 4. On Windows, whose NTFS doesn't ignore normalization, they differ on the entry whose form isn't the file's:
      - **Serato 3:** shows it as missing.
      - **Serato 4:** still finds the file.
    - So matching ignoring case and normalization treats what Serato shows as two tracks as one (on Serato 4, only paths in the other normalization): right for the file itself (the USB export copies it once), but a change to one entry's path reaches the other too, and `remove_duplicates` removes one Serato would keep (#174).
- **Paths in the API:** a parameter taking one is typed `StrPath` (`utils/__init__.py`: a `str` or any `os.PathLike`), and every path the package returns, or keeps in an attribute or constant, is a `Path` (`DEFAULT_SERATO_DIR`, `filepath`, `Library.save()`'s result, ...), apart from track paths as Serato stores them, above.
  - **Names say file or folder,** since a `Path` doesn't: `*_dir` for a folder, `filepath`, `*_file`, or `*_files` for files (`DatabaseV2.DEFAULT_FILE`, `Library.crate_files`). A path within any library starts `LIB_` (`Crate.LIB_DIR`), and a path in the default library (`DEFAULT_SERATO_DIR`) starts `DEFAULT_` (`Crate.DEFAULT_DIR`, `DatabaseV2.DEFAULT_FILE`). A file object's own path is its read-only `filepath`, on the database, crates, pref files, and tags alike, and `MissingTagError.filepath` is the track file's.
  - **A mapping keyed by paths** (`set_db_tracks_tags`' `tracks`) is generic in its key's type (`[P: StrPath]`, `Mapping[P, ...]`), since a `Mapping`'s key type is invariant: a caller's `dict[str, ...]` isn't a `Mapping[StrPath, ...]`. It converts the keys with `utils`' `path_keys`, which raises for two keys that are the same path, however each is spelled (`Path` drops `./`), since they'd be one track written twice.

### CLI conventions

- **Declaring one:** console scripts are declared in `[project.scripts]` in `pyproject.toml`, and point at `main()` / `main_analyze()` in the module.
- **Options:** each entry point builds its parser with `utils/cli.py`'s `ArgumentParser` rather than argparse's, so its long options take hyphens or underscores between words. Add each with underscores (`--find_missing`), as one added with hyphens can't be given.
- **Typed arguments:** it defines a local `@dataclass Args` and constructs it with `Args(**vars(parser.parse_args()))`, to get a typed view of argparse's output. A file or folder argument is parsed with `type=Path`, and typed `Path` in `Args`.
- **Ruff:** its `main()` (or `__main__` block) is wrapped in `# ruff: disable[...]` / `# ruff: enable[...]` for the rules a CLI breaks on purpose: `T201` for `print`, and `PLC0415` for its imports, which load only when it runs.
  - List only the codes it uses, since Ruff flags an unused one.
  - Library code that prints or imports inside a function marks each line `# noqa` instead.
- **Running a module directly:** use `python -m serato_tools.<module>`. For a module `serato_tools` exports from, that warns (`RuntimeWarning`, from `runpy`), as the package has already imported it, so use its console script instead.

## Repository layout notes

- **Test style:** the tests are pytest: plain test functions with bare `assert`s (with a message where it says what a check means), fixtures instead of setup methods, and `pytest.mark.parametrize` instead of loops over cases. A class groups tests only where they share a fixture of their own (`test_smart_crate.py`'s `TestCli`). A module's tests of a console script come last.
- **Performance rules in the tests:** a documented rule about how much work something does (a file parsed once, a load that doesn't serialize, a `modify` limited to `files` that builds only those tracks) is pinned by counting that work, in the existing test of that behavior where there is one: a `mock.patch(..., wraps=...)`, or `autospec=True, side_effect=` the real method, then a check of `call_count` or the calls' arguments. Unlike the benchmarks, these run on every PR and every OS, and a regression that loops over every track fails one outright.
- **Paths in the tests** are `Path`s, as the package's own are: the fixtures and helpers take and give them, and folders are pytest's `tmp_path`. A test of the API taking a `str` path passes `str(...)`.
- `test/conftest.py` — the shared fixtures:
  - `serato_running` (autouse): a `Mock` standing in for `serato_is_running`, which every load of a library file calls, and every save that writes one. It returns False unless a test sets its `return_value` to True, and counts the checks. A test counting them calls `reset_mock()` once its setup's saves are done.
  - `location_database` (autouse): where the home library's Serato 4 location database is, which `set_db_track_tags` writes a rating to: a path in `tmp_path`, with nothing there unless a test makes it (`RootSqlite`).
  - `running_installs` (autouse): a `Mock` standing in for `get_running_seratos`, the installs the open Serato could be, which the messages look up once Serato is found open. It returns none, unknown, unless a test sets its `return_value`.
  - `on_macos` / `on_windows`: run the test as on that OS, for finding Serato's installs: `on_macos` returns an empty apps folder, the only one looked in, and `on_windows` a `Mock` whose `return_value` is the installs the registry lists.
  - `as_mount`: makes `os.path.ismount` report only the folders it's called with as mounted, standing in for an external drive.
  - `new_crate`: a new, empty, unsaved crate at `Test.crate` in `tmp_path`.
  - `mp3` / `no_cues_mp3` / `no_beatgrid_mp3`: a copy of the test mp3, with every Serato tag, without its Serato Markers2 and Serato Markers_ tags, or without its Serato BeatGrid tag.
  - `file_writes`: the names of the files the test writes through `Path.write_bytes`, as every database, crate, and pref file save does: how tests check what was saved, or that nothing was. A test whose setup writes files clears it first.
- `test/helpers/` — shared helpers that aren't fixtures, a module for each kind (imported from the module, e.g. `from test.helpers.files import mock_files`):
  - `files`: `copy_into` a folder, and `mock_files` (empty files and folders, from a tree of their names).
  - `bin_files`: the database and crate fixture paths (`TEST_DATABASE`, `TEST_CRATE`, `TEST_SMART_CRATE`), and the tracks' paths: `TRACKS_DIR`, the folder they're in, and `MP3_FILENAMES`, the track filenames the tests use; `home_relpath` / `home_abspath`, a track path as a file in the home library stores or resolves it, for tests with no file at hand; `saved_track_paths`, a file's track paths read back from disk; and `LibraryFolders`, a library folder holding a copy of the test database and a music folder, with methods to add tracks, crates, and database entries and read the saved database back.
  - `pref_files`: the pref file fixtures (`ORDER_FILE`, `COLLAPSED_FILE`), and `pref_file_lines`, a saved one's lines.
  - `track_tags`: the test mp3 and copies of it (`copy_mp3`, `copy_mp3_without_cues`, `copy_mp3_without`, `copy_mp3_without_id3`, `copy_mp3_with_empty_id3`, and `library_mp3s`, copies added to a `LibraryFolders`' database), AIFFs with its tags or none (`aiff_with_the_mp3s_tags`, `untagged_aiff`), the GEOB tag fixtures (`DATA_FILES`, their paths, and `GEOB_DATA`, each GEOB tag class with its fixture's path), reading and adding its tags (`has_geob`, `has_tags_v1`, `cue_positions`, `add_id3_frames`), and `tagfile_saves`, which counts an audio file's saves: how tests check what was written to one, or that nothing was.
  - `cli`: `cli_args`, for running a console script's `main()` with a command line, and `cli_output`, which returns what it printed.
  - `platforms`: `WINDOWS_ONLY` / `POSIX_ONLY`, marks for tests that only make sense on one OS family.
  - `serato_apps`: `make_app`, a macOS Serato app with only its `Info.plist`.
  - `sqlite_library`: `MasterSqlite`, a Serato 4 library database built from Serato's schema, with tracks and crates added, and `RootSqlite`, a location database with tracks added, whose rating, emoji, and revision it reads back.

  Tests of a base class's behaviour go in the base's own module (`test_bin_file_base.py`, `test_track_tags.py`), driven through one subclass or looped over all of them, not repeated per subclass.
- `benchmarks/` — the benchmark suite (pytest-codspeed, whose `benchmark` fixture has pytest-benchmark's API), measuring operations on a synthetic library of 1,000 tracks and 25 crates, from loading the database to a whole USB export. Its fixtures are in `benchmarks/conftest.py`, and its other helpers in `benchmarks/helpers/`, a module for each kind, as in `test/helpers/`:
  - `library`: the synthetic library (`write_library`, `SyntheticLibrary`), and `TRACK_COUNT`, its size. It's built with `test/helpers/bin_files`' `LibraryFolders`: the test database with the tracks added through `add_to_database`, each with the fields of its first track, and crates made with `make_crate`.
  - `files`: `make_file`, for a benchmark that needs a track's file, and `small_mp3`, the test mp3 cut to its tags and the start of its audio, to copy to each track a benchmark tags.
  - `pedantic`: `target_args`, which builds what a `benchmark.pedantic` setup returns, the target's arguments.
  - **The test suite's helpers:** benchmarks import fixture paths and data from `test/helpers/` (`TEST_MP3`, `cues_v2_data`) rather than naming them again.
  - **Each measurement from the same state:** a benchmark that changes the library takes a fresh copy in `benchmark.pedantic`'s untimed `setup` (`fresh_library`); the session's `library` is only read.
- `manual_testing/` — interactive scripts, run by hand with `python -m manual_testing.<check>`, that check what the code assumes Serato does: you do something in Serato and the script reads what it wrote. Nothing runs them in CI. They confirm what only Serato can show, such as how it reads a file the library wrote; the tests still pin what the code does with it.
  - `README.md`: lists the checks, and how they run.
  - `results.md`: records each run's results, apart from the README so that a run, which adds to it far more often than a check changes, leaves the README's history alone.
  - `serato_vNEW_findings.md`: the template for investigating a new major Serato version, a checklist for each step, the checks that belong to it included, and its findings. Each version's is a copy, `serato_v<major>_findings.md`, keeping the template's text as it was then.
  - `helpers/`: what the checks share, a module for each kind, as in `test/helpers/`.
- `test/data/` — fixtures for the test suite. Tests assert **byte-exact** round-trips (parse → serialize must reproduce the input), so regenerate fixtures deliberately, never to make a test pass.
- `data/` — reference dumps of raw GEOB tags captured from real tracks, organized by container (`id3`, `flac`, `mp4`, `aif`, `ogg`) and scenario (`hotcue-colors`, `saved-loops`, `bpmlock`, ...). Used as evidence for the format writeups in `docs/`, not by the test suite. Committed as binary via `.gitattributes`.
- `docs/` — per-tag format documentation; `docs/fileformats.md` covers how each container stores the tags, `docs/serato_4_library.md` Serato 4's SQLite library and when it imports and exports `database V2`, `docs/rating.md` the rating, and `docs/serato_release_notes.md` each Serato version's features that may change the files.
- `conventions/` — see [Conventions](#conventions) above; imported, not editable in place.
