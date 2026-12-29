"""Step 7. File 01 charts. The shortlist against Shaw, and the stress test.

Run from the project root, after search.py, with
    python reports/01-left-back/charts.py
"""

import sys
from pathlib import Path

import pandas as pd

# The folder name can't be imported as a package, so make core importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import config, style  # noqa: E402

# Bars in each shortlist panel, in order
AREAS = {
    "stop_wingers": "Stops wingers",
    "win_ball_back": "Wins the ball back",
    "attack": "Attack",
    "run": "Running",
}
BUDGET_PICK = "Mitchell"
STEADIEST = "Maatsen"
FIRST_MOST_OFTEN = "De Cuyper"
TOP_SHARE = f"top_{config.STRESS_TEST_TOP_N}_share"
STRESS_TEST_ROWS = 9

# Sizes in pixels for each canvas. club_below puts the club and age under the
# name, for panels too narrow to fit everything on one line.
OVERALL_SIZE = 46
SHORTLIST_LAYOUT = {
    style.WIDE: {"columns": 2, "name": 36, "text": 26, "row": 48, "bar": 28,
                 "gap_x": 60, "gap_y": 22, "club_below": True},
    style.TALL: {"columns": 1, "name": 36, "text": 28, "row": 38, "bar": 25,
                 "gap_x": 0, "gap_y": 14, "club_below": False},
}
STRESS_LAYOUT = {
    style.WIDE: {"text": 28, "bar": 44, "note": 420},
    style.TALL: {"text": 28, "bar": 50, "note": 400},
}


def whole(number):
    """Round to a whole number, halves up."""
    return int(number + 0.5)


def full_name(web_name):
    return config.DISPLAY_NAMES.get(web_name, (web_name, web_name))[0]


def require(claim, words):
    """Stop if something the charts say is no longer true."""
    if not claim:
        raise ValueError(f"No longer true in the data. {words}")


# ---------- reading and checking ----------

def load():
    """The ranking, Shaw's row, and the four picks with their scores, best overall first."""
    ranking = pd.read_csv(config.LEFT_BACK_RANKING_FILE, encoding=config.ROLES_FILE_ENCODING)
    picks = pd.read_csv(config.FEASIBILITY_FILE, encoding=config.ROLES_FILE_ENCODING)
    reference = ranking[ranking["is_reference"]]
    require(len(reference) == 1, "The ranking has one reference player")

    matched = picks[["web_name", "team_code", "pick"]].merge(
        ranking, left_on=["web_name", "team_code"], right_on=["web_name", "current_team_code"],
        how="left", validate="one_to_one")
    require(matched["overall"].notna().all(), "Every pick is in the ranking")
    matched = matched.sort_values("overall", ascending=False, kind="stable", ignore_index=True)
    return ranking, reference.iloc[0], matched


def check_shortlist(picks, shaw):
    require(len(picks) == 4, "There are four picks")
    beats_all = [p["web_name"] for _, p in picks.iterrows() if all(p[a] > shaw[a] for a in AREAS)]
    for player in [shaw, *(p for _, p in picks.iterrows())]:
        first_two = (player["stop_wingers"] + player["win_ball_back"]) / 2
        require(abs(player["defend"] - first_two) < 1e-6,
                f"Defending is the average of the first two bars for {player['web_name']}")
        average = (player["defend"] + player["attack"] + player["run"]) / 3
        require(abs(player["overall"] - average) < 1e-6,
                f"Overall is the average of defending, attacking and running for {player['web_name']}")
    require(beats_all == [BUDGET_PICK], f"{BUDGET_PICK} is the only pick who beats Shaw in every area")


def check_stress_test(ranking, picks):
    eligible = ranking[ranking["shortlistable"]]

    def leads(column, name):
        return eligible.loc[eligible[column] == eligible[column].max(), "web_name"].tolist() == [name]

    require(config.STRESS_TEST_SETS == 5000, "The stress test uses 5,000 weightings")
    require(config.STRESS_TEST_TOP_N == 3, "The stress test counts top three finishes")
    require(leads(TOP_SHARE, STEADIEST), f"{STEADIEST} has the most top three finishes")
    require(leads("first_share", FIRST_MOST_OFTEN), f"{FIRST_MOST_OFTEN} finished first most often")
    require(picks.loc[picks["web_name"] == BUDGET_PICK, "pick"].tolist() == ["Budget"],
            f"{BUDGET_PICK} is the budget pick")
    require(leads("stop_wingers", BUDGET_PICK), f"{BUDGET_PICK} is the best at stopping wingers")
    for score in ["defend", "attack", "run"]:
        top = eligible.loc[eligible[score] == eligible[score].max(), "web_name"].tolist()
        require(BUDGET_PICK not in top, f"{BUDGET_PICK} is not the best at {score}")


