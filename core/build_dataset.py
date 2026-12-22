"""Step 2. Build one cleaned row per player per match.

Stacks every played gameweek from both seasons, joins player and match
details, works out team possession, cleans blanks, applies the time window
and saves the result. No aggregation happens here.

Run from the project root with
    python -m core.build_dataset
"""

import pandas as pd

from core import config


def gameweek_folders(season):
    """All GW folders for a season, in gameweek order."""
    season_dir = config.SOURCE_DIR / "data" / season / config.TOURNAMENT_SUBPATH
    folders = [p for p in season_dir.glob("GW*") if p.is_dir()]
    return sorted(folders, key=lambda p: int(p.name[2:]))


def is_counting_column(column):
    """True for counting stats, where a blank means zero."""
    return (
        column not in config.NON_COUNTING_COLUMNS
        and not column.endswith(config.PERCENT_SUFFIX)
        and column not in config.KEEP_MISSING_COLUMNS
    )


def fill_counting_blanks(stats, season):
    """Turn blanks into 0 for counting stats present in this gameweek's file.

    Only seasons in ZERO_FILL_SEASONS are filled. Other seasons keep every
    blank as missing.

    Filling per gameweek, before stacking, means a column that does not exist
    in a season's files (corners and tracking columns in 2025-26) stays
    missing after stacking instead of becoming 0.
    """
    if season not in config.ZERO_FILL_SEASONS:
        return stats
    counting = [c for c in stats.columns if is_counting_column(c)]
    stats[counting] = stats[counting].fillna(0)
    return stats


def load_gameweek(season, folder):
    """Load one gameweek and join its own players and matches files.

    Returns None for a gameweek with no player rows (not played yet).
    """
    stats = pd.read_csv(folder / config.PLAYER_MATCH_STATS_FILE)
    if stats.empty:
        return None

    stats = fill_counting_blanks(stats, season)

    players = pd.read_csv(folder / config.PLAYERS_FILE)
    matches = pd.read_csv(folder / config.MATCHES_FILE)
    matches = matches[["match_id", *config.MATCH_COLUMNS_TO_KEEP]]

    rows = stats.merge(players, on="player_id", how="left", indicator="_player_join")
    rows = rows.merge(matches, on="match_id", how="left", indicator="_match_join")

    rows.insert(0, "season", season)
    rows.insert(1, "gameweek", int(folder.name[2:]))
    return rows


def stack_all_gameweeks():
    """Stack every played gameweek from every season in config."""
    frames = []
    for season in config.SEASONS:
        played = 0
        for folder in gameweek_folders(season):
            rows = load_gameweek(season, folder)
            if rows is not None:
                frames.append(rows)
                played += 1
        print(f"{season}: {played} played gameweeks loaded")
    return pd.concat(frames, ignore_index=True)


def report_join_misses(df):
    """Print how many rows found no player or no match, then drop the flags."""
    no_player = (df["_player_join"] == "left_only").sum()
    no_match = (df["_match_join"] == "left_only").sum()
    print(f"Rows with no matching player: {no_player}")
    print(f"Rows with no matching match: {no_match}")
    return df.drop(columns=["_player_join", "_match_join"])


def drop_duplicates(df):
    """Report repeated (season, player_id, match_id) rows, then keep the first."""
    key = ["season", "player_id", "match_id"]
    repeated = df[df.duplicated(key, keep=False)]
    print(f"Rows sharing a repeated (season, player_id, match_id): {len(repeated)}")
    if not repeated.empty:
        examples = repeated.sort_values(key)[[*key, "gameweek", "minutes_played"]]
        print(examples.head(10).to_string(index=False))

    before = len(df)
    df = df.drop_duplicates(key, keep="first")
    print(f"Duplicate rows dropped: {before - len(df)}")
    return df


def add_team_possession(df):
    """Add is_home, opponent_code and team_possession for each player row.

    home_team and away_team in matches.csv are team codes, so they are
    compared with the player's team_code from that gameweek's players.csv.
    """
    is_home = df["team_code"] == df["home_team"]
    is_away = df["team_code"] == df["away_team"]

    df["is_home"] = is_home.where(is_home | is_away)  # missing if neither side matches
    df["opponent_code"] = df["away_team"].where(is_home, df["home_team"].where(is_away))
    df["team_possession"] = df["home_possession"].where(
        is_home, df["away_possession"].where(is_away)
    )

    unmatched = (~(is_home | is_away)).sum()
    print(f"Rows where team_code matches neither side: {unmatched}")
    print(f"Rows with missing team_possession: {df['team_possession'].isna().sum()}")
    return df


def add_tackles_total(df):
    """Add tackles_total from the column that holds total tackles each season.

    The mapping lives in config.TACKLES_TOTAL_SOURCE. Both original columns
    are kept unchanged.
    """
    missing = [s for s in config.SEASONS if s not in config.TACKLES_TOTAL_SOURCE]
    if missing:
        raise ValueError(f"No tackles_total source column set for: {missing}")

    df["tackles_total"] = pd.NA
    for season, column in config.TACKLES_TOTAL_SOURCE.items():
        in_season = df["season"] == season
        df.loc[in_season, "tackles_total"] = df.loc[in_season, column]
    df["tackles_total"] = pd.to_numeric(df["tackles_total"])
    return df


def keep_finished_with_minutes(df):
    """Keep finished matches, then drop rows with 0 or blank minutes."""
    before = len(df)
    df = df[df["finished"].astype(str).str.lower() == "true"]
    print(f"Rows dropped as not finished: {before - len(df)}")

    before = len(df)
    df = df[df["minutes_played"].fillna(0) > 0]
    print(f"Rows dropped for 0 minutes: {before - len(df)}")
    return df


def apply_time_window(df):
    """Keep matches kicking off on or after the window start (UTC).

    utc=True reads 2025-26 times (which carry +00:00) as UTC and treats
    2026-27 times (which carry no zone) as UTC too.
    """
    df["kickoff_time"] = pd.to_datetime(df["kickoff_time"], utc=True, format="ISO8601")
    start = pd.Timestamp(config.WINDOW_START_UTC, tz="UTC")

    print(f"Rows before time window: {len(df)}")
    df = df[df["kickoff_time"] >= start]
    print(f"Rows after time window (kickoff on or after {start.date()} UTC): {len(df)}")
    return df


def main():
    df = stack_all_gameweeks()
    print(f"Stacked rows: {len(df)}")
    df = report_join_misses(df)
    df = drop_duplicates(df)
    df = add_team_possession(df)
    df = add_tackles_total(df)
    df = keep_finished_with_minutes(df)
    df = apply_time_window(df)

    df = df.sort_values(["kickoff_time", "match_id", "player_id"])
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.PLAYER_MATCHES_FILE, index=False)
    print(f"Saved {len(df)} rows to {config.PLAYER_MATCHES_FILE}")


if __name__ == "__main__":
    main()
