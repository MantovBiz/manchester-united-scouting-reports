"""Step 3. Give every relevant player a role.

Combines each player's seasons, maps goalkeepers and forwards straight
from FPL position, and splits defenders and midfielders with a Gaussian
mixture model. Hand-filled columns in roles.csv survive every rerun.

Run from the project root with
    python -m core.roles
"""

import pandas as pd
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from core import config

OUTPUT_COLUMNS = [
    "player_code",
    "web_name",
    "first_name",
    "second_name",
    "team_code",
    "current_team_code",
    "position",
    "minutes",
    "minutes_2026_27",
    "in_ranking_pool",
    "model_role",
    "model_probability",
    "needs_check",
    "final_role",
    *config.MANUAL_COLUMNS,
]
DETAIL_COLUMNS = ["web_name", "first_name", "second_name", "team_code", "position"]


def split_stats():
    """Every stat used by any split, without repeats."""
    stats = []
    for split in config.ROLE_SPLITS.values():
        stats += [s for s in split["stats"] if s not in stats]
    return stats


def combine_seasons(seasons):
    """One row per player_code across both seasons.

    Per 90 for each split stat is the summed total over the summed
    recorded minutes, times 90. Details come from the latest season.
    """
    seasons = seasons.sort_values("season")
    grouped = seasons.groupby("player_code")

    players = grouped[DETAIL_COLUMNS].last()
    players["minutes"] = grouped["minutes_played"].sum()
    current = seasons[seasons["season"] == config.CURRENT_SEASON]
    players["minutes_2026_27"] = (
        current.set_index("player_code")["minutes_played"].reindex(players.index).fillna(0)
    )
    players["position_changed"] = grouped["position"].nunique() > 1

    for stat in split_stats():
        total = grouped[stat + config.SUM_SUFFIX].sum(min_count=1)
        minutes = grouped[stat + config.RECORDED_MINUTES_SUFFIX].sum(min_count=1)
        players[stat + config.PER90_SUFFIX] = total / minutes.where(minutes > 0) * 90

    return players.reset_index()


def latest_played_gameweek():
    """Highest gameweek of the current season in player_matches.csv."""
    matches = pd.read_csv(config.PLAYER_MATCHES_FILE, usecols=["season", "gameweek"])
    return int(matches.loc[matches["season"] == config.CURRENT_SEASON, "gameweek"].max())


def add_current_team(players):
    """Add current_team_code from players.csv in the latest played gameweek.

    Joined on player_code. Blank when the player is not listed there.
    Saved as a whole number that allows blanks.
    """
    gameweek = latest_played_gameweek()
    path = (
        config.SOURCE_DIR / "data" / config.CURRENT_SEASON / config.TOURNAMENT_SUBPATH
        / f"GW{gameweek}" / config.PLAYERS_FILE
    )
    listed = pd.read_csv(path, usecols=["player_code", "team_code"])
    current = listed.set_index("player_code")["team_code"]
    players["current_team_code"] = players["player_code"].map(current).astype("Int64")
    print(f"current_team_code from {config.CURRENT_SEASON} GW{gameweek} players.csv, "
          f"not listed: {players['current_team_code'].isna().sum()}")
    return players


def select_players(players):
    """Keep 900+ minute players and every player whose latest team is United."""
    pool = players["minutes"] >= config.MIN_MINUTES
    united = players["team_code"] == config.UNITED_TEAM_CODE
    players = players[pool | united].copy()
    players["in_ranking_pool"] = players["minutes"] >= config.MIN_MINUTES
    return players


def assign_direct_roles(players):
    """Goalkeepers and forwards keep their FPL label."""
    players["model_role"] = players["position"].map(config.POSITION_TO_ROLE)
    players["model_probability"] = pd.NA
    return players


def run_split(players, position, split):
    """Fit one split on 900+ players of a position, then score all of them.

    Players missing any split stat are not scored and are returned by name.
    """
    columns = [s + config.PER90_SUFFIX for s in split["stats"]]
    in_position = players["position"] == position
    complete = players[columns].notna().all(axis=1)
    fit_rows = in_position & complete & players["in_ranking_pool"]
    score_rows = in_position & complete

    scaler = StandardScaler().fit(players.loc[fit_rows, columns])
    gmm = GaussianMixture(
        n_components=config.GMM_COMPONENTS,
        random_state=config.GMM_RANDOM_STATE,
        n_init=config.GMM_N_INIT,
    ).fit(scaler.transform(players.loc[fit_rows, columns]))

    # Name the groups by comparing their means in real per 90 units
    means = pd.DataFrame(scaler.inverse_transform(gmm.means_), columns=split["stats"])
    positive = int(means[split["orient_stat"]].idxmax())
    labels = {
        positive: split["positive_role"],
        1 - positive: split["negative_role"],
    }

    scaled = scaler.transform(players.loc[score_rows, columns])
    players.loc[score_rows, "model_role"] = [labels[c] for c in gmm.predict(scaled)]
    players.loc[score_rows, "model_probability"] = gmm.predict_proba(scaled)[:, positive]

    print(f"\n{position} split: fitted on {fit_rows.sum()}, scored {score_rows.sum()}")
    means.index = [labels[i] for i in means.index]
    print("Group means (per 90):")
    print(means.round(2).to_string())

    return players.loc[in_position & ~complete, "web_name"].tolist()


