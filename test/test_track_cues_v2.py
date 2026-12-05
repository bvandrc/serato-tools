import base64
import dataclasses
import re
import struct
import warnings
from collections.abc import Callable
from pathlib import Path

import pytest

from serato_tools.track_beatgrid import TrackBeatgrid
from serato_tools.track_cues_v1 import TrackCuesV1
from serato_tools.track_cues_v2 import TrackCuesV2, main
from serato_tools.utils.track_colors import TrackColors
from serato_tools.utils.track_tags import NoBeatgridError, NoCuesError

from test.helpers.cli import cli_args
from test.helpers.track_tags import (
    FIRST_CUE_POSITION,
    SNAPPED_CUE_POSITIONS,
    TEST_MP3,
    cue_positions,
    cues_v2_data,
    has_tags_v1,
)


def test_parse():
    tags = TrackCuesV2(cues_v2_data())
    assert list(map(str, tags.entries)) == [
        "TrackCuesV2.ColorEntry(field1=b'\\x00', color=b'\\x99\\xff\\x99')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=0, position=29, field4=b'\\x00', color=b'\\x88\\x00\\xcc', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=1, position=12829, field4=b'\\x00', color=b'\\x00\\xcc\\x00', field6=b'\\x00\\x00', name='LYRICS')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=2, position=51229, field4=b'\\x00', color=b'\\xcc\\xcc\\x00', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=3, position=64029, field4=b'\\x00', color=b'\\xcc\\x88\\x00', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=4, position=89629, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=5, position=102429, field4=b'\\x00', color=b'\\xcc\\xcc\\x00', field6=b'\\x00\\x00', name='LYRICS')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=6, position=153629, field4=b'\\x00', color=b'\\xcc\\x88\\x00', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=7, position=204829, field4=b'\\x00', color=b'\\x88\\x00\\xcc', field6=b'\\x00\\x00', name='')",
        "TrackCuesV2.BpmLockEntry(enabled=False)",
    ]
    assert tags.get_track_color_name() == "LIMEGREEN3", "the 99ff99 color"


def test_modify_entries():
    tags = TrackCuesV2(cues_v2_data())

    def rule(track: "TrackCuesV2.TrackCuesInfo") -> "TrackCuesV2.TrackCuesInfo | None":
        new_color = None
        if track.color is not None:
            new_color = dataclasses.replace(track.color, color=TrackColors.ORANGE.value)
        new_cues = [
            dataclasses.replace(c, color=TrackCuesV2.CueColors.RED.value, name="NEW" if c.name == "" else c.name)
            for c in track.cues
        ]
        return dataclasses.replace(track, color=new_color, cues=new_cues)

    tags.modify_entries(rule)

    assert list(map(str, tags.entries)) == [
        "TrackCuesV2.ColorEntry(field1=b'\\x00', color=b'\\xff\\xbb\\x99')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=0, position=29, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=1, position=12829, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='LYRICS')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=2, position=51229, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=3, position=64029, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=4, position=89629, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=5, position=102429, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='LYRICS')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=6, position=153629, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.CueEntry(field1=b'\\x00', index=7, position=204829, field4=b'\\x00', color=b'\\xcc\\x00\\x00', field6=b'\\x00\\x00', name='NEW')",
        "TrackCuesV2.BpmLockEntry(enabled=False)",
    ]
    assert tags._raw_data == cues_v2_data("_modified")


def edit_and_save(tags: TrackCuesV2, **save_kwargs: bool):
    tags.set_track_color(TrackColors.RED)
    tags.save(**save_kwargs)


def deprecated_keep(tags: TrackCuesV2):
    with warnings.catch_warnings(action="ignore", category=DeprecationWarning):
        tags.set_track_color(TrackColors.RED, delete_tags_v1=False)
    tags.save()


def deprecated_keep_after_another_edit(tags: TrackCuesV2):
    tags.set_beatgrid_locked(True)
    with warnings.catch_warnings(action="ignore", category=DeprecationWarning):
        tags.set_track_color(TrackColors.RED, delete_tags_v1=False)
    tags.save()


