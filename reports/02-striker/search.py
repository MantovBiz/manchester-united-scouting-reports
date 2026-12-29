"""File 02, the striker search.

Scores every striker who meets the minutes rules on finishing, getting
chances, link-up play and running, then stress tests the ranking.

Run from the project root, after core.percentiles, with
    python reports/02-striker/search.py
"""

import sys
from pathlib import Path

import pandas as pd

# The folder name can't be imported as a package, so make core importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import config, percentiles  # noqa: E402
from core.search import (  # noqa: E402
    RUN_PCTLS, TOP_N_SHARE, add_run_score, add_run_stats, run_comparison_group, stress_test)

SCORES = list(config.STRIKER_WEIGHTS)
ROLE_PARTS = list(config.ROLE_TEMPLATES[config.STRIKER_ROLE])
TOTALS = ["goals", "penalties_scored", "xg"]


# ---------- loading ----------

def load_all_players():
    """Every player with his striker stats, run stats, and goal totals for the window."""
    players = add_run_stats(percentiles.load_players())
    seasons = pd.read_csv(config.PLAYER_SEASONS_FILE)
    totals = seasons.groupby("player_code")[[f"{t}{config.SUM_SUFFIX}" for t in TOTALS]].sum(min_count=1)
    totals.columns = TOTALS
    return players.merge(totals, on="player_code", how="left", validate="one_to_one")


def club_minutes():
    """League minutes each club has played this season."""
    matches = pd.read_csv(config.PLAYER_MATCHES_FILE)
    matches = matches[matches["season"] == config.CURRENT_SEASON]
    return matches.groupby("team_code")["match_id"].nunique() * config.MATCH_MINUTES


def find_named(players, names, club=None):
    """Rows for players named in config. Stops unless each name matches exactly one."""
    rows = players if club is None else players[players["current_team_code"] == club]
    found = rows[rows["web_name"].isin(names)]
    if sorted(found["web_name"]) != sorted(names):
        raise ValueError(f"Expected one player each for {names}, found {found['web_name'].tolist()}")
    return found


# ---------- scoring ----------

def add_scores(rows, pool, run_group):
    """Striker parts against the striker pool, running, and the weighted overall score."""
    rows = percentiles.score_parts(rows, pool, config.STRIKER_ROLE)
    for part in ROLE_PARTS:
        rows[part] = rows[percentiles.part_column(config.STRIKER_ROLE, part)]
    rows = add_run_score(rows, run_group)
    # A missing part leaves the overall score missing
    rows["overall"] = (rows[SCORES] * pd.Series(config.STRIKER_WEIGHTS)).sum(axis=1, skipna=False)
    return rows


def without_penalties(players):
    """The same players with penalty goals taken out of goals per 90."""
    players = players.copy()
    players["goals_p90"] *= (1 - players["penalties_scored"] / players["goals"].where(players["goals"] > 0)).fillna(1)
    return players


def add_flags(rows):
    """Plain notes on small samples and missing numbers."""
    def notes(row):
        found = []
        if row["minutes"] < config.UNDER_MINUTES_FLAG:
            found.append(f"small sample, {row['minutes']:.0f} minutes")
        if row["minutes_2026_27"] < config.RUN_MIN_MINUTES:
            found.append(f"no running score, {row['minutes_2026_27']:.0f} minutes this season")
        missing = [m for m in (row["missing_stats"], row["missing_run_stats"]) if pd.notna(m)]
        if missing:
            found.append("missing " + "; ".join(missing))
        return "; ".join(found) or pd.NA

    return rows.assign(flags=[notes(row) for _, row in rows.iterrows()])


def rank(scores):
    return scores.rank(ascending=False, method="min").astype("Int64")


# ---------- main ----------

