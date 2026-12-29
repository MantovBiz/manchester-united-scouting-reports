"""Step 7. File 00 charts. The squad audit pitch map.

Run from the project root, after audit.py, with
    python reports/00-squad-audit/charts.py
"""

import sys
from pathlib import Path

import pandas as pd
from matplotlib.patches import Circle

# The folder name can't be imported as a package, so make core importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import config, style  # noqa: E402

RESULT_COLORS = {
    config.RESULT_TWO_PLUS_GAPS: style.UNITED_RED,
    config.RESULT_ONE_GAP: style.WEAK_AMBER,
    config.RESULT_NO_GAPS: style.OTHER_GREY,
}
GAP_WORDS = {"quality_gap": "quality", "depth_gap": "depth", "availability_gap": "availability"}
HEADLINE_SPOT = "LB"

# Where each card sits. x and y are the card's center as a share of the pitch.
# starters_across puts starters side by side to keep a card short.
LAYOUTS = {
    style.WIDE: {
        "attack": "right",
        "row": 31,
        "cards": {
            "GK": {"x": 0.0993, "y": 0.5, "width": 270},
            "LB": {"x": 0.2953, "y": 0.17, "width": 270},
            "CB": {"x": 0.2953, "y": 0.5, "width": 270},
            "RB": {"x": 0.2953, "y": 0.83, "width": 270},
            "DM/CM": {"x": 0.5, "y": 0.5, "width": 296},
            "AM/W": {"x": 0.7047, "y": 0.5, "width": 270},
            "ST": {"x": 0.9007, "y": 0.5, "width": 270},
        },
        "stamp_offset": (0, 118),
    },
    style.TALL: {
        "attack": "up",
        "row": 35,
        "cards": {
            "ST": {"x": 0.5, "y": 0.0974, "width": 320},
            "AM/W": {"x": 0.5, "y": 0.2895, "width": 840, "starters_across": 3},
            "DM/CM": {"x": 0.5, "y": 0.4811, "width": 560, "starters_across": 2},
            "LB": {"x": 0.168, "y": 0.6726, "width": 318},
            "CB": {"x": 0.5, "y": 0.6726, "width": 318},
            "RB": {"x": 0.832, "y": 0.6726, "width": 318},
            "GK": {"x": 0.5, "y": 0.8842, "width": 320},
        },
        "stamp_offset": (310, 0),
    },
}


# ---------- reading the audit ----------

def whole(number):
    """Round to a whole number, halves up."""
    return int(number + 0.5)


def person(row, prefix):
    """One player from spot_audit.csv, or None if the slot is empty."""
    if pd.isna(row[f"{prefix}_name"]):
        return None
    star = "*" if row[f"{prefix}_under_900"] in (True, "True") else ""
    return {"name": row[f"{prefix}_name"] + star,
            "percentile": row[f"{prefix}_percentile"],
            "spot_minutes": row[f"{prefix}_spot_minutes"],
            "season_minutes": row[f"{prefix}_minutes_2026_27"]}


def is_borderline(spot):
    """True when any number is within the audit's margins of a cutoff."""
    points, minutes = config.NEAR_CUTOFF_PERCENTILE, config.NEAR_CUTOFF_MINUTES
    needed = config.AVAILABILITY_SHARE * spot["team_minutes"]
    near = [abs(s["percentile"] - config.QUALITY_PERCENTILE) <= points for s in spot["starters"]]
    near += [abs(s["season_minutes"] - needed) <= minutes for s in spot["starters"]]
    if spot["backup"]:
        near.append(abs(spot["backup"]["percentile"] - config.DEPTH_PERCENTILE) <= points)
        near.append(abs(spot["backup"]["spot_minutes"] - config.DEPTH_MINUTES) <= minutes)
    return any(near)


def load_spots():
    """spot_audit.csv as a dictionary of spots, ready to draw."""
    audit = pd.read_csv(config.SPOT_AUDIT_FILE, encoding=config.ROLES_FILE_ENCODING)
    spots = {}
    for _, row in audit.iterrows():
        starters = [person(row, f"starter_{i}") for i in range(1, int(row["starters_needed"]) + 1)]
        reasons = [word for column, word in GAP_WORDS.items() if row[column]]
        spot = {"result": row["result"], "reason": " and ".join(reasons).capitalize(),
                "starters": starters, "backup": person(row, "backup"),
                "depth_gap": row["depth_gap"], "team_minutes": row["team_league_minutes"]}
        spot["borderline"] = is_borderline(spot)
        spots[row["spot"]] = spot
    return spots


def words(spots):
    """Headline, subtitle and footer notes. Stops if the audit no longer backs the headline."""
    left_back = spots[HEADLINE_SPOT]
    priorities = [name for name, s in spots.items() if s["result"] == config.RESULT_TWO_PLUS_GAPS]
    if priorities != [HEADLINE_SPOT] or not left_back["depth_gap"]:
        raise ValueError(f"The headline no longer matches the audit. Priority spots are {priorities}")

    starter = left_back["starters"][0]
    share = whole(starter["season_minutes"] / left_back["team_minutes"] * 100)
    start = pd.Timestamp(config.WINDOW_START_UTC)
    notes = ["Numbers are percentiles against Premier League players in the same role.",
             f"* Under {config.UNDER_MINUTES_FLAG} league minutes since {start.day} {start:%B %Y}."]

    # Anyone shown in two spots with two different scores needs a note
    seen = {}
    for s in spots.values():
        for p in [*s["starters"], s["backup"]]:
            if p:
                seen.setdefault(p["name"].rstrip("*"), set()).add(p["percentile"])
    for name in [n for n, scores in seen.items() if len(scores) > 1]:
        notes.append(f"{name} has two scores because each role is rated separately.")
    if any(s["borderline"] for s in spots.values()):
        notes.append("Borderline means a player is right at a cutoff.")

    return ("Left-back is United's biggest need",
            f"{starter['name']} has played {share} percent of league minutes and has no real backup",
            notes)


