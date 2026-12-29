"""Step 7. File 00 charts. The pitch map, the minutes chart and the gap to the top four.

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

PRIORITY_SPOTS = ["LB", "ST"]  # the spots named in the pitch map headline

# Card positions in pixels from the pitch's top left corner. x is the card's
# center and top is its top edge. flow cards run their contents side by side.
# stamp is where a Borderline stamp's center goes, from the named bottom corner.
# room is extra space at the foot of a stamped card, so the stamp misses the text.
LAYOUTS = {
    style.WIDE: {
        "attack": "right",
        "text": 26,
        "row": 32,
        "cards": {
            "GK": {"x": 142, "top": 260, "width": 250},
            "LB": {"x": 452, "top": 26, "width": 306},
            "CB": {"x": 449, "top": 318, "width": 290},
            "RB": {"x": 463, "top": 494, "width": 342},
            "DM/CM": {"x": 730, "top": 318, "width": 250},
            "AM/W": {"x": 1017, "top": 268, "width": 306},
            "ST": {"x": 1342, "top": 284, "width": 278},
        },
        "stamp": {"corner": "left", "dx": 66, "dy": 8, "size": 22, "room": 22},
    },
    style.TALL: {
        "attack": "up",
        "text": 28,
        "row": 34,
        "cards": {
            "ST": {"x": 500, "top": 18, "width": 560, "flow": True},
            "AM/W": {"x": 500, "top": 210, "width": 780, "flow": True},
            "DM/CM": {"x": 500, "top": 350, "width": 560, "flow": True},
            "LB": {"x": 168, "top": 501, "width": 308},
            "CB": {"x": 514, "top": 501, "width": 312},
            "RB": {"x": 844, "top": 501, "width": 298},
            "GK": {"x": 500, "top": 796, "width": 560, "flow": True},
        },
        "stamp": {"corner": "right", "dx": 6, "dy": -26, "size": 28, "room": 0},
    },
}


# Groups in each column of the minutes chart, top to bottom
MINUTES_COLUMNS = [["LB", "ST", "GK", "RB", "CB"], ["DM/CM", "AM/W"]]
RED_GROUPS = ["LB", "ST"]
# Starts at striker given in the footnote, checked against united_lineups.csv
STRIKER_STARTS = {"Cunha": 7, "Mbeumo": 5, "Zirkzee": 2}
MINUTES_LAYOUT = {
    style.WIDE: {"text": 24, "bar": 24, "gap": 70, "name_room": 230},
    style.TALL: {"text": 28, "bar": 28, "gap": 40, "name_room": 190},
}


# The gap chart. label_above puts the spot name over its line, for narrow pages.
BIGGEST_GAP = "ST"
GAP_SCALE = (30, 90)       # scores at the left and right ends of each line
GAP_TICKS = [40, 60, 80]
GAP_LAYOUT = {
    style.WIDE: {"text": 26, "dot": 28, "label_above": False},
    style.TALL: {"text": 30, "dot": 32, "label_above": True},
}


# ---------- reading the audit ----------

def require(claim, words):
    """Stop if something a chart says is no longer true."""
    if not claim:
        raise ValueError(f"No longer true in the data. {words}")


def whole(number):
    """Round to a whole number, halves up."""
    return int(number + 0.5)


def person(row, prefix):
    """One player from spot_audit.csv, or None if the slot is empty."""
    if pd.isna(row[f"{prefix}_name"]):
        return None
    name = row[f"{prefix}_name"]
    full, short = config.DISPLAY_NAMES.get(name, (name, name))
    return {"full": full, "short": short,
            "small_sample": row[f"{prefix}_under_900"] in (True, "True"),
            "percentile": row[f"{prefix}_percentile"],
            "spot_minutes": row[f"{prefix}_spot_minutes"],
            "season_minutes": row[f"{prefix}_minutes_2026_27"]}


def load_spots():
    """spot_audit.csv as a dictionary of spots, ready to draw."""
    audit = pd.read_csv(config.SPOT_AUDIT_FILE, encoding=config.ROLES_FILE_ENCODING)
    spots = {}
    for _, row in audit.iterrows():
        starters = [person(row, f"starter_{i}") for i in range(1, int(row["starters_needed"]) + 1)]
        gaps = [column for column in ("quality_gap", "depth_gap", "availability_gap", "natural_fit_gap") if row[column]]
        unnamed = [gap for gap in gaps if gap not in config.GAP_LABELS]
        if unnamed:
            raise ValueError(f"{row['spot']} has a gap with no wording in GAP_LABELS. {unnamed}")
        backup = person(row, "backup")
        if backup:
            backup["minutes_flagged"] = bool(row["depth_gap"]) and backup["spot_minutes"] < config.DEPTH_MINUTES
        spot = {"result": row["result"], "reasons": [config.GAP_LABELS[gap] for gap in gaps],
                "starters": starters, "backup": backup,
                "borderline": bool(row["borderline"]), **config.SPOT_LABELS[row["spot"]]}
        spots[row["spot"]] = spot
    return spots


def words(spots):
    """Headline, subtitle and footer notes. Stops if the audit no longer backs the headline."""
    priorities = [name for name, s in spots.items() if s["result"] == config.RESULT_TWO_PLUS_GAPS]
    require(sorted(priorities) == sorted(PRIORITY_SPOTS), f"The Priority spots are {PRIORITY_SPOTS}, the audit has {priorities}")
    for name in PRIORITY_SPOTS:
        require(len(spots[name]["starters"]) == 1 and config.GAP_LABELS["quality_gap"] in spots[name]["reasons"],
                f"{name} starts one player who scores below the league average")

    notes = ["Numbers show how well a player fits my definition of the role, "
             "compared with Premier League players.",
             f"Starters and first backup picked by {config.CURRENT_SEASON[:5]}{config.CURRENT_SEASON[-2:]} league minutes."]
    if any(p["small_sample"] and not p.get("minutes_flagged")
           for s in spots.values() for p in [*s["starters"], s["backup"]] if p):
        notes.append(style.small_sample_note())
    if any(s["borderline"] for s in spots.values()):
        notes.append("Borderline means a player is close to a cutoff.")

    return ("United need a left-back and a striker",
            "Both spots start a player who scores below the league average", notes)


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


def card_colors(result):
    """Only a Priority card is solid. Weak spots are outlined and OK cards are pale grey."""
    if result == config.RESULT_TWO_PLUS_GAPS:
        return {"fill": style.UNITED_RED, "strip": style.UNITED_RED, "edge": style.UNITED_RED,
                "ink": style.PAPER, "soft": style.PAPER, "rule": style.PAPER, "tag": None}
    if result == config.RESULT_ONE_GAP:
        return {"fill": style.PAPER, "strip": style.PAPER, "edge": style.WEAK_AMBER,
                "ink": style.TEXT, "soft": style.SOFT_TEXT, "rule": style.GRID, "tag": style.WEAK_AMBER}
    return {"fill": style.PAPER, "strip": style.GRID, "edge": style.GRID,
            "ink": style.TEXT, "soft": style.SOFT_TEXT, "rule": style.GRID, "tag": None}


def backup_detail(backup, place):
    """Minutes if they caused the flag, "small sample" if under 900, otherwise his score."""
    if backup["minutes_flagged"]:
        return f"{whole(backup['spot_minutes'])} min {place}", "body"
    if backup["small_sample"]:
        return style.score_words(backup["percentile"], True), "body"
    return style.score_words(backup["percentile"], False), "number"


def draw_card(ax, spot, center_x, top, width, size, row, flow=False, foot=0):
    """One spot. Name and result, reasons, starters, then the backup.

    Normal cards stack one item per line with scores on the right. Flow cards
    put the reasons in the top line and run players side by side. Returns the
    card's left, right and bottom edges.
    """
    pad, gap = 12, 12
    left, right = center_x - width / 2, center_x + width / 2
    inner = width - 2 * pad
    colors = card_colors(spot["result"])
    drawn = []

    def measure(words, font="body", at=size):
        return style.text_width(ax, words, font, at)

    def write(x, y, words, font="body", color=colors["ink"], ha="left", at=size):
        drawn.append(style.text(ax, x, y, words, font, at, color, ha=ha, zorder=4))

    def pick_name(who, font, room):
        """His full name if it fits, otherwise the short one."""
        return who["full"] if measure(who["full"], font) <= room else who["short"]

    # Work out the lines first, because they set the card's height
    label_width = measure(spot["label"], "headline", size + 4)
    tag_width = measure(spot["result"], "body_bold") + (20 if colors["tag"] else 0)
    tag_below = not flow and label_width + gap + tag_width > inner

    backup = spot["backup"]
    detail, detail_font = backup_detail(backup, spot["place"]) if backup else ("", "body")
    name_offset = measure("Backup") + 8
    room = inner - name_offset - (gap + measure(detail, detail_font) if detail_font == "number" else 0)
    backup_name = pick_name(backup, "body", room) if backup else "None"
    used = name_offset + measure(backup_name)
    detail_below = bool(detail) and used + gap + measure(detail, detail_font) > inner

    reasons = " and ".join(r if i == 0 else r[0].lower() + r[1:] for i, r in enumerate(spot["reasons"]))
    reasons_below = flow and label_width + 20 + measure(reasons) + gap + tag_width > inner

    lines = 2 + reasons_below if flow else tag_below + len(spot["reasons"]) + len(spot["starters"]) + 1
    lines += detail_below
    strip = row + 10
    first_line = strip + size + 6
    height = first_line + (lines - 1) * row + 8 + size * 0.5 + foot + 6 * tag_below

    style.box(ax, left, top, width, height, fill=colors["fill"], edge=colors["edge"], line_width=2.5)
    style.box(ax, left, top, width, strip, fill=colors["strip"], edge=colors["strip"], line_width=0, zorder=2.1)
    style.box(ax, left, top, width, height, fill="none", edge=colors["edge"], line_width=2.5, zorder=2.2)

    # Top line, with the result tag on the right or on its own line
    baseline = top + strip / 2 + size * 0.36
    write(left + pad, baseline, spot["label"], "headline", at=size + 4)
    y = top + first_line
    tag_y = y if tag_below else baseline
    tag_left = left + pad if tag_below else right - pad - tag_width
    if colors["tag"]:
        style.box(ax, tag_left, tag_y - size * 0.95, tag_width, size * 1.28, fill=colors["tag"],
                  edge=colors["tag"], line_width=0, zorder=3)
    write(tag_left + (10 if colors["tag"] else 0), tag_y, spot["result"], "body_bold")
    y += (row + 6) * tag_below
    if reasons_below:
        write(left + pad, y, reasons, color=colors["soft"])
        y += row
    elif flow and reasons:
        write(left + pad + label_width + 20, baseline, reasons, color=colors["soft"])
    elif not flow:
        for reason in spot["reasons"]:
            write(left + pad, y, reason, color=colors["soft"])
            y += row

    # Starters
    x = left + pad
    for starter in spot["starters"]:
        score = style.score_words(starter["percentile"], starter["small_sample"])
        font = "body" if starter["small_sample"] else "number_bold"
        name = starter["full"] if flow else pick_name(starter, "body_bold", inner - gap - measure(score, font))
        write(x, y, name, "body_bold")
        if flow:
            x += measure(name, "body_bold") + gap
            write(x, y, score, font)
            x += measure(score, font) + 36
        else:
            write(right - pad, y, score, font, ha="right")
            y += row
    y += row if flow else 0

    # Backup
    rule_y = y - size + 2
    ax.plot([left + pad, right - pad], [rule_y, rule_y], color=colors["rule"], linewidth=1.5, zorder=3)
    y += 8
    write(left + pad, y, "Backup", color=colors["soft"])
    write(left + pad + name_offset, y, backup_name)
    if detail:
        color = colors["ink"] if detail_font == "number" else colors["soft"]
        if flow and not detail_below:
            write(left + pad + used + gap, y, detail, detail_font, color)
        else:
            write(right - pad, y + row * detail_below, detail, detail_font, color, ha="right")

    # Nothing may stick out of the card
    renderer = ax.figure.canvas.get_renderer()
    outside = [t.get_text() for t in drawn
               if t.get_window_extent(renderer).x0 < left + 4 or t.get_window_extent(renderer).x1 > right - 4]
    if outside:
        raise ValueError(f"Too wide for the {spot['label']} card. {outside}")
    return left, right, top + height


def draw_pitch_map(spots, canvas):
    layout = LAYOUTS[canvas]
    headline, subtitle, notes = words(spots)
    fig, ax = style.new_chart(canvas)
    y = style.header(ax, "00", headline, subtitle)
    style.footer(ax, notes)

    x, width = canvas.margin, canvas.width - 2 * canvas.margin
    height = style.footer_top(ax, notes) - 20 - y
    draw_pitch(ax, x, y, width, height, layout["attack"])
    for name, spot in spots.items():
        card = dict(layout["cards"][name])
        top = y + card.pop("top")
        left, right, bottom = draw_card(ax, spot, x + card.pop("x"), top, size=layout["text"],
                                        row=layout["row"],
                                        foot=layout["stamp"]["room"] if spot["borderline"] else 0, **card)
        if spot["borderline"]:
            place = layout["stamp"]
            corner = left if place["corner"] == "left" else right
            style.stamp(ax, corner + place["dx"], bottom + place["dy"], "Borderline", place["size"], angle=6)
        if name in PRIORITY_SPOTS:
            style.pen_circle(ax, (left + right) / 2, (top + bottom) / 2, right - left + 36, bottom - top + 34)
    return fig, ax


# ---------- minutes chart ----------

def load_minutes():
    """Every current player with his group, and the minutes needed to be a regular."""
    bands = pd.read_csv(config.PLAYER_BANDS_FILE, encoding=config.ROLES_FILE_ENCODING)
    audit = pd.read_csv(config.SPOT_AUDIT_FILE, encoding=config.ROLES_FILE_ENCODING)
    bands["group"] = None
    for spot in config.SPOTS:
        mask = bands["final_role"] == spot["role"]
        if "side" in spot:
            mask &= bands["side"] == spot["side"]
        bands.loc[mask, "group"] = spot["spot"]
    require(bands["group"].notna().all(), "Every player belongs to a group")
    require(set(bands["group"]) == {g for column in MINUTES_COLUMNS for g in column}, "Every group has a column")

    team_minutes = audit["team_league_minutes"].iloc[0]
    needed = config.AVAILABILITY_SHARE * team_minutes
    bands["regular"] = bands["minutes_2026_27"] >= needed
    return bands, team_minutes, needed, audit["league_median_regulars"].iloc[0]


def check_minutes_claims(bands, league_median):
    regulars = bands[bands["regular"]]
    require(not regulars["group"].isin(RED_GROUPS).any(), "No regular is a left-back or striker")
    require(len(regulars) == 9, f"Nine players are regulars, there are {len(regulars)}")
    require(league_median == 9, f"Nine regulars is typical, the league median is {league_median}")

    starts = pd.read_csv(config.LINEUPS_FILE)["striker"].value_counts().to_dict()
    require(starts == STRIKER_STARTS, f"Striker starts are {STRIKER_STARTS}, the lineups give {starts}")
    require(bands.loc[bands["web_name"] == "Cunha", "group"].tolist() == ["AM/W"], "Cunha is listed in Attack")


def draw_minutes(bands, team_minutes, needed, canvas):
    look = MINUTES_LAYOUT[canvas]
    size = look["text"]
    percent = whole(config.AVAILABILITY_SHARE * 100)
    starts, matches = STRIKER_STARTS, sum(STRIKER_STARTS.values())
    notes = [f"Matheus Cunha is listed in Attack but has started {starts['Cunha']} of {matches} matches at striker. "
             f"Bryan Mbeumo has started {starts['Mbeumo']} and Joshua Zirkzee {starts['Zirkzee']}.",
             "Nine regulars is typical for a Premier League club this season."]
    fig, ax = style.new_chart(canvas)
    y = style.header(ax, "00", "United have no regular left-back or striker",
                     f"Nine players have played {percent} percent of league minutes, "
                     "and none is a natural left-back or striker")
    style.footer(ax, notes)
    style.key(ax, canvas.margin, y + 24, [
        (style.UNITED_RED, "Left-back and striker", "bar"),
        (style.TEXT, "Regulars", "bar"),
        (style.OTHER_GREY, "Everyone else", "bar"),
    ])

    label_y = y + 24 + size + 20
    top, bottom = label_y + 8, style.footer_top(ax, notes) - 10
    rows = max(sum(1 + (bands["group"] == g).sum() for g in column) for column in MINUTES_COLUMNS)
    row = (bottom - top) / rows
    width = (canvas.width - 2 * canvas.margin - look["gap"]) / 2
    value_width = style.text_width(ax, f"{team_minutes:,}", "number_bold", size)

    for i, column in enumerate(MINUTES_COLUMNS):
        left = canvas.margin + i * (width + look["gap"])
        right = left + width
        bar_left = left + look["name_room"] + 12
        scale = (right - value_width - 14 - bar_left) / team_minutes  # full width is every minute
        row_y = top
        for group in column:
            style.text(ax, left, row_y + row * 0.76, config.SPOT_LABELS[group]["label"], "headline", size + 3)
            ax.plot([left, right], [row_y + row * 0.96] * 2, color=style.GRID, linewidth=1.5, zorder=1)
            row_y += row
            players = bands[bands["group"] == group].sort_values("minutes_2026_27", ascending=False, kind="stable")
            for _, player in players.iterrows():
                middle = row_y + row / 2
                minutes = player["minutes_2026_27"]
                color = (style.UNITED_RED if group in RED_GROUPS
                         else style.TEXT if player["regular"] else style.OTHER_GREY)
                full, short = config.DISPLAY_NAMES.get(player["web_name"], (player["web_name"],) * 2)
                name = full if style.text_width(ax, full, size=size) <= look["name_room"] else short
                style.text(ax, left, middle + size * 0.35, name, size=size)
                if minutes > 0:
                    style.box(ax, bar_left, middle - look["bar"] / 2, minutes * scale, look["bar"],
                              fill=color, edge=color, line_width=0)
                style.text(ax, right, middle + size * 0.35, f"{whole(minutes):,}", "number_bold", size, ha="right")
                row_y += row
        line_x = bar_left + needed * scale
        ax.plot([line_x] * 2, [top, row_y], color=style.PAPER, linewidth=5, zorder=3)
        ax.plot([line_x] * 2, [top, row_y], color=style.TEXT, linewidth=2, zorder=4)
        style.text(ax, line_x, label_y, f"{percent} percent", size=size, ha="center")
    return fig, ax


# ---------- gap to the top four ----------

def load_gaps():
    """Each spot's averages, furthest behind the top four first, and the top four's names."""
    audit = pd.read_csv(config.SPOT_AUDIT_FILE, encoding=config.ROLES_FILE_ENCODING)
    audit["gap"] = audit["united_average"] - audit["top_four_average"]
    audit = audit.sort_values("gap", kind="stable")
    require(audit["spot"].iloc[0] == BIGGEST_GAP and audit["gap"].iloc[0] < 0,
            f"{BIGGEST_GAP} is the biggest gap to the top four")
    scores = audit[["united_average", "league_average", "top_four_average"]]
    require(scores.min().min() > GAP_SCALE[0] and scores.max().max() < GAP_SCALE[1], "Every score fits the scale")
    clubs = [config.CLUB_NAMES[int(code)] for code in audit["top_four_clubs"].iloc[0].split("; ")]
    return audit, clubs


def draw_gaps(audit, clubs, canvas):
    look = GAP_LAYOUT[canvas]
    size, mark = look["text"], look["dot"]
    notes = ["Scores show how well players fit my definition of each role, not how good they are overall.",
             f"The top four are {', '.join(clubs[:-1])} and {clubs[-1]}.",
             f"The table is from {config.CHART_DATA_DAY}.",
             "Left-back and right-back share one full-back average."]
    fig, ax = style.new_chart(canvas)
    y = style.header(ax, "00", "Striker is United\u2019s biggest gap to the top four",
                     "Average score of the starters in each spot")
    style.footer(ax, notes)
    items = [(style.UNITED_RED, "United, Priority spots", "dot"), (style.TEXT, "United, other spots", "dot"),
             (style.SOFT_TEXT, "League average", "marker"), (style.TEXT, "Top four average", "diamond")]
    key_rows = [items[:2], items[2:]] if look["label_above"] else [items]
    for row_items in key_rows:
        y += 24
        style.key(ax, canvas.margin, y, row_items)
        y += 16

    labels = [config.SPOT_LABELS[spot]["label"] for spot in audit["spot"]]
    left = canvas.margin + mark / 2
    if not look["label_above"]:
        left = canvas.margin + max(style.text_width(ax, label, "headline", size + 4) for label in labels) + 40
    right = canvas.width - canvas.margin - mark / 2
    low, high = GAP_SCALE

    def place(score):
        return left + (score - low) / (high - low) * (right - left)

    tick_y = y + size + 4
    top, bottom = tick_y + 10, style.footer_top(ax, notes) - 8
    for tick in GAP_TICKS:
        style.text(ax, place(tick), tick_y, str(tick), color=style.SOFT_TEXT, ha="center")
        ax.plot([place(tick)] * 2, [top, bottom], color=style.GRID, linewidth=1.5, zorder=1)

    row = (bottom - top) / len(audit)
    for i, (label, (_, spot)) in enumerate(zip(labels, audit.iterrows())):
        middle = top + (i + 0.5) * row
        united, league, best = spot["united_average"], spot["league_average"], spot["top_four_average"]
        color = style.UNITED_RED if spot["result"] == config.RESULT_TWO_PLUS_GAPS else style.TEXT
        label_y = middle - mark / 2 - 10 if look["label_above"] else middle + size * 0.35
        style.text(ax, canvas.margin, label_y, label, "headline", size + 4)
        ax.plot([left, right], [middle] * 2, color=style.GRID, linewidth=1.5, zorder=1)
        ax.plot([place(united), place(best)], [middle] * 2, color=style.OTHER_GREY, linewidth=6, zorder=2)
        style.box(ax, place(league) - 3, middle - mark / 2, 6, mark, fill=style.SOFT_TEXT,
                  edge=style.SOFT_TEXT, line_width=0, zorder=3)
        style.diamond(ax, place(best), middle, mark)
        style.dot(ax, place(united), middle, mark, color, zorder=5)
        # United's number sits above its marker and the top four's below, so they never meet
        style.text(ax, place(united), middle - mark / 2 - 7, str(whole(united)), "number_bold", size, color, ha="center")
        style.text(ax, place(best), middle + mark / 2 + size * 0.85 + 3, str(whole(best)), "number", size, ha="center")
    return fig, ax


def main():
    bands, team_minutes, needed, league_median = load_minutes()
    check_minutes_claims(bands, league_median)
    for canvas in MINUTES_LAYOUT:
        fig, ax = draw_minutes(bands, team_minutes, needed, canvas)
        for path in style.save(fig, ax, config.SQUAD_AUDIT_CHARTS_DIR, "squad_minutes"):
            print(f"Saved {path}")

    gaps, top_clubs = load_gaps()
    for canvas in GAP_LAYOUT:
        fig, ax = draw_gaps(gaps, top_clubs, canvas)
        for path in style.save(fig, ax, config.SQUAD_AUDIT_CHARTS_DIR, "gap_to_top_four"):
            print(f"Saved {path}")

    spots = load_spots()
    print("Borderline spots:", [name for name, s in spots.items() if s["borderline"]])
    for canvas in LAYOUTS:
        fig, ax = draw_pitch_map(spots, canvas)
        for path in style.save(fig, ax, config.SQUAD_AUDIT_CHARTS_DIR, "squad_audit_pitch_map"):
            print(f"Saved {path}")


if __name__ == "__main__":
    main()
