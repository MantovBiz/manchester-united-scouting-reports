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
# stamp is where a Borderline stamp goes, below the card or a pixel offset from its center.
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
        "stamps": {},
    },
    style.TALL: {
        "attack": "up",
        "row": 35,
        "cards": {
            "ST": {"x": 0.5, "y": 0.0936, "width": 440},
            "AM/W": {"x": 0.5, "y": 0.2781, "width": 840, "starters_across": 3},
            "DM/CM": {"x": 0.5, "y": 0.4626, "width": 560, "starters_across": 2},
            "LB": {"x": 0.168, "y": 0.6658, "width": 318},
            "CB": {"x": 0.5, "y": 0.6471, "width": 318},
            "RB": {"x": 0.832, "y": 0.6658, "width": 318},
            "GK": {"x": 0.5, "y": 0.8877, "width": 320},
        },
        "stamps": {"ST": (350, 0), "AM/W": (304, 22)},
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
    return {"name": row[f"{prefix}_name"],
            "small_sample": row[f"{prefix}_under_900"] in (True, "True"),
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
    notes = ["Numbers are percentiles against Premier League players in the same role.",
             style.small_sample_note()]

    # Anyone shown in two spots with two visible scores needs a note
    seen = {}
    for s in spots.values():
        for p in [*s["starters"], s["backup"]]:
            if p and not p["small_sample"]:
                seen.setdefault(p["name"], set()).add(p["percentile"])
    for name in [n for n, scores in seen.items() if len(scores) > 1]:
        notes.append(f"{name} has two scores because each role is rated separately.")
    if any(s["borderline"] for s in spots.values()):
        notes.append("Borderline means a player is close to a cutoff.")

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


def draw_card(ax, name, spot, center_x, center_y, width, row, starters_across=1):
    """One spot. Result strip, reason, starters, then the backup. Returns the card height."""
    size, pad = ax.canvas_size.min_text, 14
    strip = row + 10
    inner = width - 2 * pad
    side_by_side = starters_across > 1

    # Backup line. His score drops to a second line when it doesn't fit beside his name.
    backup = spot["backup"]
    backup_name = backup["name"] if backup else "None"
    backup_score = style.score_words(backup["percentile"], backup["small_sample"]) if backup else ""
    score_font = "body" if backup and backup["small_sample"] else "number"
    name_offset = style.text_width(ax, "Backup") + 10
    name_width = style.text_width(ax, backup_name)
    second_line = name_offset + name_width + 12 + style.text_width(ax, backup_score or " ", score_font) > inner

    starter_rows = 1 if side_by_side else len(spot["starters"])
    lines = bool(spot["reason"]) + starter_rows + 1 + second_line
    height = strip + lines * row + 20
    left, top = center_x - width / 2, center_y - height / 2
    right = left + width - pad
    fill = RESULT_COLORS[spot["result"]]
    ink = style.TEXT_ON[fill]

    style.box(ax, left, top, width, height, edge=fill, line_width=2)
    style.box(ax, left, top, width, strip, fill=fill, edge=fill, line_width=2)
    baseline = top + strip / 2 + size * 0.35
    style.text(ax, left + pad, baseline, name, "headline", size + 4, ink, zorder=4)
    style.text(ax, right, baseline, spot["result"], "body_bold", color=ink, ha="right", zorder=4)

    y = top + strip + row
    if spot["reason"]:
        style.text(ax, left + pad, y - 2, spot["reason"], color=style.SOFT_TEXT, zorder=4)
        y += row

    x = left + pad
    for i, starter in enumerate(spot["starters"]):
        score = style.score_words(starter["percentile"], starter["small_sample"])
        font = "body" if starter["small_sample"] else "number_bold"
        style.text(ax, x, y, starter["name"], "body_bold", zorder=4)
        if side_by_side:
            score_x = x + style.text_width(ax, starter["name"], "body_bold") + 12
            style.text(ax, score_x, y, score, font, zorder=4)
            x = score_x + style.text_width(ax, score, font) + 44
        else:
            style.text(ax, right, y, score, font, ha="right", zorder=4)
            y += row if i < len(spot["starters"]) - 1 else 0

    ax.plot([left + pad, right], [y + 11, y + 11], color=style.GRID, linewidth=1.5, zorder=3)
    y += row + 8
    name_x = left + pad + name_offset
    style.text(ax, left + pad, y, "Backup", color=style.SOFT_TEXT, zorder=4)
    style.text(ax, name_x, y, backup_name, zorder=4)
    if backup:
        color = style.SOFT_TEXT if backup["small_sample"] else style.TEXT
        if second_line:
            style.text(ax, name_x, y + row, backup_score, score_font, color=color, zorder=4)
        elif side_by_side:
            style.text(ax, name_x + name_width + 12, y, backup_score, score_font, color=color, zorder=4)
        else:
            style.text(ax, right, y, backup_score, score_font, color=color, ha="right", zorder=4)
    return height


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
        card_height = draw_card(ax, name, spot, center_x, center_y, row=layout["row"], **card)
        if spot["borderline"]:
            dx, dy = layout["stamps"].get(name, (0, card_height / 2 + 50))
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
