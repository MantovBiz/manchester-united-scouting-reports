"""Step 6. File 01, the left-back search.

Scores every left-back candidate on defend, attack and run, compares him
with Shaw, and stress tests the ranking with random weights.

Run from the project root, after core.percentiles, with
    python reports/01-left-back/search.py
"""

import sys
from pathlib import Path

import pandas as pd

# The folder name can't be imported as a package, so make core importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import config, percentiles  # noqa: E402
from core.search import (  # noqa: E402
    RUN_PCTLS, TOP_N_SHARE, add_run_score, add_run_stats, run_comparison_group, stress_test)

SCORES = ["defend", "attack", "run"]  # same order as STRESS_TEST_ALPHA


# ---------- loading ----------

def load_full_backs():
    """Every FB in role_percentiles.csv with his current-season run stats."""
    players = pd.read_csv(config.ROLE_PERCENTILES_FILE, encoding=config.ROLES_FILE_ENCODING)
    return add_run_stats(players[players["final_role"] == config.SEARCH_ROLE])


def load_candidates():
    """The hand-made candidate list. Stops if a birth date isn't a real date."""
    candidates = pd.read_csv(config.LEFT_BACK_CANDIDATES_FILE, encoding=config.ROLES_FILE_ENCODING)
    candidates["birth_date"] = pd.to_datetime(candidates["birth_date"], format="%Y-%m-%d")
    if candidates["birth_date"].isna().any():
        raise ValueError(f"No birth date for {candidates.loc[candidates['birth_date'].isna(), 'web_name'].tolist()}")
    return candidates


def match_players(wanted, full_backs):
    """Find each wanted player in the FB ranking pool.

    Matches web_name and current_team_code. Stops with every problem listed
    if any row doesn't match exactly one player, or two rows match the same one.
    """
    pool = full_backs[full_backs["in_ranking_pool"]]
    problems, codes = [], []
    for row in wanted.itertuples():
        hits = pool[(pool["web_name"] == row.web_name) & (pool["current_team_code"] == row.team_code)]
        if len(hits) != 1:
            problems.append(f"{row.web_name} ({row.team_code}): matches {len(hits)} pool players")
        codes.append(hits["player_code"].iloc[0] if len(hits) == 1 else None)
    found = [c for c in codes if c is not None]
    if len(set(found)) != len(found):
        problems.append("the same player is listed twice")
    if problems:
        raise ValueError("Problems matching left-back candidates:\n  " + "\n  ".join(problems))
    matched = wanted.assign(player_code=codes).drop(columns=["web_name", "team_code"])
    return matched.merge(full_backs, on="player_code", how="left", validate="one_to_one")


# ---------- scoring ----------

def add_scores(rows, run_group):
    """Add defend, attack, run and overall to each row."""
    rows = rows.copy()
    for part in config.SEARCH_DEFEND_PARTS + config.SEARCH_ATTACK_PARTS:
        rows[part] = rows[percentiles.part_column(config.SEARCH_ROLE, part)]
    rows["defend"] = rows[config.SEARCH_DEFEND_PARTS].mean(axis=1, skipna=False)
    rows["attack"] = rows[config.SEARCH_ATTACK_PARTS].mean(axis=1, skipna=False)

    rows = add_run_score(rows, run_group)
    rows["overall"] = rows[SCORES].mean(axis=1, skipna=False)
    return rows


def age_on(birth_date, day):
    """Age in whole years on a date."""
    had_birthday = (day.month, day.day) >= (birth_date.month, birth_date.day)
    return day.year - birth_date.year - (0 if had_birthday else 1)


def add_eligibility(rows):
    """Add age, eligible and shortlistable. The reference player is never eligible."""
    rows = rows.copy()
    day = pd.Timestamp(config.AGE_DATE)
    rows["age"] = pd.array([pd.NA if pd.isna(b) else age_on(b, day) for b in rows["birth_date"]], dtype="Int64")
    rows["eligible"] = (rows["age"] <= config.MAX_AGE).fillna(False).astype(bool) & ~rows["is_reference"]
    rows["shortlistable"] = rows["eligible"] & rows["run"].notna()
    return rows