# ---------- chart 1, the shortlist ----------

def heading_height(look):
    """Space above the first bar in a panel."""
    return look["name"] + (look["text"] + 28 if look["club_below"] else 20)


def draw_panel(ax, player, shaw, x, y, width, look):
    """One pick. Name, club, age, tag and overall score, then a bar for each area."""
    size = look["text"]
    name = full_name(player["web_name"])
    style.text(ax, x, y + look["name"], name, "headline", look["name"])
    name_width = style.text_width(ax, name, "headline", look["name"])
    baseline = y + look["name"]
    club = f"{config.CLUB_NAMES[player['team_code']]}, {int(player['age'])}"
    tag_width = style.text_width(ax, player["pick"], "body_bold", size) + 24

    # Overall score, the biggest number in the panel, at the right edge
    overall = str(whole(player["overall"]))
    style.text(ax, x + width, baseline + 2, overall, "number_bold", OVERALL_SIZE, ha="right")
    overall_left = x + width - style.text_width(ax, overall, "number_bold", OVERALL_SIZE) - 12
    style.text(ax, overall_left, baseline, "Overall", "body_bold", size, ha="right")
    overall_left -= style.text_width(ax, "Overall", "body_bold", size)

    if look["club_below"]:
        tag_left = x + name_width + 18
        style.text(ax, x, baseline + size + 10, club, size=size, color=style.SOFT_TEXT)
    else:
        tag_left = overall_left - 24 - tag_width
        style.text(ax, x + name_width + 16, baseline, club, size=size, color=style.SOFT_TEXT)
    style.box(ax, tag_left, baseline - size, tag_width, size * 1.35, edge=style.TEXT, line_width=2)
    style.text(ax, tag_left + 12, baseline, player["pick"], "body_bold", size, zorder=4)

    bar_left = x + max(style.text_width(ax, label, size=size) for label in AREAS.values()) + 18
    bar_right = x + width - 56
    scale = (bar_right - bar_left) / 100
    top = y + heading_height(look)
    for area, label in AREAS.items():
        middle = top + look["row"] / 2
        bar_top = middle - look["bar"] / 2
        color = style.RECOMMENDED_BLUE if player[area] > shaw[area] else style.OTHER_GREY
        style.text(ax, x, middle + size * 0.35, label, size=size)
        ax.plot([bar_left, bar_right], [middle, middle], color=style.GRID, linewidth=1.5, zorder=1)
        style.box(ax, bar_left, bar_top, player[area] * scale, look["bar"], fill=color, edge=color, line_width=0)
        marker_x = bar_left + shaw[area] * scale
        style.box(ax, marker_x - 4.5, bar_top - 5, 9, look["bar"] + 10, edge=style.PAPER, line_width=0, zorder=3)
        style.box(ax, marker_x - 2.5, bar_top - 5, 5, look["bar"] + 10, fill=style.UNITED_RED,
                  edge=style.UNITED_RED, line_width=0, zorder=4)
        style.text(ax, x + width, middle + size * 0.35, str(whole(player[area])), "number_bold", size, ha="right")
        top += look["row"]