@pytest.mark.parametrize(
    "edit, kept",
    [
        pytest.param(edit_and_save, False, id="saving deletes it by default"),
        pytest.param(lambda tags: edit_and_save(tags, delete_tags_v1=False), True, id="delete_tags_v1=False keeps it"),
        pytest.param(lambda tags: tags.save(force=True), False, id="a forced save deletes it too"),
        pytest.param(deprecated_keep, True, id="the deprecated False on an edit still keeps it"),
        # as when the earlier edit asked to delete it
        pytest.param(deprecated_keep_after_another_edit, False, id="the deprecated False loses to another edit"),
    ],
)
def test_saving_deletes_tags_v1_unless_kept(mp3: Path, edit: Callable[[TrackCuesV2], object], kept: bool):
    assert has_tags_v1(mp3), "fixture has the v1 tag"
    edit(TrackCuesV2(mp3))
    assert has_tags_v1(mp3) == kept


def test_a_callback_may_edit_in_place():
    tags = TrackCuesV2(TEST_MP3)
    position = tags._from_entries().cues[0].position

    def rule(info: TrackCuesV2.TrackCuesInfo) -> TrackCuesV2.TrackCuesInfo:
        info.cues[0].position += 1000
        return info

    tags.modify_entries(rule)
    assert tags.has_changed
    data = tags._raw_data
    assert data is not None
    assert TrackCuesV2(data)._from_entries().cues[0].position == position + 1000


def test_has_changed(mp3: Path):
    tags = TrackCuesV2(mp3)
    original_color = TrackColors(tags.get_track_color())
    assert not tags.has_changed, "as read"
    tags.set_track_color(TrackColors.RED)
    assert tags.has_changed, "color changed"
    tags.modify_entries(dataclasses.replace)
    assert tags.has_changed, "an edit that changed nothing doesn't reset it"
    tags.set_track_color(original_color)
    assert not tags.has_changed, "color changed back"

    tags.set_track_color(TrackColors.RED)
    tags.modify_entries(dataclasses.replace)
    tags.save()
    assert not tags.has_changed, "saved"
    assert TrackCuesV2(mp3).get_track_color() == TrackColors.RED.value, (
        "a change then an edit that changes nothing, written"
    )


def test_set_beatgrid_locked():
    tags = TrackCuesV2(TEST_MP3)
    original_data = tags._raw_data
    assert tags.is_beatgrid_locked() is False
    tags.set_beatgrid_locked(False)
    assert tags._raw_data == original_data, "already unlocked, so no change"
    assert tags.tagfile is not None
    assert f"GEOB:{TrackCuesV1.GEOB_KEY}" in tags.tagfile, "an edit leaves the v1 tag in the tagfile; saving deletes it"
    tags.set_beatgrid_locked(True)
    data = tags._raw_data
    assert data is not None
    assert TrackCuesV2(data).is_beatgrid_locked() is True, "serialized"


def test_setting_a_missing_color_or_lock_adds_it(no_cues_mp3: Path):
    tags = TrackCuesV2(no_cues_mp3)
    assert tags.get_track_color_name() is None, "no color entry yet"
    tags.set_track_color(TrackColors.WHITE)
    tags.set_beatgrid_locked(False)
    assert tags.get_track_color() == TrackColors.WHITE.value
    assert tags.is_beatgrid_locked() is False
    # track_cues_v2_analyzed.bin is the tag Serato wrote for a newly analyzed track: white, unlocked
    assert tags._raw_data == cues_v2_data("_analyzed"), "the tag Serato writes"
    tags.set_beatgrid_locked(True)
    assert tags.is_beatgrid_locked() is True


