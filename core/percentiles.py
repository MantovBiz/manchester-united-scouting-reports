"""Step 4. Rank every player within his role.

Combines each player's seasons, works out the stats in his role template,
turns each stat into a percentile against the ranking pool for his role,
then averages stats into part scores and parts into an overall score.

Run from the project root with
    python -m core.percentiles
"""

import numpy as np
import pandas as pd
from scipy.stats import percentileofscore

from core import config

ROLE_COLUMNS = [
    "player_code",
    "web_name",
    "first_name",
    "second_name",
    "final_role",
    "team_code",
    "current_team_code",
    "side",
    "minutes",
    "minutes_2026_27",
    "in_ranking_pool",
]


def template_stats():
    """Every stat column used by any role, in template order, without repeats."""
    stats = []
    for parts in config.ROLE_TEMPLATES.values():
        for part_stats in parts.values():
            stats += [s for s in part_stats if s not in stats]
    return stats


def part_column(role, part):
    """Name of a part score column, prefixed by role so names never clash."""
    slug = role.lower().replace("/", "_")
    return f"{slug}_{part}_score"


def combine_seasons(seasons):
    """One row per player_code with every template stat.

    Per 90 values are summed totals over summed recorded minutes, times 90.
    Percentages are summed numerators over summed denominators, times 100.
    """
    grouped = seasons.groupby("player_code")
    players = pd.DataFrame(index=grouped.size().index)

    for column in template_stats():
        if column in config.DERIVED_PERCENTAGES:
            continue
        stat = column.removesuffix(config.PER90_SUFFIX)
        total = grouped[stat + config.SUM_SUFFIX].sum(min_count=1)
        minutes = grouped[stat + config.RECORDED_MINUTES_SUFFIX].sum(min_count=1)
        players[column] = total / minutes.where(minutes > 0) * 90

    for name, (numerator, denominators) in config.DERIVED_PERCENTAGES.items():
        top = grouped[numerator + config.SUM_SUFFIX].sum(min_count=1)
        bottom = sum(grouped[d + config.SUM_SUFFIX].sum(min_count=1) for d in denominators)
        players[name] = top / bottom.where(bottom > 0) * 100

    return players.reset_index()


def percentile_against(pool_values, values, lower_is_better):
    """Percentile of each value against the pool, flipped when lower is better.

    Missing values stay missing. 100 minus the percentile is the same as
    ranking the negated values with kind="mean".
    """
    pool_values = pool_values.dropna().to_numpy()
    result = pd.Series(np.nan, index=values.index)
    present = values.notna()
    if present.any() and len(pool_values):
        pct = percentileofscore(pool_values, values[present].to_numpy(), kind=config.PERCENTILE_KIND)
        result[present] = 100 - pct if lower_is_better else pct
    return result


def score_role(players, role, parts):
    """Percentiles, part scores and overall score for every player in one role."""
    in_role = players["final_role"] == role
    pool = in_role & players["in_ranking_pool"]
    rows = players.loc[in_role].copy()
    missing = {i: [] for i in rows.index}
    part_columns = []

    for part, stats in parts.items():
        pct_columns = []
        for stat in stats:
            pct_col = stat + config.PERCENTILE_SUFFIX
            rows[pct_col] = percentile_against(
                players.loc[pool, stat], rows[stat], stat in config.LOWER_IS_BETTER
            )
            pct_columns.append(pct_col)
            for i in rows.index[rows[stat].isna()]:
                missing[i].append(stat)

        col = part_column(role, part)
        rows[col] = rows[pct_columns].mean(axis=1, skipna=True)
        for i in rows.index[rows[col].isna()]:
            missing[i].append(f"whole part {part}")
        part_columns.append(col)

    # A missing part leaves the overall score missing
    rows["overall_score"] = rows[part_columns].mean(axis=1, skipna=False)
    pool_scores = rows.loc[rows["in_ranking_pool"], "overall_score"]
    rows["overall_percentile"] = percentile_against(pool_scores, rows["overall_score"], False)
    rows["missing_stats"] = pd.Series({i: "; ".join(m) for i, m in missing.items()}).replace("", pd.NA)

    print(f"{role}: {in_role.sum()} players, comparison group {pool.sum()}")
    return rows


def build_role_percentiles():
    seasons = pd.read_csv(config.PLAYER_SEASONS_FILE)
    roles = pd.read_csv(
        config.ROLES_FILE,
        encoding=config.ROLES_FILE_ENCODING,
        dtype={"current_team_code": "Int64", **{c: "string" for c in config.MANUAL_COLUMNS}},
    )
    stats = combine_seasons(seasons)
    players = roles[ROLE_COLUMNS].merge(stats, on="player_code", how="left")

    no_role = players["final_role"].isna() | ~players["final_role"].isin(config.ROLE_TEMPLATES)
    if no_role.any():
        raise ValueError(f"Players without a known final_role: {players.loc[no_role, 'web_name'].tolist()}")

    scored = pd.concat(
        [score_role(players, role, parts) for role, parts in config.ROLE_TEMPLATES.items()]
    )

    whole_part = scored["missing_stats"].fillna("").str.contains("whole part")
    print(f"\nPlayers missing a whole part (no overall score): "
          f"{scored.loc[whole_part, 'web_name'].tolist() or 'none'}")

    part_columns = [part_column(r, p) for r, parts in config.ROLE_TEMPLATES.items() for p in parts]
    stat_columns = []
    for stat in template_stats():
        stat_columns += [stat, stat + config.PERCENTILE_SUFFIX]
    columns = ROLE_COLUMNS + ["overall_score", "overall_percentile", "missing_stats"] + part_columns + stat_columns

    scored = scored[columns].sort_values(
        ["final_role", "overall_percentile"], ascending=[True, False], na_position="last"
    )
    scored.to_csv(config.ROLE_PERCENTILES_FILE, index=False, encoding=config.ROLES_FILE_ENCODING)
    print(f"Saved {len(scored)} rows to {config.ROLE_PERCENTILES_FILE}")
    return scored


if __name__ == "__main__":
    build_role_percentiles()