def build_ranking():
    if abs(sum(config.STRIKER_WEIGHTS.values()) - 1) > 1e-9:
        raise ValueError("The striker weights must add up to 1")

    players = load_all_players()
    pool = percentiles.role_pool(players, config.STRIKER_ROLE)
    run_group = run_comparison_group(pool)
    needed = pool["current_team_code"].map(club_minutes()) * config.AVAILABILITY_SHARE
    enough = pool["minutes_2026_27"] >= needed

    ranked = pool[enough].assign(is_reference=False)
    references = find_named(players, config.STRIKER_REFERENCES, config.UNITED_TEAM_CODE).assign(is_reference=True)
    if ranked["player_code"].isin(references["player_code"]).any():
        raise ValueError("A reference player is also in the ranking")
    just_missed = find_named(pool[~enough], config.STRIKER_JUST_MISSED).assign(needed=needed)

    chosen = pd.concat([ranked, references], ignore_index=True)
    rows = add_scores(chosen, pool, run_group)
    rows["goals_minus_xg"] = rows["goals"] - rows["xg"]
    rows["unlikely_to_sell"] = rows["current_team_code"].isin(config.UNLIKELY_SELLERS)
    rows["club"] = rows["current_team_code"].map(config.CLUB_NAMES)
    if rows["club"].isna().any():
        raise ValueError(f"No club name for {rows.loc[rows['club'].isna(), 'web_name'].tolist()}")
    rows = add_flags(rows)

    # The check without penalty goals. Everyone in the comparison pool loses his too.
    check = add_scores(without_penalties(chosen), without_penalties(pool), run_group)
    in_ranking = ~rows["is_reference"]
    rows["rank"] = rank(rows["overall"].where(in_ranking))
    rows["finish_without_penalties"] = check["finish"]
    rows["overall_without_penalties"] = check["overall"]
    rows["rank_without_penalties"] = rank(check["overall"].where(in_ranking))

    # Stress test with every ranked striker, then without the clubs unlikely to sell
    tests = {"all": in_ranking, "available": in_ranking & ~rows["unlikely_to_sell"]}
    ties = {}
    for name, included in tests.items():
        shares, first_ties, top_n_ties = stress_test(rows[included], SCORES, config.STRIKER_STRESS_TEST_ALPHA)
        shares = shares.rename(columns={c: f"{c}_{name}" for c in ["first_share", TOP_N_SHARE]})
        rows = rows.merge(shares, on="player_code", how="left", validate="one_to_one")
        ties[name] = (int(included.sum()), first_ties, top_n_ties)

    rows = rows.sort_values(["is_reference", "overall"], ascending=[True, False], na_position="last", kind="stable")
    stat_columns = [s for part in config.ROLE_TEMPLATES[config.STRIKER_ROLE].values() for s in part["stats"]]
    columns = [
        "rank", "player_code", "web_name", "club", "current_team_code", "unlikely_to_sell", "is_reference",
        "minutes", "minutes_2026_27", "overall", *SCORES,
        *[f"{c}_{name}" for name in tests for c in ["first_share", TOP_N_SHARE]],
        "goals", "penalties_scored", "xg", "goals_minus_xg",
        "finish_without_penalties", "overall_without_penalties", "rank_without_penalties",
        *[c for s in stat_columns for c in (s, s + config.PERCENTILE_SUFFIX)],
        *[c for pair in zip(config.RUN_STATS, RUN_PCTLS) for c in pair],
        "flags",
    ]
    return rows[columns], just_missed, {"pool": len(pool), "run group": len(run_group), "ties": ties}


def main():
    # Windows saves redirected output in an encoding that lacks some letters in names
    sys.stdout.reconfigure(encoding="utf-8")

    ranking, just_missed, facts = build_ranking()
    ranking.to_csv(config.STRIKER_RANKING_FILE, index=False, encoding=config.ROLES_FILE_ENCODING)

    def show(title, rows, columns):
        print(f"\n{title}")
        print(rows[columns].round(1).to_string(index=False, na_rep="-"))

    ranked, references = ranking[~ranking["is_reference"]], ranking[ranking["is_reference"]]
    print(f"Compared with {facts['pool']} strikers, and {facts['run group']} for running")
    show("RANKING", ranked, ["rank", "web_name", "club", "unlikely_to_sell", "minutes", "minutes_2026_27", "overall", *SCORES])
    show("REFERENCE ONLY", references, ["web_name", "minutes", "minutes_2026_27", "overall", *SCORES, "flags"])
    show("JUST MISSED THE MINUTES, NOT RANKED", just_missed, ["web_name", "minutes", "minutes_2026_27", "needed"])
    for name, (count, first_ties, top_n_ties) in facts["ties"].items():
        columns = [f"first_share_{name}", f"{TOP_N_SHARE}_{name}"]
        rows = ranked[ranked[columns[0]].notna()].sort_values(columns[::-1], ascending=False)
        show(f"STRESS TEST, {count} STRIKERS, percent of {config.STRESS_TEST_SETS} weight sets", rows, ["web_name", "rank", *columns])
        print(f"Sets with a tie for first {first_ties}, at the top {config.STRESS_TEST_TOP_N} cutoff {top_n_ties}")
    show("GOALS, INFORMATION ONLY", ranking, ["web_name", "goals", "penalties_scored", "xg", "goals_minus_xg"])
    show("CHECK WITH PENALTY GOALS TAKEN OUT", ranked,
         ["web_name", "rank", "rank_without_penalties", "finish", "finish_without_penalties", "overall_without_penalties"])
    flagged = ranked[ranked["flags"].notna()]
    print(f"\nRanked players with a flag: {flagged['web_name'].tolist() or 'none'}")
    print(f"Saved {len(ranking)} rows to {config.STRIKER_RANKING_FILE}")


if __name__ == "__main__":
    main()
