"""Deprecated: moved to `serato_tools.base.track_tags`, which this re-exports until the next major version.

Like `serato_tools.base.track_tags`, it needs the `track_tags` extra (mutagen) to import."""

# star import: the old module's public names, typed as in the new one, and none to keep in sync by hand
from serato_tools.base.track_tags import *  # noqa: F403
from serato_tools.utils.warn import warn_deprecated

warn_deprecated("serato_tools.utils.track_tags is deprecated: import from serato_tools.base.track_tags")
