"""Checks benchmark timings against their accepted ranges in limits.toml, and against a baseline's, and prints a table.

Run as `python -m benchmarks.tools.compare HEAD.json [HEAD.json ...] [--baseline BASE.json ...]`, with the JSON files
`pytest --benchmark-json` writes. A benchmark's time is its fastest round across all of a version's files, so timing each
version more than once, alternating between them, takes the noise of any one run out.

Exits 1, after printing the table, if a benchmark is outside its accepted range, has no range, or is more than
`max_regression` slower than the baseline.
"""

import argparse
import json
import sys
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

LIMITS_FILE = Path("benchmarks/limits.toml")
CALIBRATION = "test_calibration"
# how much wider than a benchmark's time --suggest-ranges makes its range, either way, when it has no data on how much
# the benchmark varies between machines
DEFAULT_RANGE_WIDTH = 0.25


@dataclass(frozen=True)
class Limits:
    """limits.toml: the regression allowed against a baseline, and each benchmark's accepted range."""

    max_regression: float
    # each benchmark's lowest and highest time, in multiples of the calibration workload's
    ranges: Mapping[str, tuple[float, float]]

    @classmethod
    def load(cls, path: Path = LIMITS_FILE) -> "Limits":
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        return cls(data["max_regression"], {name: (low, high) for name, (low, high) in data["ranges"].items()})


def fastest_times(files: Sequence[str]) -> dict[str, float]:
    """Each benchmark's fastest round, in seconds, across `files`: those a run that raised didn't record are left out."""
    times: dict[str, float] = {}
    for file in files:
        for benchmark in json.loads(Path(file).read_text(encoding="utf-8"))["benchmarks"]:
            name, fastest = benchmark["name"], benchmark["stats"]["min"]
            times[name] = min(fastest, times.get(name, fastest))
    return times


@dataclass(frozen=True)
class Row:
    name: str
    seconds: float
    # in multiples of the calibration workload's time
    relative: float
    baseline_seconds: float | None
    accepted: tuple[float, float] | None
    problems: tuple[str, ...]


def check(head: Mapping[str, float], baseline: Mapping[str, float] | None, limits: Limits) -> list[Row]:
    """A row for each benchmark `head` timed, with what's wrong with its time, if anything."""
    if CALIBRATION not in head:
        raise ValueError(f"{CALIBRATION} wasn't timed, so no time can be checked against its range")
    calibration = head[CALIBRATION]
    rows: list[Row] = []
    for name, seconds in sorted(head.items()):
        if name == CALIBRATION:
            continue
        relative = seconds / calibration
        accepted = limits.ranges.get(name)
        baseline_seconds = baseline.get(name) if baseline is not None else None
        problems: list[str] = []
        if accepted is None:
            problems.append(f"has no accepted range: add one to {LIMITS_FILE}")
        elif relative > accepted[1]:
            problems.append(f"slower than its range: fix the slowdown, or raise its range in {LIMITS_FILE}")
        elif relative < accepted[0]:
            problems.append(f"faster than its range: lower its range in {LIMITS_FILE}, to keep the speedup")
        if baseline_seconds is not None and seconds > baseline_seconds * (1 + limits.max_regression):
            problems.append(f"more than {limits.max_regression:.0%} slower than the baseline")
        rows.append(Row(name, seconds, relative, baseline_seconds, accepted, tuple(problems)))
    rows.extend(
        Row(name, 0, 0, None, accepted, (f"has a range in {LIMITS_FILE} but wasn't timed: remove it, or fix the run",))
        for name, accepted in sorted(limits.ranges.items())
        if name not in head
    )
    return rows


def _ms(seconds: float | None) -> str:
    if seconds is None:
        return ""
    ms = seconds * 1000
    # three significant figures for the fastest benchmarks, which take well under a millisecond
    return f"{ms:,.0f} ms" if ms >= 100 else f"{ms:.1f} ms" if ms >= 1 else f"{ms:.3f} ms"


def table(rows: Sequence[Row], calibration_seconds: float) -> str:
    """The rows as a Markdown table, for a job summary."""
    lines = [
        (
            "Times are each benchmark's fastest round, and ranges are in multiples of the calibration workload's "
            f"{_ms(calibration_seconds)}."
        ),
        "",
        "| Benchmark | Baseline | This version | Change | x calibration | Accepted range | |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        change = f"{row.seconds / row.baseline_seconds - 1:+.1%}" if row.baseline_seconds else ""
        accepted = f"{row.accepted[0]:g} to {row.accepted[1]:g}" if row.accepted else ""
        status = "; ".join(row.problems) if row.problems else "ok"
        lines.append(
            f"| `{row.name}` | {_ms(row.baseline_seconds)} | {_ms(row.seconds)} | {change} | {row.relative:.3g} | "
            f"{accepted} | {status} |"
        )
    return "\n".join(lines)


def suggested_ranges(rows: Sequence[Row], width: float) -> str:
    """limits.toml's `ranges` lines for these times, each `width` wider either way."""
    return "\n".join(
        f"{row.name} = [{row.relative / (1 + width):.3g}, {row.relative * (1 + width):.3g}]"
        for row in rows
        if row.seconds
    )


# ruff: disable[T201]
def main():
    parser = argparse.ArgumentParser(
        description="Checks benchmark timings against their accepted ranges in limits.toml, and against a baseline's."
    )
    parser.add_argument("head", nargs="+", help="this version's pytest-benchmark JSON files")
    parser.add_argument("--baseline", nargs="*", default=[], help="the baseline's JSON files, to compare with")
    parser.add_argument(
        "--suggest_ranges",
        action="store_true",
        help=f"also print a range for each benchmark, {DEFAULT_RANGE_WIDTH:.0%} either side of its time, for limits.toml",
    )

    @dataclass
    class Args:
        head: list[str]
        baseline: list[str]
        suggest_ranges: bool

    args = Args(**vars(parser.parse_args()))
    head = fastest_times(args.head)
    baseline = fastest_times(args.baseline) if args.baseline else None
    rows = check(head, baseline, Limits.load())
    print(table(rows, head[CALIBRATION]))
    if args.suggest_ranges:
        print(f"\nSuggested ranges:\n\n```toml\n{suggested_ranges(rows, DEFAULT_RANGE_WIDTH)}\n```")
    if any(row.problems for row in rows):
        sys.exit(1)


# ruff: enable[T201]

if __name__ == "__main__":
    main()
