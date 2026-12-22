"""Step 2 part 2. Turn player match rows into one row per player per season.

Adds possession-adjusted stats and ground duels attempted to each match,
then sums each player's season. No minutes minimum is applied here.

Run from the project root with
    python -m core.build_seasons
"""

import numpy as np
import pandas as pd

from core import config


def add_possession_adjusted(df):
    """Add <stat>_padj = count * 50 / opponent possession for each match.

    Opponent possession is the other side's possession column. A blank
    count gives a blank adjusted value.
    """
    opponent_possession = df["away_possession"].where(df["is_home"], df["home_possession"])
    for stat in config.POSSESSION_ADJUSTED_STATS:
        adjusted = df[stat] * config.POSSESSION_BASELINE / opponent_possession
        df[stat + config.POSSESSION_ADJUSTED_SUFFIX] = adjusted
    return df


def add_own_possession_adjusted(df):
    """Add <stat>_adj = count * 50 / his own team's possession for each match."""
    for stat in config.OWN_POSSESSION_ADJUSTED_STATS:
        adjusted = df[stat] * config.POSSESSION_BASELINE / df["team_possession"]
        df[stat + config.OWN_POSSESSION_ADJUSTED_SUFFIX] = adjusted
    return df


def add_passes_attempted(df):
    """Work out passes attempted per match.

    accurate_passes / accurate_passes_percent * 100, rounded. When the
    percent is 0 or blank, attempts are taken as accurate_passes.
    """
    accurate = df["accurate_passes"]
    percent = df["accurate_passes_percent"]
    from_percent = (accurate / percent * 100).round()
    df["passes_attempted"] = from_percent.where(percent > 0, accurate)
    fallback = ~(percent > 0) & accurate.notna()
    print(f"Rows using passes_attempted fallback (percent 0 or blank): {fallback.sum()}, "
          f"of which with accurate passes above 0: {(fallback & (accurate > 0)).sum()}")
    return df


def add_final_third_pass_base(df):
    """Add accurate_passes_ft, accurate passes only where final_third_passes was recorded."""
    df["accurate_passes_ft"] = df["accurate_passes"].where(df["final_third_passes"].notna())
    return df


def add_ground_duels_attempted(df):
    """Work out ground duels attempted per match and flag unclear rows.

    1. Ground duels won above 0 with a usable percent:
       won / percent * 100, rounded.
    2. Ground duels won above 0 but percent 0 or blank, or ground duels won
       is 0 and aerial duels won above 0:
       duels_won + duels_lost - aerial attempts.
       Aerial attempts are aerial won / aerial percent * 100, rounded,
       or 0 when no aerial duels were won.
    3. Ground and aerial duels won both 0:
       duels_lost. Flagged as ground_duels_unclear when duels_lost is above 0.
    """
    ground_won = df["ground_duels_won"]
    ground_pct = df["ground_duels_won_percent"]
    aerial_won = df["aerial_duels_won"]
    aerial_pct = df["aerial_duels_won_percent"]
    total_duels = df["duels_won"] + df["duels_lost"]

    aerial_attempts = (aerial_won / aerial_pct * 100).round().where(aerial_won > 0, 0)

    from_percent = (ground_won > 0) & (ground_pct > 0)
    from_totals = ((ground_won > 0) & ~(ground_pct > 0)) | ((ground_won == 0) & (aerial_won > 0))
    no_duels_won = (ground_won == 0) & (aerial_won == 0)

    df["ground_duels_attempted"] = np.select(
        [from_percent, from_totals, no_duels_won],
        [(ground_won / ground_pct * 100).round(), total_duels - aerial_attempts, df["duels_lost"]],
        default=np.nan,
    )
    df["ground_duels_unclear"] = no_duels_won & (df["duels_lost"] > 0)

    print(f"Rows using rule 1 (percent): {from_percent.sum()}")
    print(f"Rows using rule 2 (totals minus aerial): {from_totals.sum()}")
    print(f"Rows using rule 3 (duels lost): {no_duels_won.sum()}")
    print(f"Rows flagged ground_duels_unclear: {df['ground_duels_unclear'].sum()}")
    print(f"Rows with no ground_duels_attempted: {df['ground_duels_attempted'].isna().sum()}")
    return df