# ---------- drawing ----------

def draw_pitch(ax, x, y, width, height, attack):
    """A full pitch in thin lines. Lengths are real pitch sizes in meters."""
    length, breadth = 105, 68
    line = {"color": style.GRID, "linewidth": 2, "zorder": 1}

    def place(along, across):
        """Meters from own goal and from the left touchline, to pixels."""
        if attack == "right":
            return x + along / length * width, y + across / breadth * height
        return x + across / breadth * width, y + height - along / length * height

    def path(points):
        px = [place(*p) for p in points]
        ax.plot([p[0] for p in px], [p[1] for p in px], **line)

    path([(0, 0), (length, 0), (length, breadth), (0, breadth), (0, 0)])
    path([(length / 2, 0), (length / 2, breadth)])
    for depth, box_width in [(16.5, 40.3), (5.5, 18.3)]:
        near, far = (breadth - box_width) / 2, (breadth + box_width) / 2
        path([(0, near), (depth, near), (depth, far), (0, far)])
        path([(length, near), (length - depth, near), (length - depth, far), (length, far)])
    radius = 9.15 / breadth * min(width, height)
    ax.add_patch(Circle(place(length / 2, breadth / 2), radius, fill=False,
                        edgecolor=style.GRID, linewidth=2, zorder=1))


def text_width(ax, label):
    return label.get_window_extent(ax.figure.canvas.get_renderer()).width


def draw_card(ax, name, spot, center_x, center_y, width, row, starters_across=1):
    """One spot. Result strip, reason, starters, then the backup."""
    size, pad = ax.canvas_size.min_text, 14
    strip = row + 10
    starter_rows = -(-len(spot["starters"]) // starters_across)
    lines = bool(spot["reason"]) + starter_rows + 1
    height = strip + lines * row + 20
    left, top = center_x - width / 2, center_y - height / 2
    fill = RESULT_COLORS[spot["result"]]
    ink = style.TEXT_ON[fill]

    style.box(ax, left, top, width, height, edge=fill, line_width=2)
    style.box(ax, left, top, width, strip, fill=fill, edge=fill, line_width=2)
    baseline = top + strip / 2 + size * 0.35
    style.text(ax, left + pad, baseline, name, "headline", size + 4, ink, zorder=4)
    style.text(ax, left + width - pad, baseline, spot["result"], "body_bold", color=ink, ha="right", zorder=4)

    y = top + strip + row
    if spot["reason"]:
        style.text(ax, left + pad, y - 2, spot["reason"], color=style.SOFT_TEXT, zorder=4)
        y += row

    def player(who, x, right, row_y, name_font, number_font):
        """A name with his percentile, at the right edge or, side by side, just after the name."""
        label = style.text(ax, x, row_y, who["name"], name_font, zorder=4)
        side_by_side = starters_across > 1
        style.text(ax, x + text_width(ax, label) + 12 if side_by_side else right, row_y,
                   str(whole(who["percentile"])), number_font, ha="left" if side_by_side else "right", zorder=4)

    column = (width - 2 * pad) / starters_across
    for i, starter in enumerate(spot["starters"]):
        x = left + pad + (i % starters_across) * column
        player(starter, x, x + column, y + (i // starters_across) * row, "body_bold", "number_bold")
    y += (starter_rows - 1) * row

    ax.plot([left + pad, left + width - pad], [y + 11, y + 11], color=style.GRID, linewidth=1.5, zorder=3)
    y += row + 8
    label = style.text(ax, left + pad, y, "Backup", color=style.SOFT_TEXT, zorder=4)
    name_x = left + pad + text_width(ax, label) + 10
    if spot["backup"]:
        player(spot["backup"], name_x, left + width - pad, y, "body", "number")
    else:
        style.text(ax, name_x, y, "None", zorder=4)


def draw_pitch_map(spots, canvas):
    layout = LAYOUTS[canvas]
    headline, subtitle, notes = words(spots)
    fig, ax = style.new_chart(canvas)
    top = style.header(ax, "00", headline, subtitle)
    style.footer(ax, notes)

    x, width = canvas.margin, canvas.width - 2 * canvas.margin
    y, height = top, style.footer_top(canvas, notes) - 20 - top
    draw_pitch(ax, x, y, width, height, layout["attack"])
    for name, spot in spots.items():
        card = dict(layout["cards"][name])
        center_x, center_y = x + card.pop("x") * width, y + card.pop("y") * height
        draw_card(ax, name, spot, center_x, center_y, row=layout["row"], **card)
        if spot["borderline"]:
            dx, dy = layout["stamp_offset"]
            style.stamp(ax, center_x + dx, center_y + dy, "Borderline", 30, angle=6)
    return fig, ax


def main():
    spots = load_spots()
    print("Borderline spots:", [name for name, s in spots.items() if s["borderline"]])
    for canvas in LAYOUTS:
        fig, ax = draw_pitch_map(spots, canvas)
        for path in style.save(fig, ax, config.SQUAD_AUDIT_CHARTS_DIR, "squad_audit_pitch_map"):
            print(f"Saved {path}")


if __name__ == "__main__":
    main()
