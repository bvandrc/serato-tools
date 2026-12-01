# Manual checks

Scripts that check what serato_tools does with Serato itself, where the tests can't. Unlike the tests, they need Serato DJ Pro or Lite, and nothing runs them in CI.

Each one is run from the repo root, in the `.venv`, with `python -m manual_testing.<check>`. It walks you through what to check in Serato, and prints a summary to record in [RESULTS.md](RESULTS.md).

- **Files:** each check's track files go in their own folder in `serato-tools-checks`, in the system's temp folder. The check deletes it at the end.

| Check | What it checks | Changes your library |
| --- | --- | --- |
| `check_usb_export` | That one USB export to a blank drive works in Serato on another computer: a root crate, crates and subcrates, smart crates, the crate order, tracks that share a filename, and replacing an earlier export's library while keeping the drive's History. | No: it exports a library of its own |