def summed_stat_columns(df):
    """Every stat that gets a season sum, recorded minutes and per 90.

    That is every stat column except the non-counting ones, percent
    columns and max-only stats. The keep-missing columns are included,
    since they are counting stats that simply may not be recorded.
    """
    stats = [
        c for c in df.columns
        if c not in config.MATCH_CONTEXT_COLUMNS
        and c not in config.NON_COUNTING_COLUMNS
        and c not in config.MAX_STATS
        and not c.endswith(config.PERCENT_SUFFIX)
        and c != "ground_duels_unclear"
    ]
    not_numeric = [c for c in stats if not pd.api.types.is_numeric_dtype(df[c])]
    if not_numeric:
        raise ValueError(f"Expected numeric stat columns, got: {not_numeric}")
    return stats


def build_player_seasons(df):
    """Group by season and player_code and build the season columns."""
    key = ["season", "player_code"]
    df = df.sort_values("kickoff_time")
    grouped = df.groupby(key)

    details = grouped[config.PLAYER_DETAIL_COLUMNS].last()
    minutes = grouped["minutes_played"].sum()

    stats = summed_stat_columns(df)

    # Season sum. min_count=1 keeps it missing when no match recorded the stat.
    sums = grouped[stats].sum(min_count=1).add_suffix(config.SUM_SUFFIX)

    # Minutes from matches where each stat was recorded
    recorded = pd.DataFrame(
        {s: df["minutes_played"].where(df[s].notna()) for s in stats}
    )
    recorded[key] = df[key]
    recorded_minutes = recorded.groupby(key)[stats].sum(min_count=1)

    per90 = sums.to_numpy() / recorded_minutes.to_numpy() * 90
    per90 = pd.DataFrame(per90, index=sums.index, columns=[s + config.PER90_SUFFIX for s in stats])
    recorded_minutes = recorded_minutes.add_suffix(config.RECORDED_MINUTES_SUFFIX)

    # Ground duel percent from season totals, over matches where both are recorded
    both = df["ground_duels_won"].notna() & df["ground_duels_attempted"].notna()
    won = df["ground_duels_won"].where(both).groupby([df[k] for k in key]).sum(min_count=1)
    attempted = df["ground_duels_attempted"].where(both).groupby([df[k] for k in key]).sum(min_count=1)
    ground_pct = (won / attempted.where(attempted > 0) * 100).rename("ground_duels_won_percent")

    unclear = grouped["ground_duels_unclear"].sum().rename("ground_duels_unclear_matches")
    maxes = grouped[config.MAX_STATS].max().add_suffix(config.MAX_SUFFIX)

    # Interleave sum, recorded minutes and per 90 for each stat
    triplets = []
    for s in stats:
        triplets += [s + config.SUM_SUFFIX, s + config.RECORDED_MINUTES_SUFFIX, s + config.PER90_SUFFIX]
    stat_block = pd.concat([sums, recorded_minutes, per90], axis=1)[triplets]

    seasons = pd.concat(
        [details, minutes, ground_pct, unclear, maxes, stat_block], axis=1
    ).reset_index()
    return seasons


def main():
    df = pd.read_csv(config.PLAYER_MATCHES_FILE)
    print(f"Read {len(df)} match rows from {config.PLAYER_MATCHES_FILE}")

    df = add_possession_adjusted(df)
    df = add_own_possession_adjusted(df)
    df = add_ground_duels_attempted(df)
    df = add_passes_attempted(df)
    df = add_final_third_pass_base(df)
    seasons = build_player_seasons(df)

    seasons = seasons.sort_values(["season", "player_code"])
    seasons.to_csv(config.PLAYER_SEASONS_FILE, index=False)
    print(f"Saved {len(seasons)} player-season rows to {config.PLAYER_SEASONS_FILE}")
    print(seasons.groupby("season").size().rename("rows").to_string())


if __name__ == "__main__":
    main()
