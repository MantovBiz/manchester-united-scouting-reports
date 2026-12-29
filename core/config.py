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
POSSESSION_ADJUSTED_STATS = [
    "tackles_total",
    "interceptions",
    "recoveries",
    "dribbled_past",
    "aerial_duels_won",
]
POSSESSION_BASELINE = 50
POSSESSION_ADJUSTED_SUFFIX = "_padj"

# Own-possession adjustment, count * POSSESSION_BASELINE / his team's possession
OWN_POSSESSION_ADJUSTED_STATS = ["accurate_passes"]
OWN_POSSESSION_ADJUSTED_SUFFIX = "_adj"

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

# ---- Step 4: role percentiles ----
ROLE_PERCENTILES_FILE = PROCESSED_DIR / "role_percentiles.csv"

# Percentages built from season totals summed across both seasons.
# name: (numerator stat, [stats added together for the denominator])
DERIVED_PERCENTAGES = {
    "ground_duels_won_percent": ("ground_duels_won", ["ground_duels_attempted"]),
    "duels_won_percent": ("duels_won", ["duels_won", "duels_lost"]),
    "accurate_passes_percent": ("accurate_passes", ["passes_attempted"]),
    "final_third_pass_share": ("final_third_passes", ["accurate_passes_ft"]),
}

# Role templates from SCOUTING_PHILOSOPHY.md. role: {part: {weight, stats}}.
# The overall score is the weighted average of the parts, so only the ratio
# between weights in a role matters. AM/W is the only role with unequal parts.
# Columns ending in _p90 are per 90 values, the rest are DERIVED_PERCENTAGES.
ROLE_TEMPLATES = {
    "FB": {
        "stop_wingers": {
            "weight": 1,
            "stats": [
                "tackles_total_padj_p90",
                "ground_duels_won_percent",
                "dribbled_past_padj_p90",
            ],
        },
        "win_ball_back": {"weight": 1, "stats": ["interceptions_padj_p90", "recoveries_padj_p90"]},
        "width_in_attack": {
            "weight": 1,
            "stats": [
                "accurate_crosses_p90",
                "chances_created_p90",
                "touches_opposition_box_p90",
                "final_third_passes_p90",
            ],
        },
    },
    "CB": {
        "win_duels": {
            "weight": 1,
            "stats": [
                "duels_won_percent",
                "aerial_duels_won_padj_p90",
                "dribbled_past_padj_p90",
            ],
        },
        "read_danger": {
            "weight": 1,
            "stats": [
                "tackles_total_padj_p90",
                "interceptions_padj_p90",
                "recoveries_padj_p90",
            ],
        },
        "play_out": {"weight": 1, "stats": ["accurate_passes_adj_p90", "accurate_passes_percent"]},
    },
    "DM/CM": {
        "win_ball_back": {
            "weight": 1,
            "stats": [
                "tackles_total_padj_p90",
                "interceptions_padj_p90",
                "recoveries_padj_p90",
            ],
        },
        "win_battles": {
            "weight": 1,
            "stats": [
                "duels_won_percent",
                "aerial_duels_won_padj_p90",
                "dribbled_past_padj_p90",
            ],
        },
        "use_ball": {
            "weight": 1,
            "stats": [
                "accurate_passes_p90",
                "accurate_passes_percent",
                "final_third_passes_p90",
                "final_third_pass_share",
            ],
        },
        "create_chances": {"weight": 1, "stats": ["chances_created_p90"]},
    },
    "AM/W": {
        "create_chances": {
            "weight": 0.4,
            "stats": [
                "chances_created_p90",
                "xa_p90",
                "accurate_crosses_p90",
            ],
        },
        "threaten_goal": {
            "weight": 0.4,
            "stats": [
                "xg_p90",
                "total_shots_p90",
                "touches_opposition_box_p90",
            ],
        },
        "work_off_ball": {"weight": 0.2, "stats": ["recoveries_padj_p90", "duels_won_percent"]},
    },
    "ST": {
        "get_chances": {"weight": 1, "stats": ["xg_p90", "touches_opposition_box_p90", "total_shots_p90"]},
        "finish": {"weight": 1, "stats": ["goals_p90", "xgot_p90"]},
        "link_play": {"weight": 1, "stats": ["chances_created_p90", "aerial_duels_won_p90"]},
    },
    "GK": {
        "stop_shots": {"weight": 1, "stats": ["goals_prevented_p90"]},
        "control_box": {"weight": 1, "stats": ["high_claim_p90"]},
        "start_attacks": {"weight": 1, "stats": ["gk_accurate_passes_p90"]},
    },
}

