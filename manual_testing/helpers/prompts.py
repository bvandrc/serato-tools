"""Running a check: showing what to do in Serato, asking what it showed, and printing the results."""

import io
import sys
from collections.abc import Callable, Iterable


def pause(instructions: str):
    """Shows what to do in Serato, and waits for Enter."""
    input(f"\n{instructions.strip()}\n\nPress Enter when done... ")


def ask(question: str) -> bool:
    """Asks a yes or no question."""
    while True:
        answer = input(f"{question} [y/n] ").strip().casefold()
        if answer in {"y", "n"}:
            return answer == "y"


def print_summary(title: str, lines: Iterable[str]):
    """Prints the check's results, to copy into manual_testing/RESULTS.md."""
    print(f"\n=== {title} ===")
    for line in lines:
        print(f"- {line}")


def run(main: Callable[[], None]):
    """Runs a check's `main`, leaving Ctrl+C's traceback out."""
    # the tracks' names aren't all in a Windows console's code page
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