# each a tag Serato wrote
@pytest.mark.parametrize(
    "name",
    [
        "_saved_loops",  # its base64 ends in a character Serato drops
        "_514_bytes",  # longer than 470 bytes
        "_flips",  # cues, a BPM lock, and then flips, in that order
        "_full_last_line",  # its base64 ends in a full line
        "_982_bytes",  # a 512-byte step past 470
        "_1494_bytes",  # two 512-byte steps past 470
    ],
)
def test_rewriting_keeps_seratos_bytes(name: str):
    data = cues_v2_data(name)
    tags = TrackCuesV2(data)
    tags.modify_entries(dataclasses.replace)
    assert tags._raw_data == data


# Serato 4 writes the payload's plain base64, keeping its padding: 0, 1, or 2 "=", by the payload's length
@pytest.mark.parametrize("padding", [0, 1, 2])
def test_parses_serato_4s_form(padding: int):
    tags = TrackCuesV2(cues_v2_data(f"_serato_4_padding_{padding}"))
    assert [type(entry) for entry in tags.entries] == [
        TrackCuesV2.ColorEntry,
        *[TrackCuesV2.CueEntry] * 6,
        TrackCuesV2.BpmLockEntry,
    ], "every entry, up to the last, beside the padding"
    tags.modify_entries(dataclasses.replace)
    rewritten = tags._raw_data
    assert rewritten is not None
    assert TrackCuesV2(rewritten).entries == tags.entries, "rewritten in Serato 3's form, which Serato 4 reads"


def test_shrinking_keeps_the_tags_size():
    tags = TrackCuesV2(cues_v2_data("_514_bytes"))
    # track_cues_v2_514_bytes.bin has cues and loops: without them, it needs well under 470 bytes
    tags.modify_entries(lambda info: dataclasses.replace(info, cues=[], loops=[]))
    rewritten = tags._raw_data
    assert rewritten is not None
    assert len(rewritten) == 514
    assert TrackCuesV2(rewritten).entries == tags.entries


# Serato grew a 470-byte tag to track_cues_v2_982_bytes.bin, one 512-byte step. 1494_bytes is two steps, and its
# entries need both. Giving a 470-byte tag either's entries should give the same bytes
@pytest.mark.parametrize("name", ["_982_bytes", "_1494_bytes"])
def test_outgrowing_the_tags_size_grows_it_as_serato_does(name: str):
    grown = cues_v2_data(name)
    tags = TrackCuesV2(cues_v2_data("_analyzed"))
    tags.modify_entries(lambda _: TrackCuesV2.TrackCuesInfo.from_entries(TrackCuesV2(grown).entries))
    assert tags._raw_data == grown


def tag_with_content_length(length: int) -> bytes:
    """A newly analyzed track's 470-byte tag, rewritten with a cue named so that the tag's content is `length` bytes."""
    for name_length in range(500):
        tags = TrackCuesV2(cues_v2_data("_analyzed"))
        cue = TrackCuesV2.CueEntry(
            b"\x00", 0, 1000, b"\x00", TrackCuesV2.CueColors.RED.value, b"\x00\x00", "x" * name_length
        )
        tags.modify_entries(lambda info, cue=cue: dataclasses.replace(info, cues=[cue]))
        assert tags._raw_data is not None
        if len(tags._raw_data.rstrip(b"\x00")) == length:
            return tags._raw_data
    raise ValueError(f"no cue name gives content of {length} bytes")


# Serato grew a 470-byte tag whose content was 469 or 470 bytes, but kept one whose content was 468 or less, checked by
# hand in Serato DJ Pro: it keeps 2 null bytes after the content
@pytest.mark.parametrize(
    "content_length, size",
    [
        (468, 470),
        (469, 982),  # 1 null byte would be left
        (470, 982),  # none would be left
    ],
)
def test_growing_keeps_two_null_bytes_as_serato_does(content_length: int, size: int):
    assert len(tag_with_content_length(content_length)) == size


