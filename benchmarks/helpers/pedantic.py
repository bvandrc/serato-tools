"""Building what a `benchmark.pedantic` setup returns: the arguments its target is called with."""

from typing import Any


def target_args(*args: Any, **kwargs: Any) -> tuple[tuple[Any, ...], dict[str, Any]]:
    """The arguments to call the benchmark's target with, positional and keyword, as a setup returns them."""
    return args, kwargs
