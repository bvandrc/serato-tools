"""Helpers shared by the benchmark modules that aren't fixtures (those are in benchmarks/conftest.py), a module for each
kind.

- `library`: a synthetic library as large as a big real one, built from the test suite's fixtures.
- `pedantic`: building what a `benchmark.pedantic` setup returns.
- `files`: creating a track file, and the small mp3 a benchmark copies to each track it tags.
"""
