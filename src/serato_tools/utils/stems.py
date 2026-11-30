"""Finding the stems files Serato keeps beside a track.

Internal to the package, not part of its API: these names can change in any release, as `_`-prefixed ones can.
"""

import os
import re
from collections import defaultdict

# the extension of the file Serato keeps a track's stems in, beside the track
STEMS_EXTENSION = ".serato-stems"

# a stems file's name without its extension, as the track's name and the separation's version after it. The version is
# two numbers, so another track's never matches: A.1.mp3's A.1.1.2.serato-stems has three after "A".
_VERSIONED_NAME = re.compile(r"(.*)\.\d+\.\d+")


class StemsFinder:
    """Finds tracks' stems files, listing each folder once, the first time one of its tracks is looked up.

    Keep one for a pass over many tracks, which otherwise lists each track's folder once for every track in it. A
    folder's files are read only once, so a stems file added to it later isn't found.
    """

    def __init__(self):
        # each folder's stems files, by the casefolded name of each track they can belong to
        self._folders: dict[str, dict[str, list[str]]] = {}

    def find(self, track_path: str) -> list[str]:
        """The stems files beside the track at `track_path`, sorted, as `Library.find_stems_files` finds them."""
        folder, filename = os.path.split(track_path)
        if folder not in self._folders:
            self._folders[folder] = _stems_by_track_name(folder)
        return sorted(self._folders[folder].get(os.path.splitext(filename)[0].casefold(), []))


def _stems_by_track_name(folder: str) -> dict[str, list[str]]:
    """Each stems file in `folder`, under the casefolded name of each track it can belong to."""
    try:
        filenames = os.listdir(folder or os.curdir)
    except OSError:
        # its folder is gone, so it has none
        return {}
    by_name: defaultdict[str, list[str]] = defaultdict(list)
    for filename in filenames:
        # ignoring case, since Serato runs on case-insensitive filesystems, where the library's path for a track may
        # differ in case from its file's
        if not filename.casefold().endswith(STEMS_EXTENSION):
            continue
        name = filename[: -len(STEMS_EXTENSION)]
        path = os.path.join(folder, filename)
        by_name[name.casefold()].append(path)
        # Serato names it with the separation's version, `A.1.2.serato-stems` for `A.mp3`, so it's also the stems of the
        # track named without the version
        if versioned := _VERSIONED_NAME.fullmatch(name):
            by_name[versioned[1].casefold()].append(path)
    return by_name
