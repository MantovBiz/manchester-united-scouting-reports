"""Shared look for every chart in the series. A light scouting dossier.

Everything is placed in pixels on a canvas whose top left corner is (0, 0),
so a font size of 28 is 28 pixels tall in the saved PNG.
"""

import re
from dataclasses import dataclass
from itertools import combinations

import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Polygon, Rectangle  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402

from core import config  # noqa: E402

# ---------- colors ----------
PAPER = "#F6F2E9"
TEXT = "#1F1F1F"
SOFT_TEXT = "#6B665C"
GRID = "#D9D3C5"
UNITED_RED = "#C8102E"
RECOMMENDED_BLUE = "#1B6CA8"
OTHER_GREY = "#B9B3A6"
WEAK_AMBER = "#D98E04"

# Text color that stays readable on each fill
TEXT_ON = {UNITED_RED: PAPER, RECOMMENDED_BLUE: PAPER, OTHER_GREY: TEXT, WEAK_AMBER: TEXT}

# ---------- fonts ----------
FONT_FILES = {
    "headline": "ZillaSlab-Bold.ttf",
    "subhead": "ZillaSlab-SemiBold.ttf",
    "body": "IBMPlexSans-Regular.ttf",
    "body_bold": "IBMPlexSans-SemiBold.ttf",
    "number": "IBMPlexMono-Regular.ttf",
    "number_bold": "IBMPlexMono-SemiBold.ttf",
    "stamp": "SpecialElite-Regular.ttf",
}


def load_fonts():
    """Load the project's own font files. Stops if any is missing."""
    missing = [f for f in FONT_FILES.values() if not (config.FONTS_DIR / f).exists()]
    if missing:
        raise FileNotFoundError(f"Missing fonts in {config.FONTS_DIR}: {missing}")
    return {name: FontProperties(fname=config.FONTS_DIR / f) for name, f in FONT_FILES.items()}


FONTS = load_fonts()

# ---------- canvas sizes ----------
DPI = 100


@dataclass(frozen=True)
class Canvas:
    name: str
    width: int
    height: int
    margin: int
    min_text: int  # smallest font size allowed, in pixels
    footer_columns: int
    headline: int
    subtitle: int
    line: int      # height of one footer line


WIDE = Canvas("1600x1000", 1600, 1000, margin=50, min_text=22, footer_columns=2, headline=60, subtitle=30, line=28)
TALL = Canvas("1080x1350", 1080, 1350, margin=40, min_text=28, footer_columns=1, headline=62, subtitle=29, line=34)

SMALL_SAMPLE = "small sample"  # shown instead of a score for players under 900 minutes

BANNED_CHARACTERS = "\u2014;:"  # em dash, semicolon, colon


def new_chart(canvas):
    """A blank paper page measured in pixels, with y running downward."""
    fig = plt.figure(figsize=(canvas.width / DPI, canvas.height / DPI), dpi=DPI, facecolor=PAPER)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, canvas.width)
    ax.set_ylim(canvas.height, 0)
    ax.axis("off")
    ax.canvas_size = canvas
    ax.marks = []  # stamps and pen marks, checked against the text before saving
    return fig, ax


# ---------- drawing ----------

def text(ax, x, y, words, font="body", size=None, color=TEXT, ha="left", va="baseline", **kwargs):
    """Write text at a pixel position. Stops on small sizes or banned punctuation."""
    size = size or ax.canvas_size.min_text
    if size < ax.canvas_size.min_text:
        raise ValueError(f"'{words}' is {size}px, the minimum is {ax.canvas_size.min_text}px")
    if any(c in words for c in BANNED_CHARACTERS):
        raise ValueError(f"Banned punctuation in chart text '{words}'")
    return ax.text(x, y, words, fontproperties=FONTS[font], fontsize=size * 72 / DPI,
                   color=color, ha=ha, va=va, **kwargs)


def text_width(ax, words, font="body", size=None):
    """How many pixels wide some text would be, without leaving it on the chart."""
    trial = text(ax, 0, 0, words, font, size)
    width = trial.get_window_extent(ax.figure.canvas.get_renderer()).width
    trial.remove()
    return width


def score_words(percentile, small_sample):
    """What a chart shows for a player's score. Small samples never show a number."""
    return SMALL_SAMPLE if small_sample else str(int(percentile + 0.5))


def small_sample_note():
    """Footer line that explains the small sample label."""
    start = pd.Timestamp(config.WINDOW_START_UTC)
    return (f"{SMALL_SAMPLE.capitalize()} means under {config.UNDER_MINUTES_FLAG} league minutes "
            f"since {start.day} {start:%B %Y}.")


def box(ax, x, y, width, height, fill=PAPER, edge=GRID, line_width=1.5, zorder=2):
    ax.add_patch(Rectangle((x, y), width, height, facecolor=fill, edgecolor=edge,
                           linewidth=line_width, zorder=zorder))


