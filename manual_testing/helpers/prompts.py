"""Running a check: showing what to do in Serato, asking what it showed, and printing the results."""

import io
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping


def pause(instructions: str):
    """Shows what to do in Serato, and waits for Enter."""
    input(f"\n{instructions.strip()}\n\nPress Enter when done... ")


def ask(question: str) -> bool:
    """Asks a yes or no question."""
    while True:
        answer = input(f"{question} [y/n] ").strip().casefold()
        if answer in {"y", "n"}:
            return answer == "y"


def ask_or_note(question: str) -> str | None:
    """Asks a yes or no question about what Serato shows: None for a yes, and for a no, what it shows instead, if you
    say ("" if not)."""
    if ask(question):
        return None
    return input("    What does it show instead? ").strip()


def answered(note: str | None, yes: str, no: str) -> str:
    """`ask_or_note`'s answer, to print: `yes` for a yes, and for a no, `no` and what Serato shows instead, if given."""
    if note is None:
        return yes
    return f"{no}: {note}" if note else no


def print_summary(title: str, lines: Iterable[str]):
    """Prints the check's results, to copy into manual_testing/results.md."""
    print(f"\n=== {title} ===")
    for line in lines:
        print(f"- {line}")


type Tree = Mapping[str, Tree]


def print_tree(root: str, tree: Tree):
    """Prints `root` with `tree` below it, each label's children nested under it, in their order."""

    def lines(subtree: Tree, indent: str) -> Iterator[str]:
        for i, (label, children) in enumerate(subtree.items()):
            last = i == len(subtree) - 1
            yield f"{indent}{'└── ' if last else '├── '}{label}"
            yield from lines(children, indent + ("    " if last else "│   "))

    print(f"\n{root}")
    for line in lines(tree, ""):
        print(line)


def run(main: Callable[[], None]):
    """Runs a check's `main`, leaving Ctrl+C's traceback out."""
    # the tracks' names aren't all in a Windows console's code page
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