def assign_model_roles(players):
    """Run every split and print players who could not be scored."""
    unscored = []
    for position, split in config.ROLE_SPLITS.items():
        unscored += run_split(players, position, split)
    print(f"\nPlayers missing a split stat (no model role): {unscored or 'none'}")
    return players


def add_needs_check(players):
    """Flag United players, unsure predictions, position changes and unscored players."""
    probability = pd.to_numeric(players["model_probability"])
    unsure = probability.between(config.CHECK_PROBABILITY_LOW, config.CHECK_PROBABILITY_HIGH)
    in_split = players["position"].isin(config.ROLE_SPLITS.keys())
    unscored = in_split & players["model_role"].isna()
    players["needs_check"] = (
        (players["team_code"] == config.UNITED_TEAM_CODE)
        | unsure
        | players["position_changed"]
        | unscored
    )
    return players


def read_manual_entries(roles_file):
    """Read the existing roles file, or None if there is none yet."""
    if not roles_file.exists():
        return None
    existing = pd.read_csv(
        roles_file,
        encoding=config.ROLES_FILE_ENCODING,
        dtype={c: "string" for c in config.MANUAL_COLUMNS},
    )
    validate_manual_entries(existing)
    return existing


def validate_manual_entries(existing):
    """Stop if confirmed_role or side holds a value that is not allowed.

    Blank is allowed. Values must match exactly, with no case changes or
    stripped spaces. Runs before anything is written.
    """
    problems = []
    for column, allowed in [("confirmed_role", config.VALID_ROLES), ("side", config.VALID_SIDES)]:
        bad = existing[existing[column].notna() & ~existing[column].isin(allowed)]
        for _, row in bad.iterrows():
            problems.append(f"  {row['player_code']} {row['web_name']}: {column} = {row[column]!r}")
    if problems:
        raise ValueError(
            "Invalid values in roles.csv. Allowed roles are "
            f"{config.VALID_ROLES}, sides are {config.VALID_SIDES}, or blank.\n"
            + "\n".join(problems)
        )


def add_final_role(players):
    """final_role is confirmed_role when filled in, otherwise model_role."""
    players["final_role"] = players["confirmed_role"].fillna(players["model_role"])
    return players


def merge_manual_entries(players, all_players, existing):
    """Bring back hand-filled columns, keeping players who dropped off.

    A dropped player is kept only if he has something in a manual column.
    His details are refreshed from the current data where possible.
    """
    for column in config.MANUAL_COLUMNS:
        players[column] = pd.NA
    if existing is None:
        return players

    has_entry = existing[config.MANUAL_COLUMNS].notna().any(axis=1)
    manual = existing.loc[has_entry, ["player_code", *config.MANUAL_COLUMNS]]

    players = players.drop(columns=config.MANUAL_COLUMNS).merge(manual, on="player_code", how="left")

    dropped_codes = manual.loc[~manual["player_code"].isin(players["player_code"]), "player_code"]
    if dropped_codes.empty:
        return players

    current = all_players.set_index("player_code")
    old = existing.set_index("player_code")
    dropped = []
    for code in dropped_codes:
        source = current.loc[code] if code in current.index else old.loc[code]
        row = {c: source.get(c, pd.NA) for c in DETAIL_COLUMNS + ["minutes", "minutes_2026_27"]}
        row.update(
            player_code=code,
            in_ranking_pool=False,
            model_role=pd.NA,
            model_probability=pd.NA,
            needs_check=True,
        )
        row.update(manual.set_index("player_code").loc[code].to_dict())
        dropped.append(row)

    dropped = pd.DataFrame(dropped)
    print(f"\nKept {len(dropped)} players who no longer qualify but have manual entries:")
    print(dropped[["player_code", "web_name", "team_code", "minutes"]].to_string(index=False))
    return pd.concat([players, dropped], ignore_index=True)


def build_roles(roles_file=config.ROLES_FILE):
    """Build the roles table and write it to roles_file."""
    seasons = pd.read_csv(config.PLAYER_SEASONS_FILE)
    all_players = combine_seasons(seasons)
    players = select_players(all_players)
    players = assign_direct_roles(players)
    players = assign_model_roles(players)
    players = add_needs_check(players)

    existing = read_manual_entries(roles_file)
    players = merge_manual_entries(players, all_players, existing)
    players = add_current_team(players)
    players = add_final_role(players)

    players = players.sort_values(
        ["model_role", "minutes"], ascending=[True, False], na_position="last"
    )[OUTPUT_COLUMNS]
    roles_file.parent.mkdir(parents=True, exist_ok=True)
    players.to_csv(roles_file, index=False, encoding=config.ROLES_FILE_ENCODING)
    print(f"\nSaved {len(players)} rows to {roles_file}")
    return players


if __name__ == "__main__":
    build_roles()
