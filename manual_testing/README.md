# Manual checks

Scripts that check what serato_tools does with Serato itself, where the tests can't. Unlike the tests, they need Serato DJ Pro or Lite, and nothing runs them in CI.

Each one is run from the repo root, in the `.venv`, with `python -m manual_testing.<check>`. It walks you through what to check in Serato, and prints a summary to record in [RESULTS.md](RESULTS.md).

- **Files:** each check's track files go in their own folder in `serato-tools-checks`, in the system's temp folder. The check deletes it at the end.
- **Your library:** the checks that change your own library, since Serato reads only that one, first copy its database, pref files, Stems crate, smart crates, and history database to `<name>.backup` beside them. Smart crates are included because Serato saves the paths one matched, and adds any of them missing from the database back to it. At the end, even if the check fails or you stop it, they put the files back once Serato is closed, and delete anything they created, such as a check's track folder or crate, and the history sessions of the tracks it played. If a check can't (the process is killed), the next one offers to restore the backups it left, and won't run until they are.
- **Opening and closing Serato:** the checks do it themselves, asking you to confirm once it has loaded your library. They close it as its window's close button does, never forcing it, and wait for its process to exit, since it saves the library for a few seconds after its window closes. Where they can't (Serato isn't where its installer puts it, or a dialog holds it open), they ask you to. A check that writes your library files closes Serato first, so it doesn't save over them.

| Check | What it checks | Changes your library, until it ends |
| --- | --- | --- |
| `check_cues_v2_size` | The size Serato writes a `Serato Markers2` tag at: when it grows one to its next size, keeping 2 null bytes after the content, and that it keeps a tag's size when its content shrinks. | Adds its tracks |
| `check_path_normalization` | That serato-tools finds a track given its path with the accents spelled the other way (NFD where Serato stored NFC), which 6.0.4 fixes: setting a database value, removing a track, and adding a track to a crate it's already in. | Adds its tracks and a crate |
| `check_usb_export` | That one USB export to a blank drive works in Serato on another computer: a root crate, crates and subcrates, smart crates, the crate order, tracks that share a filename, and replacing an earlier export's library while keeping the drive's History. | No: it exports a library of its own |
