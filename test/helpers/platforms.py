"""Marks for tests that only make sense on one OS family, each skipped on the others."""

import os
import sys

import pytest

WINDOWS_ONLY = pytest.mark.skipif(os.name != "nt", reason="Windows drive letters and backslash separators")
POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="POSIX paths")
MACOS_ONLY = pytest.mark.skipif(sys.platform != "darwin", reason="macOS matches names in either Unicode normalization")
NOT_MACOS = pytest.mark.skipif(sys.platform == "darwin", reason="macOS matches names in either Unicode normalization")
