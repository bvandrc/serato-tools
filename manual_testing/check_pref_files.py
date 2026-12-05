"""Checks that Serato takes the crate order and collapsed crates `CrateOrder` and `CollapsedCrates` write, and keeps
them as written.

Changes your own library's `neworder.pref` and `collapsed.pref`, restoring them at the end: it moves your last top-level
crate to the top, and collapses your first expanded crate with subcrates, both checked in one opening of Serato.

Run from the repo root: `python -m manual_testing.check_pref_files`.
"""

import difflib
from pathlib import Path

from serato_tools.library import Library, split_crate_name
from serato_tools.pref_files import CollapsedCrates, CrateOrder
from serato_tools.utils.serato_install import get_installed_seratos

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, print_summary, run
from manual_testing.helpers.serato import wait_for_serato


def lines_changed(written: bytes, path: Path) -> str:
    """How Serato rewrote a pref file we wrote, line by line, or that it kept it."""
    after = path.read_bytes()
    if after == written:
        return "kept as written"
    diff = difflib.unified_diff(
        written.decode("utf-16-be").split("\n"), after.decode("utf-16-be").split("\n"), lineterm="", n=0
    )
    return "rewritten:\n  " + "\n  ".join(list(diff)[2:])


def groups_of(order: CrateOrder) -> dict[str, list[str]]:
    """The crates in the crate order, grouped under each top-level crate, as Serato lists them.

    Leaves out the Stems crate, which Serato always shows above the others, wherever the file lists it.
    """
    groups: dict[str, list[str]] = {}
    for name in order.crates:
        if (group := split_crate_name(name)[0]) != Library.STEMS_CRATE_NAME:
            groups.setdefault(group, []).append(name)
    return groups


# a pref file changed in memory, with what Serato should then show
type Change = tuple[CrateOrder | CollapsedCrates, str]


def change_crate_order() -> Change | str:
    """Moves the last top-level crate, with its subcrates, to the top; or why it can't."""
    order = CrateOrder()
    groups = groups_of(order)
    if len(groups) < 2:
        return "Crate order not checked: the library needs at least two top-level crates"
    # the last in the file, moved above the first, which naming in the question rules out Serato having shown it first
    # anyway, sorted some other way
    first, *_, moved = groups
    # just above the first, leaving the Stems crate where the file had it
    rest = [name for name in order.crates if name not in groups[moved]]
    at = rest.index(groups[first][0])
    order.crates = [*rest[:at], *groups[moved], *rest[at:]]
    return order, f'"{moved}" is listed first in the sidebar, above "{first}"'


def change_collapsed_crates() -> Change | str:
    """Collapses the first expanded crate with subcrates, or expands one if they're all collapsed; or why it can't."""
    # Serato 4 keeps which crates are collapsed in its own library database, so a crate this picks as expanded may
    # already be collapsed there (serato_v4_findings.md, steps 6 and 7)
    if any(install.major is not None and install.major >= 4 for install in get_installed_seratos()):
        return f"Collapsed crates not checked: Serato 4 doesn't read {CollapsedCrates.FILENAME}"
    # Serato writes it only once a crate is collapsed
    if not CollapsedCrates.DEFAULT_FILE.exists():
        return f"Collapsed crates not checked: the library has no {CollapsedCrates.FILENAME}"
    collapsed = CollapsedCrates()
    parents = [group for group, names in groups_of(CrateOrder()).items() if len(names) > 1]
    if not parents:
        return "Collapsed crates not checked: none of the library's crates has subcrates"
    # collapsing one that's expanded, which adds it to the file, or else expanding one
    if expanded := next((p for p in parents if p not in collapsed.crates), None):
        collapsed.crates.append(expanded)
        return collapsed, f'"{expanded}" is collapsed, hiding its subcrates, where it was expanded'
    collapsed.crates.remove(parents[0])
    return collapsed, f'"{parents[0]}" is expanded, showing its subcrates, where it was collapsed'


def check():
    results: list[str] = []
    with reverting_library():
        changes: list[Change] = []
        for change in (change_crate_order(), change_collapsed_crates()):
            if isinstance(change, str):
                results.append(change)
            else:
                changes.append(change)
        # both in one opening of Serato
        written = {}
        for pref_file, _ in changes:
            pref_file.save()
            written[pref_file.filepath] = pref_file.filepath.read_bytes()
        if changes:
            wait_for_serato(running=True)
            results += [f"{expected}: {'yes' if ask(f'In Serato, {expected}?') else 'no'}" for _, expected in changes]
            wait_for_serato(running=False)
            results += [f"{path.name}: {lines_changed(data, path)}" for path, data in written.items()]
    print_summary("Crate order and collapsed crates", results)


if __name__ == "__main__":
    run(check)