def test_a_cue_past_8_raises():
    # cue 11 as found in a real tag, which Serato ignored: field4 cc and color cccccc
    cue_11 = bytes.fromhex("00 0a 00 02 14 98 cc cc cc cc 00 00 00")
    payload = b"\x01\x01" + b"CUE\x00" + struct.pack(">I", len(cue_11)) + cue_11 + b"\x00"
    with pytest.raises(ValueError, match="cue 11 is past Serato's 8 cue pads"):
        TrackCuesV2(b"\x01\x01" + base64.b64encode(payload))

    tags = TrackCuesV2(cues_v2_data("_analyzed"))
    cue_9 = TrackCuesV2.CueEntry(b"\x00", 8, 1000, b"\x00", TrackCuesV2.CueColors.RED.value, b"\x00\x00", "")
    with pytest.raises(ValueError, match="cue 9 is past Serato's 8 cue pads"):
        tags.modify_entries(lambda info: dataclasses.replace(info, cues=[cue_9]))


def test_snap_cues_to_beats():
    tags, beatgrid = TrackCuesV2(TEST_MP3), TrackBeatgrid(TEST_MP3)
    snapped = tags.snap_cues_to_beats(beatgrid, 1 / 16)
    # cues 3, 5, and 6 are 1 ms off their beats, which the default min_ms_change leaves alone
    SnappedCue = TrackCuesV2.SnappedCue
    assert snapped == [SnappedCue(0, 45104, 45146), SnappedCue(1, 67474, 67472), SnappedCue(3, 134451, 134449)]
    positions = cue_positions(tags)
    assert positions == SNAPPED_CUE_POSITIONS
    for position in positions:
        beat_position = beatgrid.get_beat_position(position)
        assert beat_position == pytest.approx(round(beat_position), abs=0.01), "on a beat"
    assert tags.has_changed


def test_snap_cues_to_beats_doesnt_count_a_cue_already_on_its_beat():
    tags, beatgrid = TrackCuesV2(TEST_MP3), TrackBeatgrid(TEST_MP3)
    beat = beatgrid.find_nearest_beat(FIRST_CUE_POSITION, 1)
    assert beat is not None

    def first_cue_on_beat(info: TrackCuesV2.TrackCuesInfo) -> TrackCuesV2.TrackCuesInfo:
        return dataclasses.replace(info, cues=[dataclasses.replace(info.cues[0], position=round(beat)), *info.cues[1:]])

    tags.modify_entries(first_cue_on_beat)
    with pytest.warns(UserWarning, match="snaps cues that are 1 ms off the beat"):
        snapped = tags.snap_cues_to_beats(beatgrid, 1 / 16, min_ms_change=0)  # 0 lets it snap to where it is
    assert [s.index for s in snapped] == [1, 2, 3, 4, 5], "every cue but the first, which was already on its beat"
    assert all(s.new_position != s.old_position for s in snapped), "only real moves"


def test_snap_cues_to_beats_outside_tolerance_leaves_cues():
    tags = TrackCuesV2(TEST_MP3)
    positions = cue_positions(tags)
    assert tags.snap_cues_to_beats(TrackBeatgrid(TEST_MP3), 1 / 1000) == []
    assert cue_positions(tags) == positions
    assert not tags.has_changed


def test_snap_cues_to_beats_without_a_cues_tag_raises(no_cues_mp3: Path):
    tags = TrackCuesV2(no_cues_mp3)
    with pytest.raises(NoCuesError) as caught:
        tags.snap_cues_to_beats(TrackBeatgrid(TEST_MP3), 1 / 8)
    assert caught.value.filepath == no_cues_mp3
    assert str(caught.value) == f"no Serato Markers2 tag: {no_cues_mp3}"
    assert not tags.has_changed


def test_snap_cues_to_beats_with_no_cues_in_the_tag_moves_nothing():
    tags = TrackCuesV2(TEST_MP3)
    tags.modify_entries(lambda info: dataclasses.replace(info, cues=[]))
    assert tags.snap_cues_to_beats(TrackBeatgrid(TEST_MP3), 1 / 8) == []


