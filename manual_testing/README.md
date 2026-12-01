# Manual checks

Scripts that check what serato_tools assumes Serato does, by having you do something in Serato and then reading what it wrote. Unlike the tests, they need Serato DJ Pro or Lite, and nothing runs them in CI. Run them again after a Serato update, or before changing code that relies on what they check.

Each one is run from the repo root, in the `.venv`, with `python -m manual_testing.<check>`, or in VS Code's terminal, which puts the repo root on `PYTHONPATH`, as `python manual_testing/<check>.py`. It walks you through what to do in Serato, prints a summary to record in [RESULTS.md](RESULTS.md), and then puts everything back as it was.

- **Files:** each check's track files go in their own folder in `serato-tools-checks`, in the system's temp folder, which you add to Serato. The check deletes it at the end.
- **Your library:** the checks that change your own library, since Serato reads only that one, first copy its database and pref files to `<name>.backup` beside them. At the end, even if the check fails or you stop it, they put the files back once Serato is closed, and delete anything they created, such as a check's track folder or crate. If a check can't (the process is killed), the next one refuses to run until you rename the backups back.
- **Opening and closing Serato:** the checks do it themselves, asking you to confirm once it has loaded your library. They close it as its window's close button does, never forcing it, and wait for its process to exit, since it saves the library for a few seconds after its window closes. Where they can't (Serato isn't where its installer puts it, or a dialog holds it open), they ask you to. A check that writes your library files closes Serato first, so it doesn't save over them.

| Check | What it checks | Changes your library, until it ends |
| --- | --- | --- |
| `check_cues_v2_size` | The size Serato writes a `Serato Markers2` tag at: when it grows one to its next size, keeping 2 null bytes after the content, and that it keeps a tag's size when its content shrinks. | Adds its tracks |
| `check_pref_files` | Whether Serato takes the crate order and collapsed crates `CrateOrder` and `CollapsedCrates` write, and keeps them as written. | Changes `neworder.pref` and `collapsed.pref` |
| `check_duplicate_paths` | What Serato does with a track listed more than once in the database and a crate, in the same case and in another case. | Adds the duplicate entries and a crate |
| `check_unicode_paths` | What Serato does with a track path whose accents are composed (NFC) in one place and decomposed (NFD) in another: in the database and a crate, in the file's own name, and when Serato adds a file itself. | Adds its tracks, their entries, and a crate |
| `check_usb_export` | That one USB export to a blank drive works in Serato on another computer: a root crate, crates and subcrates, smart crates, the crate order, collapsed crates, tracks that share a filename (with accents composed and decomposed, and `ß` beside `SS`), and one file listed under two spellings. | No: it exports a library of its own |