# Stats where a lower value is better. Their percentiles are flipped.
LOWER_IS_BETTER = ["dribbled_past_padj_p90"]

# percentileofscore setting
PERCENTILE_KIND = "mean"
PERCENTILE_SUFFIX = "_pctl"

# ---- Step 5: File 00, United squad audit ----
LINEUPS_FILE = MANUAL_DIR / "united_lineups.csv"
SQUAD_AUDIT_DIR = PROJECT_ROOT / "reports" / "00-squad-audit"
SPOT_AUDIT_FILE = SQUAD_AUDIT_DIR / "spot_audit.csv"
PLAYER_BANDS_FILE = SQUAD_AUDIT_DIR / "player_bands.csv"

MATCH_MINUTES = 90  # the source caps minutes_played at 90 per match

# Spots in the order starters are filled. side limits own-role players to
# that side. lineup_column names the lineup file column for cover players.
SPOTS = [
    {"spot": "GK", "role": "GK", "starters": 1},
    {"spot": "ST", "role": "ST", "starters": 1, "lineup_column": "striker"},
    {"spot": "LB", "role": "FB", "starters": 1, "side": "left", "lineup_column": "left_back"},
    {"spot": "RB", "role": "FB", "starters": 1, "side": "right"},
    {"spot": "CB", "role": "CB", "starters": 2},
    {"spot": "DM/CM", "role": "DM/CM", "starters": 2},
    {"spot": "AM/W", "role": "AM/W", "starters": 3},
]

# Gap cutoffs from SCOUTING_PHILOSOPHY.md
DEPTH_PERCENTILE = 25          # backup below this is a depth gap
DEPTH_MINUTES = 300            # backup under this many spot minutes is a depth gap
AVAILABILITY_SHARE = 0.6       # any starter under this share of United's league minutes

# Quality benchmark. Each club's most-used ranked players in a role, by
# CURRENT_SEASON minutes. A quality gap is United's starters averaging less
# than the league average, which is the mean of the other clubs.
BENCHMARK_PLAYERS = {"GK": 1, "CB": 2, "FB": 2, "DM/CM": 2, "AM/W": 3, "ST": 1}
TOP_CLUBS = 4  # clubs from the top of the table in the top four average

# Result by number of gaps. Two or more is a priority.
RESULT_NO_GAPS = "OK"
RESULT_ONE_GAP = "Weak spot"
RESULT_TWO_PLUS_GAPS = "Priority"

# Player bands from overall_percentile in his final_role, highest first
BANDS = [("Core", 60), ("Solid", 40), ("Upgrade", 0)]

# Margins for the near-cutoff report
NEAR_CUTOFF_MINUTES = 10
NEAR_CUTOFF_PERCENTILE = 2

UNDER_MINUTES_FLAG = MIN_MINUTES  # flag anyone under 900 window minutes

# ---- Step 6: File 01, left-back search ----
LEFT_BACK_DIR = PROJECT_ROOT / "reports" / "01-left-back"
LEFT_BACK_CANDIDATES_FILE = MANUAL_DIR / "left_back_candidates.csv"
LEFT_BACK_CHARTS_DIR = LEFT_BACK_DIR / "charts"
FEASIBILITY_FILE = MANUAL_DIR / "feasibility.csv"
LEFT_BACK_RANKING_FILE = LEFT_BACK_DIR / "left_back_ranking.csv"

SEARCH_ROLE = "FB"
REFERENCE_PLAYER = {"web_name": "Shaw", "team_code": UNITED_TEAM_CODE}

# FB template parts behind each score. More than one part means the average.
SEARCH_DEFEND_PARTS = ["stop_wingers", "win_ball_back"]
SEARCH_ATTACK_PARTS = ["width_in_attack"]

# Run stats, from CURRENT_SEASON only because 2025-26 never recorded them
RUN_STATS = ["number_of_sprints_p90", "sprinting_distance_p90", "top_speed_max"]
RUN_MIN_MINUTES = 300  # CURRENT_SEASON minutes needed for a run score

