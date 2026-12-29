"""The rating Serato 4 sets for a track, and the emoji it shows the rating with. Needs the `track_tags` extra."""

from mutagen.id3 import POPM, TXXX, Encoding

from serato_tools.utils.track_tags import ID3FileOrPath, ID3FileTag, del_tag


class TrackRating(ID3FileTag):
    """The track's star rating, 0 to 5, and the emoji Serato shows it with, which Serato 4 sets.

    Serato 4 keeps the rating in the file's `POPM` frame with email `Serato`, and the emoji in a
    `TXXX:Serato Rating Emoji` frame. Its library database holds both too, but `database V2` doesn't, so Serato shows a
    rating set here only once it reads the file again, when the track is loaded.

    Only Serato's own `POPM` frame is read: Serato also shows Windows' (email `Windows Media Player 9 Series`), at least
    when the file has no rating of Serato's, which this reads as no rating (#367).
    """

    _POPM_EMAIL = "Serato"
    POPM_KEY = f"POPM:{_POPM_EMAIL}"
    _EMOJI_DESC = "Serato Rating Emoji"
    EMOJI_KEY = f"TXXX:{_EMOJI_DESC}"
    # the POPM rating Serato writes for each star count, from 0 (cleared) to 5
    _STAR_RATINGS = (0, 1, 64, 128, 196, 255)

    def __init__(self, file: ID3FileOrPath):
        super().__init__(file)
        frame = self.tagfile.get(self.POPM_KEY)
        self._popm_rating: int | None = frame.rating if frame is not None else None
        # a frame may leave the play counter out, when mutagen doesn't set `count`
        self._popm_count: int = getattr(frame, "count", 0)
        emoji_frame = self.tagfile.get(self.EMOJI_KEY)
        self._emoji: str = str(emoji_frame.text[0]) if emoji_frame is not None and emoji_frame.text else ""
        # the values the tagfile holds, saved to disk or not, so _write_to_tagfile can tell if there's anything to write
        self._tagged = (self._popm_rating, self._emoji)

    def __str__(self) -> str:
        return f"stars: {self.get_stars()}\nemoji: {self._emoji}"

    def get_stars(self) -> int:
        """The track's rating, as Serato shows it: 1 to 5 stars, or 0 if it has none.

        A value Serato didn't write, set by another tool in Serato's frame, is read as Serato shows it: the nearest star
        count.
        """
        rating = self._popm_rating
        if rating is None:
            return 0
        if rating in self._STAR_RATINGS:
            return self._STAR_RATINGS.index(rating)
        # Serato reads any other as rating / 255, shown rounded to stars; never halfway, as 255 is odd
        return round(rating / 255 * 5)

    def set_stars(self, stars: int):
        """Sets the rating, 0 to 5 stars, 0 clearing it, in memory; call `save()` to write it to the file.

        Writes Serato's own `POPM` frame, which it keeps with a rating of 0 when cleared, as Serato does. Clearing the
        rating of a file without one changes nothing. Raises ValueError for any other number.
        """
        if not isinstance(stars, int) or isinstance(stars, bool) or not 0 <= stars <= len(self._STAR_RATINGS) - 1:
            raise ValueError(f"a rating is 0 to 5 stars, not {stars!r}")
        tagged_rating, _ = self._tagged
        # back to no rating for a file without one, even if one was set since and not saved
        self._popm_rating = None if stars == 0 and tagged_rating is None else self._STAR_RATINGS[stars]

    def get_emoji(self) -> str:
        """The emoji Serato shows the rating with, or `""` if the track has none, which Serato shows as a star."""
        return self._emoji

    def set_emoji(self, emoji: str):
        """Sets the emoji Serato shows the rating with, in memory; call `save()` to write it to the file.

        `""` removes it, so Serato shows a star. Serato itself writes `★` when the star is chosen again.
        """
        self._emoji = emoji

    @property
    def has_changed(self) -> bool:
        """Whether the rating or emoji differs from the file's as read or last saved, so that saving would change them."""
        return (self._popm_rating, self._emoji) != self._tagged

    def _write_to_tagfile(self) -> bool:
        if not self.has_changed:
            return False
        tagged_rating, tagged_emoji = self._tagged
        # only the frame that changed, so the other is left as written
        if self._popm_rating != tagged_rating and self._popm_rating is not None:
            self.tagfile[self.POPM_KEY] = POPM(email=self._POPM_EMAIL, rating=self._popm_rating, count=self._popm_count)
        if self._emoji != tagged_emoji:
            if self._emoji:
                # UTF-8, as Serato writes it
                self.tagfile[self.EMOJI_KEY] = TXXX(encoding=Encoding.UTF8, desc=self._EMOJI_DESC, text=[self._emoji])
            else:
                del_tag(self.tagfile, self.EMOJI_KEY)
        self._tagged = (self._popm_rating, self._emoji)
        return True
