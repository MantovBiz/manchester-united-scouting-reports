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
