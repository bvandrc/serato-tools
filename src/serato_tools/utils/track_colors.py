"""The track colors Serato offers, for a track's tags, its database, and its SQLite library alike."""

from enum import Enum, unique


# named for how each looks in Serato DJ Pro's track color picker: the library column shows each one differently, e.g.
# WHITE as 333333 (see docs/colors.md)
@unique
class TrackColors(Enum):
    """The colors in Serato DJ Pro's track color picker, each as the RGB bytes a track's tags store it as, in `Serato
    Markers2`'s color entry.

    The database and the SQLite library store the same color as an int, 0xRRGGBB: see `as_int` and `from_int`.
    """

    PINK = b"\xff\x99\xff"
    DARKPINK = b"\xff\x99\xdd"
    PINKRED = b"\xff\x99\xbb"
    RED = b"\xff\x99\x99"
    ORANGE = b"\xff\xbb\x99"
    YELLOWORANGE = b"\xff\xdd\x99"
    YELLOW = b"\xff\xff\x99"
    LIMEGREEN1 = b"\xdd\xff\x99"
    LIMEGREEN2 = b"\xbb\xff\x99"
    LIMEGREEN3 = b"\x99\xff\x99"
    LIMEGREEN4 = b"\x99\xff\xbb"
    SEAFOAM = b"\x99\xff\xdd"
    CYAN = b"\x99\xff\xff"
    LIGHTBLUE = b"\x99\xdd\xff"
    BLUE1 = b"\x99\xbb\xff"
    BLUE2 = b"\x99\x99\xff"
    PURPLE = b"\xbb\x99\xff"
    MAGENTA = b"\xdd\x99\xff"
    # also what Serato writes for a newly analyzed track
    WHITE = b"\xff\xff\xff"
    GREY = b"\xbb\xbb\xbb"
    BLACK = b"\x99\x99\x99"

    @property
    def as_int(self) -> int:
        """The color as the database and the SQLite library store it: 0xRRGGBB."""
        return int.from_bytes(self.value, "big")

    @classmethod
    def from_int(cls, color: int) -> "TrackColors":
        """The color the database or the SQLite library stores as `color` (0xRRGGBB).

        Raises ValueError for one that isn't in Serato's color picker.
        """
        if not 0 <= color <= 0xFFFFFF:  # three bytes
            raise ValueError(f"not a color: {color:#x}")
        return cls(color.to_bytes(3, "big"))
