"""Building what a `benchmark.pedantic` setup returns: the arguments its target is called with."""

from typing import Any


def target_args(*args: Any) -> tuple[tuple[Any, ...], dict[str, Any]]:
    """`args` as a setup returns them, positional and keyword, to call the benchmark's target with."""
    return args, {}
