"""Checks that Serato 4 shows a track's rating and rating emoji that `Library.set_db_track_tags` set, right away,
without the track being loaded.

It sets them in the track file and in the home library's location database (`root.sqlite`), raising its revision, so
Serato syncs them into `master.sqlite` when it opens. The tracks:
- 4 stars, with the 🔥 emoji.
- 2 stars, with the star.

Run from the repo root: `python -m manual_testing.check_rating`.
"""

from serato_tools.library import Library
from serato_tools.track_rating import TrackRating

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_DIR, empty_dir, make_track

TITLE = "Rating and rating emoji"
FOLDER = CHECKS_DIR / "rating"
# each track's stars and emoji, by its title
RATINGS = {"4 stars, fire": (4, "🔥"), "2 stars, star": (2, "")}


def check():
    empty_dir(FOLDER)
    tracks = {title: make_track(FOLDER / f"{title}.mp3", title) for title in RATINGS}

    # added in Serato first, as the rating is set only on a track it holds
    wait_for_serato(running=True)
    pause(f"In Serato, add the folder {FOLDER} to the library (drag it in), without loading its tracks.")
    wait_for_serato(running=False)

    result = Library().set_db_tracks_tags(
        {tracks[title]: {"rating": stars, "rating_emoji": emoji} for title, (stars, emoji) in RATINGS.items()}
    )
    results = [f"Serato 4's library database changed: {result.sqlite_changed}"]

    wait_for_serato(running=True)
    for title, (stars, emoji) in RATINGS.items():
        shown = f"{stars} stars, shown as {emoji or 'the star'}"
        answer = ask(f'In Serato, without loading it, does "{title}" show {shown}?')
        results.append(f"{title}: {'shown' if answer else 'not shown'} before loading")
    wait_for_serato(running=False)
    for title, path in tracks.items():
        rating = TrackRating(path)
        results.append(f"{title}: the file has {rating.get_stars()} stars, emoji {rating.get_emoji() or 'none'!r}")
    print_summary(TITLE, results)


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