# ---------- main ----------

def build_ranking():
    full_backs = load_full_backs()
    run_group = run_comparison_group(full_backs)

    candidates = match_players(load_candidates(), full_backs).assign(is_reference=False)
    reference = match_players(pd.DataFrame([config.REFERENCE_PLAYER]), full_backs)
    reference = reference.assign(is_reference=True, birth_date=pd.NaT)
    if reference["player_code"].isin(candidates["player_code"]).any():
        raise ValueError("The reference player is also in the candidate list")

    rows = add_eligibility(add_scores(pd.concat([candidates, reference], ignore_index=True), run_group))

    shaw = rows[rows["is_reference"]].iloc[0]
    margins = ["overall", *SCORES]
    for score in margins:
        rows[f"{score}_margin_over_shaw"] = rows[score] - shaw[score]

    shares, first_ties, top_n_ties = stress_test(rows[rows["shortlistable"]], SCORES, config.STRESS_TEST_ALPHA)
    rows = rows.merge(shares, on="player_code", how="left", validate="one_to_one")

    # Rank only the players who can be shortlisted
    rows["rank"] = rows["overall"].where(rows["shortlistable"]).rank(ascending=False, method="min").astype("Int64")
    rows = rows.sort_values("overall", ascending=False, na_position="last", kind="stable")

    columns = [
        "rank", "player_code", "web_name", "current_team_code", "birth_date", "age",
        "is_reference", "eligible", "shortlistable", "minutes", "minutes_2026_27",
        "overall", "defend", *config.SEARCH_DEFEND_PARTS, "attack", "run",
        *[f"{s}_margin_over_shaw" for s in margins],
        "first_share", TOP_N_SHARE,
        *[c for pair in zip(config.RUN_STATS, RUN_PCTLS) for c in pair],
        "missing_run_stats", "missing_stats",
    ]
    return rows[columns], run_group, first_ties, top_n_ties


def main():
    # Windows saves redirected output in an encoding that lacks some letters in names
    sys.stdout.reconfigure(encoding="utf-8")

    ranking, run_group, first_ties, top_n_ties = build_ranking()
    ranking.to_csv(config.LEFT_BACK_RANKING_FILE, index=False,
                   encoding=config.ROLES_FILE_ENCODING, date_format="%Y-%m-%d")

    print(f"Run comparison group: {len(run_group)} full-backs with at least "
          f"{config.RUN_MIN_MINUTES} minutes in {config.CURRENT_SEASON}")

    def show(title, rows, columns):
        print(f"\n{title}")
        print(rows[columns].round(1).to_string(index=False, na_rep="-"))

    show("RANKING (Shaw is the reference row)", ranking,
         ["rank", "web_name", "age", "eligible", "minutes_2026_27", "overall", "defend",
          *config.SEARCH_DEFEND_PARTS, "attack", "run"])
    show("MARGIN OVER SHAW", ranking[~ranking["is_reference"]],
         ["web_name", *[f"{s}_margin_over_shaw" for s in ["overall", *SCORES]]])
    show("RUN STATS", ranking,
         ["web_name", *[c for pair in zip(config.RUN_STATS, RUN_PCTLS) for c in pair]])
    show(f"STRESS TEST, percent of {config.STRESS_TEST_SETS} weight sets",
         ranking[ranking["shortlistable"]].sort_values(["first_share", TOP_N_SHARE], ascending=False),
         ["web_name", "rank", "first_share", TOP_N_SHARE])
    print(f"Sets with a tie for first: {first_ties}. "
          f"Sets with a tie at the top {config.STRESS_TEST_TOP_N} cutoff: {top_n_ties}.")

    flagged = ranking[ranking["missing_run_stats"].notna() | ranking["missing_stats"].notna()]
    print(f"\nPlayers with a missing stat: {flagged['web_name'].tolist() or 'none'}")
    print(f"Saved {len(ranking)} rows to {config.LEFT_BACK_RANKING_FILE}")


if __name__ == "__main__":
    main()
