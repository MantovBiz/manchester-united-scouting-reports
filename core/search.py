"""Shared pieces of every player search. The running score and the stress test."""

import numpy as np
import pandas as pd

from core import config, percentiles

RUN_PCTLS = [s + config.PERCENTILE_SUFFIX for s in config.RUN_STATS]
TOP_N_SHARE = f"top_{config.STRESS_TEST_TOP_N}_share"


def add_run_stats(players):
    """Add each player's current-season run stats."""
    seasons = pd.read_csv(config.PLAYER_SEASONS_FILE)
    current = seasons.loc[seasons["season"] == config.CURRENT_SEASON, ["player_code", *config.RUN_STATS]]
    return players.merge(current, on="player_code", how="left", validate="one_to_one")


def run_comparison_group(players):
    """Ranking pool players with enough current-season minutes."""
    return players[players["in_ranking_pool"] & (players["minutes_2026_27"] >= config.RUN_MIN_MINUTES)]


def add_run_score(rows, run_group):
    """Add a percentile for each run stat, their average as run, and missing_run_stats."""
    rows = rows.copy()
    enough_minutes = rows["minutes_2026_27"] >= config.RUN_MIN_MINUTES
    for stat, pctl in zip(config.RUN_STATS, RUN_PCTLS):
        rows[pctl] = percentiles.percentile_against(run_group[stat], rows[stat], stat in config.LOWER_IS_BETTER)
        rows[pctl] = rows[pctl].where(enough_minutes)

    # Average whatever run stats exist. All three missing leaves run missing.
    rows["run"] = rows[RUN_PCTLS].mean(axis=1, skipna=True)
    rows["missing_run_stats"] = [
        "; ".join(s for s in config.RUN_STATS if pd.isna(row[s])) or pd.NA for _, row in rows.iterrows()
    ]
    return rows


def stress_test(players, scores, alpha):
    """Rank players under random weights. alpha has one Dirichlet value per score.

    Returns first-place and top N shares per player, plus how many weight
    sets had a tie for first and a tie across the top N cutoff. A player's
    place is 1 plus the number of players strictly above him, so tied
    players share the better place and all of them are counted.
    """
    if players[scores].isna().any().any():
        raise ValueError(f"Stress test players need every score in {scores}")
    if len(scores) != len(alpha):
        raise ValueError(f"{len(scores)} scores but {len(alpha)} Dirichlet values")
    rng = np.random.default_rng(config.STRESS_TEST_SEED)
    weights = rng.dirichlet(alpha, size=config.STRESS_TEST_SETS)

    # One row per weight set, one column per player
    totals = (weights @ players[scores].to_numpy().T).round(config.STRESS_TEST_TIE_DECIMALS)
    places = 1 + (totals[:, None, :] > totals[:, :, None]).sum(axis=2)

    first, top_n = places == 1, places <= config.STRESS_TEST_TOP_N
    shares = pd.DataFrame({
        "player_code": players["player_code"].to_numpy(),
        "first_share": first.mean(axis=0) * 100,
        TOP_N_SHARE: top_n.mean(axis=0) * 100,
    })
    first_ties = int((first.sum(axis=1) > 1).sum())
    top_n_ties = int((top_n.sum(axis=1) > config.STRESS_TEST_TOP_N).sum())
    return shares, first_ties, top_n_ties
