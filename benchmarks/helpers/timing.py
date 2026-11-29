"""How the benchmarks are timed."""

# the rounds a benchmark runs when each needs its own untimed setup, such as a fresh copy of the library: enough for
# the fastest, which the regression check compares, to settle
ROUNDS = 5
