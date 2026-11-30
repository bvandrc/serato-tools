# Manual checks

Scripts that check what serato_tools assumes Serato does, by having you do something in Serato and then reading what it wrote. Unlike the tests, they need Serato DJ Pro or Lite, and nothing runs them in CI. Run them again after a Serato update, or before changing code that relies on what they check.

Each one is run from the repo root, in the `.venv`, with `python -m manual_testing.<check>`. It walks you through what to do in Serato, prints a summary to record below, and then puts everything back as it was.

- **Your library:** the checks that change your own library, since Serato reads only that one, first copy its database and pref files to `<name>.backup` beside them. At the end, even if the check fails or you stop it, they put the files back once Serato is closed. If a check can't (the process is killed), the next one refuses to run until you rename the backups back.
- **Opening and closing Serato:** the checks do it themselves, asking you to confirm once it has loaded your library. They close it as its window's close button does, never forcing it, and wait for its process to exit, since it saves the library for a few seconds after its window closes. Where they can't (Serato isn't where its installer puts it, or a dialog holds it open), they ask you to. A check that writes your library files closes Serato first, so it doesn't save over them.

| Check | What it checks | Changes your library, until it ends |
| --- | --- | --- |
| `check_pref_files` | Whether Serato takes the crate order and collapsed crates `CrateOrder` and `CollapsedCrates` write, and keeps them as written. | Changes `neworder.pref` and `collapsed.pref` |

## Results

Record each run: the date, Serato version and OS, and the summary the check printed.

### `check_pref_files`

_Not run yet._