def dot(ax, x, y, size, color, zorder=4):
    """A filled circle with a thin paper ring, so it stands clear of lines behind it."""
    ax.add_patch(Circle((x, y), size / 2, facecolor=color, edgecolor=PAPER, linewidth=1.5, zorder=zorder))


def diamond(ax, x, y, size, color=TEXT, zorder=4):
    """A hollow diamond."""
    half = size / 2
    ax.add_patch(Polygon([(x, y - half), (x + half, y), (x, y + half), (x - half, y)],
                         facecolor=PAPER, edgecolor=color, linewidth=2.5, zorder=zorder))


def stamp(ax, x, y, words, size, color=TEXT, angle=0, zorder=6):
    """A rubber stamp in dark ink, centered on (x, y)."""
    label = text(ax, x, y, words.upper(), "stamp", size, color, ha="center", va="center", zorder=zorder + 1)
    extent = label.get_window_extent(ax.figure.canvas.get_renderer())
    label.set_rotation(angle)
    half_w, half_h = extent.width / 2 + size * 0.3, extent.height / 2 + size * 0.2
    turn = np.radians(-angle)  # y runs downward, so the angle flips
    spin = np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]])
    corners = np.array([[-half_w, -half_h], [half_w, -half_h], [half_w, half_h], [-half_w, half_h]]) @ spin + [x, y]
    ax.add_patch(Polygon(corners, facecolor=PAPER, edgecolor=color, linewidth=2, zorder=zorder))
    ax.marks.append(("stamp", label, np.vstack([corners, corners[:1]]), True))
    return label


def pen_circle(ax, x, y, width, height, color=UNITED_RED, line_width=3.2, zorder=5):
    """An uneven loop around a box centered on (x, y), like a quick mark with a pen.

    It goes round a little more than once and drifts outward, so the ends
    cross instead of meeting. The wobble is fixed, so every run is the same.
    """
    turn = np.linspace(-2.2, -2.2 + 2 * np.pi * 1.07, 500)
    squareness = 2 / 6  # 1 would be a plain oval, lower hugs the box
    cos, sin = np.cos(turn), np.sin(turn)
    wobble = 1 + 0.010 * np.sin(2 * turn + 0.6) + 0.007 * np.sin(3 * turn + 2.0)
    drift = np.linspace(0, 1, len(turn)) ** 3 * 9
    px = x + (width / 2 * wobble + drift) * np.sign(cos) * np.abs(cos) ** squareness
    py = y + (height / 2 * wobble + drift) * np.sign(sin) * np.abs(sin) ** squareness
    ax.plot(px, py, color=color, linewidth=line_width, solid_capstyle="round", zorder=zorder)
    ax.marks.append(("pen circle", None, np.column_stack([px, py]), False))


def wrap(ax, words, width, font="body", size=None):
    """Split text into lines that fit a width in pixels."""
    lines = [""]
    for word in words.split():
        longer = f"{lines[-1]} {word}".strip()
        if lines[-1] and text_width(ax, longer, font, size) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def wrap_evenly(ax, words, width, font="body", size=None):
    """Like wrap, but narrows the lines until they are about the same length."""
    lines = wrap(ax, words, width, font, size)
    while len(lines) > 1:
        width -= 10
        tighter = wrap(ax, words, width, font, size)
        if len(tighter) > len(lines):
            break
        lines = tighter
    return lines


def header(ax, file_number, headline, subtitle):
    """File stamp, headline and subtitle. Returns the y where the chart can start."""
    c = ax.canvas_size
    label = f"File {file_number}"
    if c.width > c.height:
        stamp(ax, c.width - c.margin - 72, 70, label, 30)
        y = 88
    else:
        stamp(ax, c.margin + 66, 46, label, 28)
        y = 130
    for i, line in enumerate(wrap_evenly(ax, headline, c.width - 2 * c.margin, "headline", c.headline)):
        y += (c.headline + 2) * (i > 0)
        text(ax, c.margin, y, line, "headline", c.headline)
    y += 46
    lines = wrap_evenly(ax, subtitle, c.width - 2 * c.margin, size=c.subtitle)
    for i, line in enumerate(lines):
        text(ax, c.margin, y + i * (c.subtitle + 7), line, "body", c.subtitle, SOFT_TEXT)
    return y + (len(lines) - 1) * (c.subtitle + 7) + 26


def footer_columns(ax, notes):
    """Notes wrapped and dealt into one or two columns, filling the left one first."""
    c = ax.canvas_size
    gap = 40
    width = (c.width - 2 * c.margin - gap * (c.footer_columns - 1)) / c.footer_columns
    wrapped = [wrap(ax, note, width) for note in notes]
    if c.footer_columns == 1:
        return [[line for lines in wrapped for line in lines]], width + gap
    half = sum(len(lines) for lines in wrapped) / 2
    left, right = [], []
    for lines in wrapped:
        (left if len(left) < half and not right else right).extend(lines)
    return [left, right], width + gap


