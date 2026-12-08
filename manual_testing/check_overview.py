"""Checks how Serato draws a `Serato Overview` tag, which nobody has decoded (docs/MYSTERIES.md).

The tag holds 240 columns of 16 bytes, but what a byte's value means is unknown: the colors `TrackWaveform.draw_image`
draws were guessed. So the check writes test patterns into tracks' overviews, you screenshot each overview in Serato,
and the check reads the colors back from the screenshots:
- **Every byte value:** each of 256 values fills a few columns, top to bottom, across 6 tracks, giving the color Serato
  draws each value as. The table is written to `docs/serato_overview_colors.csv`, to commit.
- **One row at a time:** a track where each 15 columns light a single one of the 16 rows, showing where Serato draws
  each row, and whether it draws the bytes as pixels at all.
- **The real overview:** the test mp3's own, as a control: the check draws it with the colors measured above, and
  compares that with your screenshot, which matches only if each byte is one pixel of that color.

Needs pillow, from the `waveform_drawing` extra. Run from the repo root: `python -m manual_testing.check_overview`.
"""

import csv
import dataclasses
import statistics
from pathlib import Path
from typing import TYPE_CHECKING

from mutagen.mp3 import MP3

from serato_tools.track_cues_v2 import TrackCuesV2
from serato_tools.track_waveform import TrackWaveform
from serato_tools.utils.track_tags import get_geob, set_geob

from manual_testing.helpers.library import reverting_library
from manual_testing.helpers.prompts import ask, pause, print_summary, run
from manual_testing.helpers.serato import wait_for_serato
from manual_testing.helpers.tracks import CHECKS_DIR, empty_dir, make_track

if TYPE_CHECKING:
    from PIL.Image import Image

TITLE = "Serato Overview colors"
FOLDER = CHECKS_DIR / "overview"
COLORS_CSV = Path("docs/serato_overview_colors.csv")

COLUMNS = 240
ROWS = 16
# the one-row track's pixels: the lowest value in Serato's own overviews, and one of the highest it often writes
QUIET = 0x01
LOUD = 0xAC

# each track of the every-value pattern holds this many values, each filling COLUMNS // VALUES_PER_TRACK columns, so a
# screenshot cropped a column off still samples each value inside its own columns
VALUES_PER_TRACK = 48
ROWS_TRACK = "Overview rows"
REAL_TRACK = "Overview real"

# a pixel of a screenshot this far from its value's median color, in any channel, means the crop or the drawing isn't
# what the check expects there
SPREAD_LIMIT = 24

type Rgb = tuple[int, int, int]


def values_track_name(values: range) -> str:
    return f"Overview {values.start:03d}-{values.stop - 1:03d}"


def value_tracks() -> dict[str, range]:
    return {
        values_track_name(values): values
        for values in (range(start, min(start + VALUES_PER_TRACK, 256)) for start in range(0, 256, VALUES_PER_TRACK))
    }


def values_overview(values: range) -> list[bytes]:
    """Each value filling its own `COLUMNS // VALUES_PER_TRACK` columns, then columns of 0 to the end."""
    width = COLUMNS // VALUES_PER_TRACK
    columns = [bytes([value] * ROWS) for value in values for _ in range(width)]
    return columns + [bytes(ROWS)] * (COLUMNS - len(columns))


