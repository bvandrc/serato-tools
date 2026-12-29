from pathlib import Path

import pytest
from mutagen.id3 import POPM, TXXX, Encoding
from mutagen.mp3 import MP3

from serato_tools.track import Track
from serato_tools.track_rating import TrackRating

from test.helpers.track_tags import add_id3_frames


@pytest.mark.parametrize(
    "popm_rating, stars",
    [
        # Serato's own
        (0, 0),
        (1, 1),
        (64, 2),
        (128, 3),
        (196, 4),
        (255, 5),
        # another tool's, which Serato shows as the nearest star count
        (30, 1),
        (100, 2),
        (160, 3),
        (230, 5),
    ],
)
def test_reads_the_stars_serato_shows(mp3: Path, popm_rating: int, stars: int):
    add_id3_frames(mp3, POPM(email="Serato", rating=popm_rating, count=0))
    assert TrackRating(mp3).get_stars() == stars


def test_reads_no_rating_as_0_stars(mp3: Path):
    assert TrackRating(mp3).get_stars() == 0


def test_reads_a_rating_without_a_play_counter(mp3: Path):
    # the counter is optional in ID3, and mutagen's frame then has no `count`
    add_id3_frames(mp3, POPM(email="Serato", rating=196))
    rating = Track(mp3).rating
    assert rating.get_stars() == 4
    rating.set_stars(5)
    rating.save()
    assert MP3(mp3)[TrackRating.POPM_KEY].rating == 255


def test_set_stars_writes_seratos_rating_on_save(mp3: Path):
    rating = TrackRating(mp3)
    rating.set_stars(3)
    assert TrackRating(mp3).get_stars() == 0, "not written until saved"
    assert rating.save() is True

    frame = MP3(mp3)[TrackRating.POPM_KEY]
    assert (frame.email, frame.rating, frame.count) == ("Serato", 128, 0), "as Serato writes 3 stars"


def test_clearing_keeps_the_frame_at_0(mp3: Path):
    add_id3_frames(mp3, POPM(email="Serato", rating=196, count=0))
    rating = TrackRating(mp3)
    rating.set_stars(0)
    rating.save()
    assert MP3(mp3)[TrackRating.POPM_KEY].rating == 0, "kept, as Serato keeps it"


def test_clearing_a_track_never_rated_changes_nothing(mp3: Path):
    rating = TrackRating(mp3)
    rating.set_stars(0)
    assert not rating.has_changed
    rating.set_stars(3)
    rating.set_stars(0)
    assert not rating.has_changed, "nor clearing one that was set but not saved"


@pytest.mark.parametrize("stars", [-1, 6, 2.5, True])
def test_set_stars_raises_for_anything_but_0_to_5(mp3: Path, stars):
    with pytest.raises(ValueError, match="0 to 5 stars"):
        TrackRating(mp3).set_stars(stars)


def test_emoji(mp3: Path):
    rating = TrackRating(mp3)
    assert rating.get_emoji() == "", "none"
    rating.set_emoji("🔥")
    rating.save()

    frame = MP3(mp3)[TrackRating.EMOJI_KEY]
    assert (frame.encoding, frame.text) == (Encoding.UTF8, ["🔥"]), "as Serato writes it"
    saved = TrackRating(mp3)
    assert saved.get_emoji() == "🔥"

    saved.set_emoji("")
    saved.save()
    assert TrackRating.EMOJI_KEY not in MP3(mp3), "removed"


def test_saving_the_rating_leaves_the_emoji_frame_as_written(mp3: Path):
    add_id3_frames(mp3, TXXX(encoding=Encoding.UTF16, desc=TrackRating._EMOJI_DESC, text=["😀"]))
    rating = TrackRating(mp3)
    rating.set_stars(5)
    rating.save()
    assert MP3(mp3)[TrackRating.EMOJI_KEY].encoding == Encoding.UTF16


def test_has_changed(mp3: Path):
    rating = TrackRating(mp3)
    assert not rating.has_changed, "as read"
    rating.set_stars(2)
    assert rating.has_changed, "set"
    rating.save()
    assert not rating.has_changed, "saved"
    rating.set_emoji("😀")
    assert rating.has_changed, "emoji set"
    rating.set_emoji("")
    assert not rating.has_changed, "emoji set back"