# Eligible means this age or younger on this date
MAX_AGE = 27
AGE_DATE = "2027-01-01"

# Stress test. One Dirichlet value each for defend, attack and run.
STRESS_TEST_SETS = 5000
STRESS_TEST_SEED = 42
STRESS_TEST_ALPHA = [1, 1, 1]
STRESS_TEST_TOP_N = 3
STRESS_TEST_TIE_DECIMALS = 9  # weighted scores equal to this many decimals are tied

# ---- File 02, striker search ----
STRIKER_DIR = PROJECT_ROOT / "reports" / "02-striker"
STRIKER_RANKING_FILE = STRIKER_DIR / "striker_ranking.csv"
STRIKER_ROLE = "ST"

# Overall score weights, in stress test order. They add up to 1.
STRIKER_WEIGHTS = {"finish": 0.4, "get_chances": 0.2, "link_play": 0.2, "run": 0.2}
STRIKER_STRESS_TEST_ALPHA = [1, 1, 1, 1]

# Ranked strikers need AVAILABILITY_SHARE of their club's league minutes this season
STRIKER_REFERENCES = ["Cunha", "Zirkzee", "Šeško"]   # United players, shown but not ranked
STRIKER_JUST_MISSED = ["Solanke", "Strand Larsen"]   # listed, not ranked
UNLIKELY_SELLERS = [3, 43, 14]                       # Arsenal, Man City, Liverpool

# ---- Step 7: charts ----
FONTS_DIR = PROJECT_ROOT / "assets" / "fonts"
SQUAD_AUDIT_CHARTS_DIR = SQUAD_AUDIT_DIR / "charts"

# Footer text on every chart
CHART_AUTHOR = "Manny Tovar"
CHART_SOURCE = "Source FPL-Core-Insights"
CHART_DATA_DAY = "6 December 2026"
CHART_DATA_DATE = f"Matches to {CHART_DATA_DAY}"

# How names appear on charts. web_name: (full, short). The short name is used
# when the full one doesn't fit. Anyone not listed keeps his web_name.
DISPLAY_NAMES = {
    "B.Fernandes": ("Bruno Fernandes", "Fernandes"),
    "Martinez": ("Lisandro Martínez", "Martínez"),
    "Andrey Santos": ("Andrey Santos", "Santos"),
    "Maatsen": ("Ian Maatsen", "Maatsen"),
    "Hall": ("Lewis Hall", "Hall"),
    "Truffert": ("Adrien Truffert", "Truffert"),
    "Mitchell": ("Tyrick Mitchell", "Mitchell"),
    "Kerkez": ("Milos Kerkez", "Kerkez"),
    "De Cuyper": ("Maxim De Cuyper", "De Cuyper"),
    "Gvardiol": ("Joško Gvardiol", "Gvardiol"),
    "Davis": ("Leif Davis", "Davis"),
    "Lewis-Potter": ("Keane Lewis-Potter", "Lewis-Potter"),
}

# Club names by team code, from the source teams.csv
CLUB_NAMES = {1: "Man Utd", 2: "Leeds", 3: "Arsenal", 4: "Newcastle", 6: "Spurs", 7: "Aston Villa",
              11: "Everton", 14: "Liverpool", 17: "Nott'm Forest", 31: "Crystal Palace", 36: "Brighton",
              43: "Man City", 54: "Fulham", 88: "Hull City", 91: "Bournemouth", 94: "Brentford"}

# Plain names for the audit spots. place finishes "90 min ..."
SPOT_LABELS = {
    "GK": {"label": "Goalkeeper", "place": "in goal"},
    "LB": {"label": "Left-back", "place": "at left-back"},
    "CB": {"label": "Centre-back", "place": "at centre-back"},
    "RB": {"label": "Right-back", "place": "at right-back"},
    "DM/CM": {"label": "Midfield", "place": "in midfield"},
    "AM/W": {"label": "Attack", "place": "in attack"},
    "ST": {"label": "Striker", "place": "up front"},
}

# Plain words for each gap
GAP_LABELS = {"quality_gap": "Below league average", "depth_gap": "Thin cover", "availability_gap": "Plays too few minutes",
              "natural_fit_gap": "Not a natural fit"}
