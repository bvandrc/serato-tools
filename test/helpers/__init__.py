"""Helpers shared by the test modules that aren't fixtures (those are in test/conftest.py), a module for each kind.

- `files`: copies of fixtures, and mock files.
- `bin_files`: the database and crate fixtures, a library folder built from them, and reading a saved file's tracks.
- `pref_files`: the pref file fixtures, and reading a saved one back.
- `track_tags`: the test mp3 and copies of it with tags removed, AIFFs with its tags or none, and reading and adding its
  tags. Needs the track_tags extra.
- `cli`: running a console script with a command line.
- `platforms`: marks for tests that only make sense on one OS family.
- `serato_apps`: a macOS Serato app with only its Info.plist.
- `sqlite_library`: a Serato 4 library database built from Serato's schema.
"""