def test_snap_cues_to_beats_without_a_beatgrid_raises(no_beatgrid_mp3: Path):
    tags = TrackCuesV2(no_beatgrid_mp3)
    positions = cue_positions(tags)
    with pytest.raises(NoBeatgridError) as caught:
        tags.snap_cues_to_beats(TrackBeatgrid(no_beatgrid_mp3), 1 / 8)
    assert caught.value.filepath == no_beatgrid_mp3
    assert cue_positions(tags) == positions
    assert not tags.has_changed


def test_snap_cues_to_beats_warns_below_min_ms_change_2():
    tags = TrackCuesV2(TEST_MP3)
    with pytest.warns(UserWarning, match="min_ms_change=1") as caught:
        tags.snap_cues_to_beats(TrackBeatgrid(TEST_MP3), 1 / 8, min_ms_change=1)
    assert caught.pop(UserWarning).filename == __file__


def test_loop_fields():
    # track_cues_v2_saved_loops.bin is a tag Serato wrote with 4 loops, the second one locked
    loops = TrackCuesV2(cues_v2_data("_saved_loops"))._from_entries().loops
    assert [loop.color for loop in loops] == [b"\x27\xaa\xe1"] * 4
    assert [loop.locked for loop in loops] == [False, True, False, False]

    # a loop's color is bytes 15-17, after 4 bytes of ff and one 00
    serialized = dataclasses.replace(loops[0], color=b"\xcc\x00\x00")._serialize()
    assert serialized[10:20] == b"\xff\xff\xff\xff\x00\xcc\x00\x00\x00\x00"


def _entries_unlike_seratos() -> dict[str, tuple[type, bytes, str]]:
    """Serialized entries each changed in one way Serato never writes, by name, with the class to parse them with and
    the start of the error it raises."""
    loop = TrackCuesV2(cues_v2_data("_saved_loops"))._from_entries().loops[0]._serialize()
    info = TrackCuesV2(cues_v2_data())._from_entries()
    assert info.color is not None
    assert info.bpm_lock is not None
    color, cue, bpm_lock = info.color._serialize(), info.cues[0]._serialize(), info.bpm_lock._serialize()

    def changed(data: bytes, index: int, value: bytes) -> bytes:
        return data[:index] + value + data[index + len(value) :]

    return {
        "COLOR field1": (TrackCuesV2.ColorEntry, changed(color, 0, b"\x01"), "COLOR entry's field1 isn't"),
        "COLOR length": (TrackCuesV2.ColorEntry, color + b"\x00", "COLOR entry is 5 bytes, not 4"),
        "BPMLOCK length": (TrackCuesV2.BpmLockEntry, bpm_lock + b"\x00", "BPMLOCK entry is 2 bytes, not 1"),
        "CUE field1": (TrackCuesV2.CueEntry, changed(cue, 0, b"\x01"), "CUE entry's field1 isn't"),
        "CUE field4": (TrackCuesV2.CueEntry, changed(cue, 6, b"\x01"), "CUE entry's field4 isn't"),
        "CUE field6": (TrackCuesV2.CueEntry, changed(cue, 10, b"\x01"), "CUE entry's field6 isn't"),
        "CUE name without a null byte": (
            TrackCuesV2.CueEntry,
            cue[:-1],
            "CUE entry's name isn't followed by a null byte",
        ),
        "CUE bytes after the name": (
            TrackCuesV2.CueEntry,
            cue + b"\x00",
            "CUE entry's name isn't followed by a null byte",
        ),
        "LOOP field1": (TrackCuesV2.LoopEntry, changed(loop, 0, b"\x01"), "LOOP entry's field1 isn't"),
        "LOOP field5": (TrackCuesV2.LoopEntry, changed(loop, 10, b"\x00"), "LOOP entry's field5 isn't"),
        "LOOP field6": (TrackCuesV2.LoopEntry, changed(loop, 14, b"\x01"), "LOOP entry's field6 isn't"),
        "LOOP byte 18": (TrackCuesV2.LoopEntry, changed(loop, 18, b"\x01"), "LOOP entry's byte 18 isn't"),
        "LOOP bytes after the name": (
            TrackCuesV2.LoopEntry,
            loop + b"\x00",
            "LOOP entry's name isn't followed by a null byte",
        ),
    }