def draw_shortlist(picks, shaw, canvas):
    look = SHORTLIST_LAYOUT[canvas]
    day = pd.Timestamp(config.AGE_DATE)
    notes = ["Scores are out of 100, compared with Premier League full-backs.",
             "Overall averages defending (the first two bars), attacking and running.",
             f"Ages on {day.day} {day:%B %Y}."]
    fig, ax = style.new_chart(canvas)
    y = style.header(ax, "01", "Four ways to replace Luke Shaw",
                     f"{full_name(BUDGET_PICK)} is the only one who beats him in every area")
    style.footer(ax, notes)
    style.key(ax, canvas.margin, y + 24, [
        (style.UNITED_RED, f"Shaw\u2019s score, {whole(shaw['overall'])} overall", "marker"),
        (style.RECOMMENDED_BLUE, "Beats Shaw", "bar"),
        (style.OTHER_GREY, "Below Shaw", "bar"),
    ])

    top, bottom = y + 52, style.footer_top(ax, notes) - 20
    columns, rows = look["columns"], -(-len(picks) // look["columns"])
    width = (canvas.width - 2 * canvas.margin - look["gap_x"] * (columns - 1)) / columns
    height = (bottom - top - look["gap_y"] * (rows - 1)) / rows
    needed = heading_height(look) + look["row"] * len(AREAS)
    if needed > height:
        raise ValueError(f"A panel needs {needed}px and has {height:.0f}px")
    for i, (_, player) in enumerate(picks.iterrows()):
        x = canvas.margin + (i % columns) * (width + look["gap_x"])
        panel_y = top + (i // columns) * (height + look["gap_y"])
        ax.plot([x, x + width], [panel_y, panel_y], color=style.GRID, linewidth=1.5)
        draw_panel(ax, player, shaw, x, panel_y + (height - needed) / 2 + 3, width, look)
    return fig, ax


# ---------- chart 2, the stress test ----------

def draw_stress_test(ranking, picks, canvas):
    look = STRESS_LAYOUT[canvas]
    size = look["text"]
    players = ranking[ranking["shortlistable"]].nlargest(STRESS_TEST_ROWS, TOP_SHARE)
    first = ranking.loc[ranking["web_name"] == FIRST_MOST_OFTEN, "first_share"].iloc[0]
    notes = [f"{BUDGET_PICK} is my budget pick. He is the best at stopping wingers, "
             "but not at defending overall, attacking or running."]
    fig, ax = style.new_chart(canvas)
    y = style.header(ax, "01", f"{STEADIEST} holds up best when priorities change",
                     "How often each left-back made the top three when I changed "
                     f"what matters most {config.STRESS_TEST_SETS:,} times")
    style.footer(ax, notes)
    style.key(ax, canvas.margin, y + 24, [
        (style.RECOMMENDED_BLUE, "My shortlist", "bar"),
        (style.OTHER_GREY, "Everyone else", "bar"),
    ])

    top, bottom = y + 48, style.footer_top(ax, notes) - 14
    row = (bottom - top) / len(players)
    names = [full_name(n) for n in players["web_name"]]
    bar_left = canvas.margin + max(style.text_width(ax, n, "body_bold", size) for n in names) + 20
    bar_right = canvas.width - canvas.margin - style.text_width(ax, "100%", "number_bold", size) - 12
    scale = (bar_right - bar_left) / players[TOP_SHARE].max()
    for i, (name, (_, player)) in enumerate(zip(names, players.iterrows())):
        middle = top + (i + 0.5) * row
        picked = player["web_name"] in set(picks["web_name"])
        color = style.RECOMMENDED_BLUE if picked else style.OTHER_GREY
        width = player[TOP_SHARE] * scale
        style.text(ax, bar_left - 20, middle + size * 0.35, name, "body_bold" if picked else "body", size, ha="right")
        style.box(ax, bar_left, middle - look["bar"] / 2, width, look["bar"], fill=color, edge=color, line_width=0)
        style.text(ax, bar_left + width + 12, middle + size * 0.35, f"{whole(player[TOP_SHARE])}%", "number_bold", size)
    ax.plot([bar_left, bar_left], [top, bottom], color=style.SOFT_TEXT, linewidth=1.5, zorder=3)

    # The note sits beside the two shortest bars
    note = style.wrap_evenly(ax, f"{full_name(FIRST_MOST_OFTEN)} finished first most often, "
                                 f"in {whole(first)} percent of tests.", look["note"], size=size)
    step = size + 8
    note_x = canvas.width - canvas.margin - look["note"]
    note_y = bottom - row - (len(note) * step) / 2 + size
    ax.plot([note_x - 18] * 2, [note_y - size, note_y + (len(note) - 1) * step + 8], color=style.TEXT, linewidth=2)
    for i, line in enumerate(note):
        style.text(ax, note_x, note_y + i * step, line, size=size)
    return fig, ax


def main():
    ranking, shaw, picks = load()
    check_shortlist(picks, shaw)
    check_stress_test(ranking, picks)
    for canvas in [style.WIDE, style.TALL]:
        for name, (fig, ax) in {
            "shortlist_vs_shaw": draw_shortlist(picks, shaw, canvas),
            "stress_test": draw_stress_test(ranking, picks, canvas),
        }.items():
            for path in style.save(fig, ax, config.LEFT_BACK_CHARTS_DIR, name):
                print(f"Saved {path}")


if __name__ == "__main__":
    main()
