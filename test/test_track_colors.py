import pytest

from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.utils.track_colors import TrackColors


@pytest.mark.parametrize("color", list(TrackColors), ids=lambda color: color.name)
def test_each_color_converts_to_the_databases_int_and_back(color: TrackColors):
    assert TrackColors.from_int(color.as_int) is color


def test_as_int_is_the_colors_rgb_value():
    assert TrackColors.PURPLE.as_int == 0xBB99FF


@pytest.mark.parametrize("color", [0x123456, -1, 0x1000000], ids=["not in the picker", "negative", "over 3 bytes"])
def test_from_int_raises_for_a_color_serato_doesnt_offer(color: int):
    with pytest.raises(ValueError):  # noqa: PT011  # each case's own message
        TrackColors.from_int(color)


def test_track_cues_v2_still_has_them():
    assert TrackCuesV2.TrackColors is TrackColors
