"""How the benchmarks are timed, and the workload their accepted ranges are measured in."""

import struct

# the rounds a benchmark runs when each needs its own untimed setup, such as a fresh copy of the library: enough for
# the fastest, which the regression check compares, to settle
ROUNDS = 5

# CPU time rather than wall-clock time, unless the command line names another timer: on a shared runner, time spent
# waiting for other processes varied a benchmark's fastest round by up to a third between runs, and CPU time by a tenth
DEFAULT_TIMER = "time.process_time"


def calibration_workload() -> int:
    """A fixed amount of the work the package spends its time on, which no change to it can speed up or slow down.

    Packs and unpacks entry headers, encodes paths as UTF-16, and fills a dict and a list, as parsing and saving a
    library does. A benchmark's accepted range is in multiples of its time, so the range holds on a faster or slower
    machine. Returns a number only so the work isn't optimized away.
    """
    entries: list[bytes] = []
    seen: dict[str, int] = {}
    for i in range(20_000):
        path = f"Music/Artist {i % 1500} - Track {i}.mp3"
        data = path.encode("utf-16-be")
        header = struct.pack(">4sI", b"pfil", len(data))
        _, length = struct.unpack(">4sI", header)
        seen[path.upper()] = length
        entries.append(header + data)
    return len(b"".join(entries)) + len(seen)
