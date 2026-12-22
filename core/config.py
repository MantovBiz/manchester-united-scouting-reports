"""Project settings. Values only, no logic."""

from pathlib import Path

# Project root is the folder that contains core/
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Data source
SOURCE_REPO_URL = "https://github.com/olbauday/FPL-Core-Insights.git"
SOURCE_COMMIT = "f20328972b75f72d8e1e3e44b93bad56d826d514"
SEASONS = ["2025-2026", "2026-2027"]
TOURNAMENT_SUBPATH = "By Tournament/Premier League"

# Local paths
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SOURCE_DIR = RAW_DIR / "source"
SOURCE_INFO_FILE = RAW_DIR / "SOURCE.txt"

# Raw files used per gameweek
PLAYER_MATCH_STATS_FILE = "playermatchstats.csv"
PLAYERS_FILE = "players.csv"
MATCHES_FILE = "matches.csv"

# Processed outputs
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PLAYER_MATCHES_FILE = PROCESSED_DIR / "player_matches.csv"

# Time window from SCOUTING_PHILOSOPHY.md. Every match from this kickoff on (UTC).
WINDOW_START_UTC = "2026-01-01"

# Columns from matches.csv kept on each player row
MATCH_COLUMNS_TO_KEEP = [
    "kickoff_time",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "finished",
    "home_possession",
    "away_possession",
]

# playermatchstats columns that are not counting stats. Blanks here stay missing.
# Any column ending in _percent is also treated as not a counting stat.
NON_COUNTING_COLUMNS = [
    "player_id",
    "match_id",
    "minutes_played",
    "start_min",
    "finish_min",
    "top_speed",
]
PERCENT_SUFFIX = "_percent"

# Counting stats that are empty for 2026-27. Blanks stay missing, never 0.
KEEP_MISSING_COLUMNS = [
    "successful_dribbles",
    "successful_dribbles_percent",
    "tackles",
    "tackles_won_percent",
    "defensive_contributions",
    "big_chances_missed",
    "corners",
    "offsides",
    "walking_distance",
]

# Seasons where a blank counting stat means 0. In 2025-26 blanks are real
# gaps in the source data, so they stay missing.
ZERO_FILL_SEASONS = ["2026-2027"]

# Which column holds total tackles in each season. In 2026-27 the
# tackles_won column actually holds total tackles.
TACKLES_TOTAL_SOURCE = {
    "2025-2026": "tackles",
    "2026-2027": "tackles_won",
}

# ---- Step 2 part 2: player seasons ----
PLAYER_SEASONS_FILE = PROCESSED_DIR / "player_seasons.csv"

# Columns in player_matches.csv that describe the player or match, not stats
MATCH_CONTEXT_COLUMNS = [
    "season",
    "gameweek",
    "player_id",
    "match_id",
    "player_code",
    "first_name",
    "second_name",
    "web_name",
    "team_code",
    "position",
    *MATCH_COLUMNS_TO_KEEP,
    "is_home",
    "opponent_code",
    "team_possession",
]

# Player details kept on each season row, taken from his latest match
PLAYER_DETAIL_COLUMNS = ["web_name", "first_name", "second_name", "position", "team_code"]

# Possession adjustment, count * POSSESSION_BASELINE / opponent possession
POSSESSION_ADJUSTED_STATS = ["tackles_total", "interceptions", "recoveries", "dribbled_past"]
POSSESSION_BASELINE = 50
POSSESSION_ADJUSTED_SUFFIX = "_padj"

# Stats saved as a season maximum instead of a sum and per 90
MAX_STATS = ["top_speed"]

# Season column suffixes
SUM_SUFFIX = "_sum"
RECORDED_MINUTES_SUFFIX = "_minutes"
PER90_SUFFIX = "_p90"
MAX_SUFFIX = "_max"

# ---- Step 3: roles ----
MANUAL_DIR = PROJECT_ROOT / "data" / "manual"
ROLES_FILE = MANUAL_DIR / "roles.csv"
ROLES_FILE_ENCODING = "utf-8-sig"  # byte-order mark so Excel shows accents correctly

MIN_MINUTES = 900                  # combined minutes across both seasons
UNITED_TEAM_CODE = 1
CURRENT_SEASON = "2026-2027"       # season used for the minutes_2026_27 column
                                   # and for current_team_code (its latest played gameweek)

# FPL positions that map straight to a role
POSITION_TO_ROLE = {"Goalkeeper": "GK", "Forward": "ST"}

# Model splits. The positive role is the one model_probability refers to,
# and is the group with the higher mean of orient_stat.
ROLE_SPLITS = {
    "Defender": {
        "stats": [
            "accurate_crosses",
            "touches_opposition_box",
            "chances_created",
            "clearances",
            "headed_clearances",
            "aerial_duels_won",
        ],
        "positive_role": "FB",
        "negative_role": "CB",
        "orient_stat": "accurate_crosses",
    },
    "Midfielder": {
        "stats": [
            "touches_opposition_box",
            "interceptions",
            "clearances",
            "recoveries",
            "accurate_passes",
        ],
        "positive_role": "AM/W",
        "negative_role": "DM/CM",
        "orient_stat": "touches_opposition_box",
    },
}
GMM_COMPONENTS = 2
GMM_RANDOM_STATE = 42
GMM_N_INIT = 20

# model_probability in this range (inclusive) means the model is unsure
CHECK_PROBABILITY_LOW = 0.2
CHECK_PROBABILITY_HIGH = 0.8

# Columns filled by hand and never overwritten by a rerun
MANUAL_COLUMNS = ["confirmed_role", "side", "notes"]

# Allowed hand-filled values. Blank is always allowed. Matching is exact.
VALID_ROLES = ["GK", "CB", "FB", "DM/CM", "AM/W", "ST"]
VALID_SIDES = ["left", "right"]