def footer_top(ax, notes):
    """The y where the footer begins."""
    c = ax.canvas_size
    columns, _ = footer_columns(ax, notes)
    return c.height - 26 - (max(map(len, columns)) + 1) * c.line


def footer(ax, notes):
    """Notes in columns, then the source on the left and the author on the right."""
    c = ax.canvas_size
    columns, step = footer_columns(ax, notes)
    top = footer_top(ax, notes)
    ax.plot([c.margin, c.width - c.margin], [top, top], color=GRID, linewidth=1.5)
    for i, lines in enumerate(columns):
        for j, line in enumerate(lines):
            text(ax, c.margin + i * step, top + (j + 1) * c.line, line, color=SOFT_TEXT)
    y = top + (max(map(len, columns)) + 1) * c.line
    text(ax, c.margin, y, f"{config.CHART_SOURCE}. {config.CHART_DATA_DATE}.", color=SOFT_TEXT)
    text(ax, c.width - c.margin, y, config.CHART_AUTHOR, "body_bold", ha="right")


def key(ax, x, y, items, size=None):
    """A row of small color samples with labels. items are (color, label, shape).

    shape is "bar" for a filled swatch, "marker" for a thin upright line,
    "dot" for a filled circle or "diamond" for a hollow diamond.
    """
    size = size or ax.canvas_size.min_text
    for color, label, shape in items:
        width = 6 if shape == "marker" else size
        if shape == "dot":
            dot(ax, x + size / 2, y - size * 0.35, size, color)
        elif shape == "diamond":
            diamond(ax, x + size / 2, y - size * 0.35, size, color)
        else:
            box(ax, x, y - size * 0.85, width, size, fill=color, edge=color, line_width=0, zorder=3)
        text(ax, x + width + 10, y, label, size=size)
        x += width + 10 + text_width(ax, label, size=size) + 36


# ---------- checking and saving ----------

def check_layout(fig, ax):
    """Stop if text runs off the page, touches other text, or sits under a stamp or pen mark."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    page = fig.bbox
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in ax.texts]
    for kind, own_label, points, filled in ax.marks:
        outline = Outline(ax.transData.transform(points))
        problems_with = [t.get_text() for t in ax.texts if t is not own_label
                         and outline.intersects_bbox(t.get_window_extent(renderer), filled=filled)]
        if problems_with:
            raise ValueError(f"A {kind} touches {problems_with}")
        if points.min() < 0 or points[:, 0].max() > ax.canvas_size.width or points[:, 1].max() > ax.canvas_size.height:
            raise ValueError(f"A {kind} runs off the page")
    problems = [f"off the page '{w}'" for w, b in boxes
                if b.x0 < 0 or b.y0 < 0 or b.x1 > page.width or b.y1 > page.height]
    # Text boxes include empty line space above and below the letters, so a few
    # pixels of vertical overlap between two rows is not letters touching.
    for (w1, a), (w2, b) in combinations(boxes, 2):
        if min(a.x1, b.x1) - max(a.x0, b.x0) > 1 and min(a.y1, b.y1) - max(a.y0, b.y0) > 3:
            problems.append(f"overlap '{w1}' and '{w2}'")
    if problems:
        raise ValueError("Layout problems:\n  " + "\n  ".join(problems))


def save(fig, ax, folder, name):
    """Check the layout, then save PNG and SVG at the canvas size."""
    c = ax.canvas_size
    check_layout(fig, ax)
    folder.mkdir(parents=True, exist_ok=True)
    png, svg = (folder / f"{name}_{c.name}.{ext}" for ext in ("png", "svg"))
    fig.savefig(png, dpi=DPI, facecolor=PAPER)

    # Text becomes shapes so it looks the same without the fonts installed.
    # A fixed salt and no date keep the file identical from run to run.
    with plt.rc_context({"svg.fonttype": "path", "svg.hashsalt": name}):
        fig.savefig(svg, facecolor=PAPER, metadata={"Date": None})
    # matplotlib writes the page size in points, so set it to pixels
    markup = svg.read_text(encoding="utf-8")
    markup = re.sub(r'(<svg [^>]*?)width="[\d.]+pt" height="[\d.]+pt"',
                    rf'\1width="{c.width}" height="{c.height}"', markup, count=1)
    markup = re.sub(r'(<svg [^>]*?)height="[\d.]+pt"([^>]*?)width="[\d.]+pt"',
                    rf'\1height="{c.height}"\2width="{c.width}"', markup, count=1)
    svg.write_text(markup, encoding="utf-8", newline="\n")
    plt.close(fig)
    return [png, svg]