ENTRIES_UNLIKE_SERATOS = _entries_unlike_seratos()


@pytest.mark.parametrize(
    "entry_class, data, message", ENTRIES_UNLIKE_SERATOS.values(), ids=ENTRIES_UNLIKE_SERATOS.keys()
)
def test_an_entry_unlike_seratos_raises(entry_class, data: bytes, message: str):
    with pytest.raises(ValueError, match=re.escape(message)):
        entry_class._parse(data)


def test_two_color_entries_raise_on_an_edit():
    tags = TrackCuesV2(cues_v2_data())
    color = next(e for e in tags.entries if isinstance(e, TrackCuesV2.ColorEntry))
    tags.entries.append(color)
    with pytest.raises(ValueError, match="Multiple COLOR entries found"):
        tags.set_track_color(TrackColors.RED)


def cues_cli(path: Path, *args: str):
    """The `serato_snap_cues_v2` command line for `path` with `args`."""
    return cli_args("serato_snap_cues_v2", path, *args)


def snap_cues_cli(path: Path):
    """The command line that snaps `path`'s cues to its beats."""
    return cues_cli(path, "--snap_cues", "--snap_tolerance", "1/16")


def test_cli_snap_cues(mp3: Path):
    with snap_cues_cli(mp3) as out, pytest.raises(SystemExit):
        main()

    assert out.getvalue().splitlines() == ["Snapped cue 1 by 42 ms", "Snapped cue 2 by -2 ms", "Snapped cue 4 by -2 ms"]
    assert cue_positions(TrackCuesV2(mp3)) == SNAPPED_CUE_POSITIONS
    assert not has_tags_v1(mp3), "the CLI's save deletes the v1 tag"


def test_cli_snap_cues_without_a_beatgrid_exits_with_the_error(no_beatgrid_mp3: Path):
    before = no_beatgrid_mp3.read_bytes()
    with snap_cues_cli(no_beatgrid_mp3), pytest.raises(SystemExit) as caught:
        main()
    assert str(caught.value.code) == f"Can't snap the cues: no Serato BeatGrid tag: {no_beatgrid_mp3}"
    assert no_beatgrid_mp3.read_bytes() == before, "unchanged"


@pytest.mark.parametrize("name", ["purple", "PURPLE", "Purple"])
def test_cli_set_color_in_any_case(mp3: Path, name: str):
    with cues_cli(mp3, "--set_color", name), pytest.raises(SystemExit):
        main()
    assert TrackCuesV2(mp3).get_track_color() == TrackColors.PURPLE.value


def test_cli_set_color_unknown_raises_and_changes_nothing(mp3: Path):
    before = mp3.read_bytes()
    with (
        cues_cli(mp3, "--set_color", "mauve"),
        pytest.raises(ValueError, match=r"Invalid track color 'mauve', must be one of: .*PURPLE"),
    ):
        main()
    assert mp3.read_bytes() == before


@pytest.mark.parametrize(
    "tolerance_args, error, message",
    [
        pytest.param([], ValueError, "requires --snap_tolerance", id="no tolerance"),
        pytest.param(["--snap_tolerance", "1/0"], ValueError, "denominator cannot be zero", id="1/0"),
        pytest.param(["--snap_tolerance", "quarter"], ValueError, "expected format like '1/4'", id="no fraction"),
        pytest.param(["--snap_tolerance", "a/4"], ValueError, "Invalid snap tolerance: 'a/4'", id="not a number"),
        pytest.param(["--snap_tolerance", "1/1"], NotImplementedError, "less than 1 beat", id="a whole beat"),
    ],
)
def test_cli_snap_cues_with_a_bad_tolerance_raises_and_changes_nothing(
    mp3: Path, tolerance_args: list[str], error: type[Exception], message: str
):
    before = mp3.read_bytes()
    with cues_cli(mp3, "--snap_cues", *tolerance_args), pytest.raises(error, match=message):
        main()
    assert mp3.read_bytes() == before
