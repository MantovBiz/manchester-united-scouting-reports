"""Step 1. Download the pinned Premier League data from FPL-Core-Insights.

Uses a git sparse checkout so only the Premier League folders for the
seasons in config are downloaded, at exactly the pinned commit.

Run from the project root with
    python -m core.fetch_data
"""

import subprocess
from datetime import datetime, timezone

from core import config


def run_git(*args):
    """Run a git command inside the source folder and return its output."""
    result = subprocess.run(
        ["git", "-C", str(config.SOURCE_DIR), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def sparse_paths():
    """Repo paths to keep, one Premier League folder per season."""
    return [f"data/{season}/{config.TOURNAMENT_SUBPATH}" for season in config.SEASONS]


def prepare_repo():
    """Create an empty repo pointing at the source, or reuse an existing one."""
    if (config.SOURCE_DIR / ".git").exists():
        print(f"Reusing existing repo at {config.SOURCE_DIR}")
        run_git("remote", "set-url", "origin", config.SOURCE_REPO_URL)
        return

    config.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Creating repo at {config.SOURCE_DIR}")
    run_git("init", "--quiet")
    run_git("remote", "add", "origin", config.SOURCE_REPO_URL)
    # Nested GW folder paths can exceed the old Windows path limit
    run_git("config", "core.longpaths", "true")


def checkout_pinned_commit():
    """Limit the checkout to the season folders, then fetch and check out the pin."""
    run_git("sparse-checkout", "set", "--cone", *sparse_paths())
    print(f"Fetching commit {config.SOURCE_COMMIT}")
    run_git("fetch", "--quiet", "--depth", "1", "--filter=blob:none",
            "origin", config.SOURCE_COMMIT)
    run_git("checkout", "--quiet", "--detach", "FETCH_HEAD")


def verify():
    """Fail loudly if the commit or any season folder is not what we expect."""
    head = run_git("rev-parse", "HEAD")
    if head != config.SOURCE_COMMIT:
        raise RuntimeError(f"HEAD is {head}, expected {config.SOURCE_COMMIT}")

    for path in sparse_paths():
        folder = config.SOURCE_DIR / path
        if not folder.is_dir():
            raise RuntimeError(f"Missing season folder at the pinned commit: {path}")
    return head


def write_source_info(commit):
    """Record where the data came from and when it was pulled."""
    pulled_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        f"repo_url: {config.SOURCE_REPO_URL}",
        f"commit: {commit}",
        f"seasons: {', '.join(config.SEASONS)}",
        f"paths: {'; '.join(sparse_paths())}",
        f"pulled_at_utc: {pulled_at}",
    ]
    config.SOURCE_INFO_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {config.SOURCE_INFO_FILE}")


def main():
    prepare_repo()
    checkout_pinned_commit()
    commit = verify()
    write_source_info(commit)
    print("Done.")


if __name__ == "__main__":
    main()
