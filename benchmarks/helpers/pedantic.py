"""What a `benchmark.pedantic` setup returns: the arguments its target is called with."""

from typing import Any

# pytest-codspeed types `setup` as returning anything, though it unpacks the result as positional and keyword arguments
# (its PedanticOptions.setup_and_get_args_kwargs returns this), and names no type for it
type SetupResult = tuple[tuple[Any, ...], dict[str, Any]]


def target_args(*args: Any) -> SetupResult:
    """`args` as a setup returns them, to call the benchmark's target with."""
    return args, {}
