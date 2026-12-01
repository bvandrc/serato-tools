"""Deprecated: moved to `serato_tools.base.bin_file_base`, which this re-exports until the next major version."""

# star import: the old module's public names, typed as in the new one, and none to keep in sync by hand
from serato_tools.base.bin_file_base import *  # noqa: F403
from serato_tools.utils.warn import warn_deprecated

warn_deprecated("serato_tools.utils.bin_file_base is deprecated: import from serato_tools.base.bin_file_base")