def rows_overview() -> list[bytes]:
    """Row 0 loud in the first 15 columns, row 1 in the next 15, and so on, the rest quiet."""
    width = COLUMNS // ROWS
    return [bytes(LOUD if row == column // width else QUIET for row in range(ROWS)) for column in range(COLUMNS)]


def write_overview(path: Path, columns: list[bytes]):
    """Sets the track's `Serato Overview` tag to `columns`, as they are."""
    assert len(columns) == COLUMNS
    assert all(len(c) == ROWS for c in columns)
    tagfile = MP3(path)
    set_geob(tagfile, TrackWaveform.GEOB_KEY, bytes(TrackWaveform.VERSION) + b"".join(columns))
    tagfile.save()


def read_overview(path: Path) -> bytes | None:
    return get_geob(MP3(path), TrackWaveform.GEOB_KEY)


def make_overview_track(title: str, columns: list[bytes] | None) -> Path:
    """A test track with no cues, loops, or flips, whose markers Serato would draw over its overview, and with
    `columns` as its overview, or the test mp3's own if None."""
    path = make_track(FOLDER / f"{title}.mp3", title)
    cues = TrackCuesV2(path)
    cues.modify_entries(lambda info: dataclasses.replace(info, cues=[], loops=[], flips=[]))
    cues.save()
    if columns is not None:
        write_overview(path, columns)
    return path


def screenshot_path(title: str) -> Path:
    return FOLDER / f"{title}.png"


def open_screenshot(title: str) -> "Image":
    from PIL import Image  # noqa: PLC0415  # the waveform_drawing extra, which only this check needs

    while not screenshot_path(title).is_file():
        pause(f"There's no {screenshot_path(title)}. Save the screenshot there.")
    return Image.open(screenshot_path(title)).convert("RGB")


def sample(img: "Image", columns: range, rows: range, offset: tuple[int, int] = (0, 0)) -> list[Rgb]:
    """The screenshot's pixels in the middle half of the area where the overview draws `columns` and `rows`, so a crop
    a little off still samples inside them, moved by `offset` pixels (x, y)."""
    x0, x1 = (img.width * c / COLUMNS + offset[0] for c in (columns.start, columns.stop))
    y0, y1 = (img.height * r / ROWS + offset[1] for r in (rows.start, rows.stop))
    xs = middle_half(x0, x1, img.width)
    ys = middle_half(y0, y1, img.height)
    return [img.getpixel((x, y)) for x in xs for y in ys]  # pyright: ignore[reportReturnType]  # RGB, so a tuple


def middle_half(start: float, stop: float, size: int) -> range:
    """The pixels in the middle half of `start` to `stop`, at least one, kept inside the image."""
    first = min(max(int(start + (stop - start) / 4), 0), size - 1)
    return range(first, min(max(int(stop - (stop - start) / 4), first + 1), size))


def median_color(pixels: list[Rgb]) -> Rgb:
    r, g, b = (round(statistics.median(p[i] for p in pixels)) for i in range(3))
    return (r, g, b)


def spread(pixels: list[Rgb], color: Rgb) -> int:
    """How far the pixel furthest from `color` is, in its furthest channel."""
    return max(distance(p, color) for p in pixels)


def brightness(color: Rgb) -> float:
    return sum(color) / 3


def measure_colors(tracks: dict[str, range]) -> tuple[dict[int, Rgb], list[str]]:
    """The color Serato drew each value as, and the values whose pixels varied more than `SPREAD_LIMIT`."""
    colors: dict[int, Rgb] = {}
    uneven: list[str] = []
    width = COLUMNS // VALUES_PER_TRACK
    for title, values in tracks.items():
        img = open_screenshot(title)
        for i, value in enumerate(values):
            pixels = sample(img, range(i * width, (i + 1) * width), range(ROWS))
            colors[value] = median_color(pixels)
            if (s := spread(pixels, colors[value])) > SPREAD_LIMIT:
                uneven.append(f"{value} ({s})")
    return colors, uneven


def distance(a: Rgb, b: Rgb) -> int:
    return max(abs(a[i] - b[i]) for i in range(3))


def measure_rows(colors: dict[int, Rgb]) -> list[str]:
    """For each row lit alone, the rows of the screenshot nearer the color measured for `LOUD` than for `QUIET`."""
    img = open_screenshot(ROWS_TRACK)
    width = COLUMNS // ROWS
    found: list[str] = []
    for lit in range(ROWS):
        columns = range(lit * width, (lit + 1) * width)
        drawn = [median_color(sample(img, columns, range(row, row + 1))) for row in range(ROWS)]
        loud = [
            row for row, color in enumerate(drawn) if distance(color, colors[LOUD]) < distance(color, colors[QUIET])
        ]
        found.append(f"{lit}→{','.join(map(str, loud)) or 'none'}")
    return found


def compare_real(path: Path, colors: dict[int, Rgb]) -> str:
    """How far the screenshot of the real overview is from drawing each of its bytes as one pixel of its measured
    color, as the mean and the 95th percentile of each pixel's furthest channel, at the offset of up to 2 columns and
    1 row where it's nearest, for a crop a little off."""
    data = read_overview(path)
    assert data is not None, f"no {TrackWaveform.GEOB_KEY} tag: {path}"
    rows = TrackWaveform(data).data
    assert rows is not None
    img = open_screenshot(REAL_TRACK)
    column_px, row_px = img.width / COLUMNS, img.height / ROWS
    offsets = [
        (x, y)
        for x in range(-round(2 * column_px), round(2 * column_px) + 1)
        for y in range(-round(row_px), round(row_px) + 1)
    ]

    def distances(offset: tuple[int, int]) -> list[int]:
        return [
            spread(sample(img, range(column, column + 1), range(row, row + 1), offset), colors[rows[column][row]])
            for column in range(COLUMNS)
            for row in range(ROWS)
        ]

    best = min(map(distances, offsets), key=statistics.mean)
    p95 = statistics.quantiles(best, n=20)[-1]
    return f"mean {statistics.mean(best):.1f}, 95th percentile {p95:.0f}, of 255"


def write_colors(colors: dict[int, Rgb]):
    with COLORS_CSV.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["value", "hex", "red", "green", "blue"])
        for value, (r, g, b) in sorted(colors.items()):
            writer.writerow([value, f"{value:02x}", r, g, b])


def describe_colors(colors: dict[int, Rgb]) -> list[str]:
    """A few of the measured colors, for the summary: the darkest and brightest values, and every 32nd."""
    by_brightness = sorted(colors, key=lambda v: brightness(colors[v]))
    picks = sorted({by_brightness[0], by_brightness[-1], *range(0, 256, 32)})
    return [f"{v} (0x{v:02x}): #{bytes(colors[v]).hex()}" for v in picks]


def check():
    empty_dir(FOLDER)
    tracks = value_tracks()
    paths = {title: make_overview_track(title, values_overview(values)) for title, values in tracks.items()}
    paths[ROWS_TRACK] = make_overview_track(ROWS_TRACK, rows_overview())
    paths[REAL_TRACK] = make_overview_track(REAL_TRACK, None)
    before = {title: read_overview(p) for title, p in paths.items()}

    wait_for_serato(running=True)
    pause(
        f"In Serato, add the folder {FOLDER} to the library (drag it in). Don't play or edit its tracks at any point."
    )
    pause(
        "For each track below, load it on a deck, leave it stopped at the start, and screenshot just its overview"
        " (the whole-track waveform strip): drag from the overview's top-left corner to its bottom-right, just inside"
        " any border, with the Snipping Tool (Win+Shift+S) or, on macOS, Cmd+Shift+4. Save each as a PNG named"
        " for the track:\n" + "\n".join(f"  {screenshot_path(title)}" for title in paths)
    )
    first, *_, last = tracks
    drawn_as_tag = ask(f"Did '{first}' to '{last}' each show vertical bands of flat color, not a normal waveform?")
    rows_seen = ask(
        f"In '{ROWS_TRACK}', did a short line in another color step, going across, from the overview's top to its"
        " bottom, or bottom to top?"
    )

    colors, uneven = measure_colors(tracks)
    write_colors(colors)
    rows = measure_rows(colors)
    real = compare_real(paths[REAL_TRACK], colors)
    wait_for_serato(running=False)

    rewritten = [title for title, p in paths.items() if read_overview(p) != before[title]]
    drawn = "as written" if drawn_as_tag else "not as written"
    kept = f"rewrote {', '.join(rewritten)}" if rewritten else "rewrote none of the overviews"
    seen = "a line stepping across" if rows_seen else "no line stepping across"
    print_summary(
        TITLE,
        [
            f"Serato drew the tag {drawn}, and {kept}.",
            f"Every value's color written to {COLORS_CSV}. Some: {'; '.join(describe_colors(colors))}.",
            f"Values whose pixels varied by more than {SPREAD_LIMIT}: {', '.join(uneven) or 'none'}.",
            f"Each row lit alone (row→rows on screen in its color, top first): {' '.join(rows)}. You saw {seen}.",
            f"The real overview, against each byte drawn as one pixel of its measured color: {real}.",
        ],
    )


if __name__ == "__main__":
    with reverting_library(created=[FOLDER]):
        run(check)
