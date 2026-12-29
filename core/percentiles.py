"""Step 4. Rank every player within his role.

Combines each player's seasons, works out the stats in his role template,
turns each stat into a percentile against the ranking pool for his role,
then averages stats into part scores and takes the weighted average of the
parts as an overall score.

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
        for part in parts.values():
            stats += [s for s in part["stats"] if s not in stats]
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


def score_parts(rows, pool, role):
    """Stat percentiles, part scores, overall score and missing_stats for rows.

    Each stat is ranked against the pool players who have it. This does not
    add overall_percentile, which needs the pool's own overall scores.
    """
    rows = rows.copy()
    missing = {i: [] for i in rows.index}
    part_columns, weights = [], []

    for part, template in config.ROLE_TEMPLATES[role].items():
        pct_columns = []
        for stat in template["stats"]:
            pct_col = stat + config.PERCENTILE_SUFFIX
            rows[pct_col] = percentile_against(
                pool[stat], rows[stat], stat in config.LOWER_IS_BETTER
            )
            pct_columns.append(pct_col)
            for i in rows.index[rows[stat].isna()]:
                missing[i].append(stat)

        col = part_column(role, part)
        rows[col] = rows[pct_columns].mean(axis=1, skipna=True)
        for i in rows.index[rows[col].isna()]:
            missing[i].append(f"whole part {part}")
        part_columns.append(col)
        weights.append(template["weight"])

    # Weighted average of the parts. A missing part leaves the overall score missing.
    weighted = rows[part_columns] * weights
    rows["overall_score"] = weighted.sum(axis=1, skipna=False) / sum(weights)
    rows["missing_stats"] = pd.Series({i: "; ".join(m) for i, m in missing.items()}).replace("", pd.NA)
    return rows


def score_against_pool(rows, pool, role):
    """Score any players with a role's template against that role's pool.

    rows and pool both need the template stat columns. overall_percentile
    compares each row's overall score with the pool players' own overall
    scores. Used for players in their own role and for players covering
    another role.
    """
    scored = score_parts(rows, pool, role)
    pool_scores = score_parts(pool, pool, role)["overall_score"]
    scored["overall_percentile"] = percentile_against(pool_scores, scored["overall_score"], False)
    return scored


def role_pool(players, role):
    """Ranking pool players whose final_role is this role."""
    return players[(players["final_role"] == role) & players["in_ranking_pool"]]


def score_role(players, role):
    """Score every player whose final_role is this role against its pool."""
    rows = players[players["final_role"] == role]
    pool = role_pool(players, role)
    print(f"{role}: {len(rows)} players, comparison group {len(pool)}")
    return score_against_pool(rows, pool, role)


def load_players():
    """Every player in roles.csv with his combined template stats."""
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
    return players


def score_all_roles(players):
    """Score every player against the pool for his final_role."""
    return pd.concat([score_role(players, role) for role in config.ROLE_TEMPLATES])


def build_role_percentiles():
    players = load_players()
    scored = score_all_roles(players)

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
