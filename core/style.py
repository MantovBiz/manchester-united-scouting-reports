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
from matplotlib.patches import Rectangle  # noqa: E402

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
    headline: int
    subtitle: int
    line: int      # height of one footer line


WIDE = Canvas("1600x1000", 1600, 1000, margin=50, min_text=22, headline=60, subtitle=30, line=30)
TALL = Canvas("1080x1350", 1080, 1350, margin=40, min_text=28, headline=62, subtitle=29, line=37)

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


def stamp(ax, x, y, words, size, color=UNITED_RED, angle=0, zorder=6):
    """A rubber stamp centered on (x, y)."""
    return text(ax, x, y, words.upper(), "stamp", size, color, ha="center", va="center",
                rotation=angle, zorder=zorder,
                bbox={"boxstyle": "square,pad=0.35", "facecolor": PAPER, "edgecolor": color, "linewidth": 2.5})


def header(ax, file_number, headline, subtitle):
    """File stamp, headline and subtitle. Returns the y where the chart can start."""
    c = ax.canvas_size
    label = f"File {file_number}"
    if c.width > c.height:
        stamp(ax, c.width - c.margin - 75, 72, label, 30)
        headline_y = 88
    else:
        stamp(ax, c.margin + 72, 58, label, 30)
        headline_y = 150
    text(ax, c.margin, headline_y, headline, "headline", c.headline)
    text(ax, c.margin, headline_y + 46, subtitle, "body", c.subtitle, SOFT_TEXT)
    return headline_y + 72


def footer_top(canvas, notes):
    """The y where the footer begins, for a given number of note lines."""
    return canvas.height - 26 - (len(notes) + 1) * canvas.line


def footer(ax, notes):
    """Note lines, then the source and data date on the left and the author on the right."""
    c = ax.canvas_size
    top = footer_top(c, notes)
    ax.plot([c.margin, c.width - c.margin], [top, top], color=GRID, linewidth=1.5)
    y = top + c.line
    for note in notes:
        text(ax, c.margin, y, note, color=SOFT_TEXT)
        y += c.line
    text(ax, c.margin, y, f"{config.CHART_SOURCE}. {config.CHART_DATA_DATE}.", color=SOFT_TEXT)
    text(ax, c.width - c.margin, y, config.CHART_AUTHOR, "body_bold", ha="right")


# ---------- checking and saving ----------

def check_layout(fig, ax):
    """Stop if any text runs off the page or touches other text."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    page = fig.bbox
    boxes = [(t.get_text(), t.get_window_extent(renderer)) for t in ax.texts]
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
