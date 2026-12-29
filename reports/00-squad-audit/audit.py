"""Step 5. File 00, the United squad audit.

Fills every spot with starters and a backup from current United players,
finds quality, depth, availability and natural fit gaps, and bands every player.

Run from the project root with
    python reports/00-squad-audit/audit.py
"""

import sys
from pathlib import Path

import pandas as pd

# The folder name can't be imported as a package, so make core importable
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core import config, percentiles  # noqa: E402

LINEUP_SPOTS = [s for s in config.SPOTS if "lineup_column" in s]


# ---------- loading ----------

def load_united_matches():
    """United's 2026-27 player match rows."""
    matches = pd.read_csv(config.PLAYER_MATCHES_FILE)
    return matches[
        (matches["season"] == config.CURRENT_SEASON)
        & (matches["team_code"] == config.UNITED_TEAM_CODE)
    ]


def league_median_regulars():
    """Median number of regulars per club this season.

    A regular has played at least AVAILABILITY_SHARE of his club's league
    minutes. Only minutes for that club count.
    """
    matches = pd.read_csv(config.PLAYER_MATCHES_FILE)
    matches = matches[matches["season"] == config.CURRENT_SEASON]
    club_minutes = matches.groupby("team_code")["match_id"].nunique() * config.MATCH_MINUTES
    played = matches.groupby(["team_code", "player_code"])["minutes_played"].sum()
    needed = config.AVAILABILITY_SHARE * club_minutes
    regular = played >= played.index.get_level_values("team_code").map(needed).to_numpy()
    return regular.groupby("team_code").sum().median()


def league_table():
    """Clubs in table order from finished matches, by points, goal difference, then goals."""
    season_dir = config.SOURCE_DIR / "data" / config.CURRENT_SEASON / config.TOURNAMENT_SUBPATH
    matches = pd.concat([pd.read_csv(f) for f in season_dir.glob(f"GW*/{config.MATCHES_FILE}")])
    matches = matches[matches["finished"]].drop_duplicates("match_id")
    home = matches[["home_team", "home_score", "away_score"]].set_axis(["team_code", "scored", "conceded"], axis=1)
    away = matches[["away_team", "away_score", "home_score"]].set_axis(["team_code", "scored", "conceded"], axis=1)
    results = pd.concat([home, away])
    results["points"] = 3 * (results["scored"] > results["conceded"]) + (results["scored"] == results["conceded"])
    table = results.groupby("team_code")[["points", "scored", "conceded"]].sum()
    table["difference"] = table["scored"] - table["conceded"]
    table = table.sort_values(["points", "difference", "scored"], ascending=False)
    table.index = table.index.astype(int)
    order = table[["points", "difference", "scored"]]
    if (order.iloc[config.TOP_CLUBS - 1] == order.iloc[config.TOP_CLUBS]).all():
        raise ValueError(f"Two clubs are level for place {config.TOP_CLUBS} in the table")
    return table


def load_lineups():
    return pd.read_csv(config.LINEUPS_FILE, dtype=str, keep_default_na=False)


# ---------- lineup checks and minutes ----------

def validate_lineups(lineups, united, united_matches):
    """Stop if a lineup cell is blank, unknown, or names a non-starter.

    Returns a long table of (spot, gameweek, player_code, web_name).
    """
    problems, rows = [], []
    if lineups["gameweek"].duplicated().any():
        problems.append(f"repeated gameweeks: {lineups.loc[lineups['gameweek'].duplicated(), 'gameweek'].tolist()}")

    for _, line in lineups.iterrows():
        gameweek = int(line["gameweek"])
        for spot in LINEUP_SPOTS:
            column = spot["lineup_column"]
            name = line[column].strip()
            where = f"GW{gameweek} {column}"
            if not name:
                problems.append(f"{where}: blank")
                continue
            hits = united[united["web_name"] == name]
            if len(hits) != 1:
                problems.append(f"{where}: '{name}' matches {len(hits)} current United players")
                continue
            code = hits["player_code"].iloc[0]
            started = united_matches[
                (united_matches["gameweek"] == gameweek)
                & (united_matches["player_code"] == code)
                & (united_matches["start_min"] == 0)
            ]
            if started.empty:
                problems.append(f"{where}: '{name}' did not start United's GW{gameweek} match")
                continue
            rows.append({
                "spot": spot["spot"],
                "gameweek": gameweek,
                "player_code": code,
                "web_name": name,
                "minutes": started["minutes_played"].sum(),
            })

    if problems:
        raise ValueError("Problems in united_lineups.csv:\n  " + "\n  ".join(problems))
    return pd.DataFrame(rows)


# ---------- candidates ----------

def own_role_mask(united, spot):
    mask = united["final_role"] == spot["role"]
    if "side" in spot:
        mask &= united["side"] == spot["side"]
    return mask


def spot_candidates(spot, united, own_scores, players, lineup_minutes):
    """Everyone who can fill a spot, with spot minutes and percentile.

    Own-role players get all their 2026-27 minutes and their own
    overall_percentile. Cover players get their lineup minutes in that spot
    and are scored on their whole window against the spot role's pool.
    """
    own = united[own_role_mask(united, spot)].copy()
    own["type"] = "own role"
    own["spot_minutes"] = own["minutes_2026_27"]
    own["percentile"] = own["player_code"].map(own_scores)

    cover = pd.DataFrame()
    if "lineup_column" in spot:
        in_spot = lineup_minutes[lineup_minutes["spot"] == spot["spot"]]
        minutes = in_spot.groupby("player_code")["minutes"].sum()
        cover_codes = [c for c in minutes.index if c not in set(own["player_code"])]
        if cover_codes:
            cover = united[united["player_code"].isin(cover_codes)].copy()
            cover["type"] = "cover"
            cover["spot_minutes"] = cover["player_code"].map(minutes)
            pool = percentiles.role_pool(players, spot["role"])
            stats = players[players["player_code"].isin(cover_codes)]
            scored = percentiles.score_against_pool(stats, pool, spot["role"])
            cover["percentile"] = cover["player_code"].map(
                scored.set_index("player_code")["overall_percentile"]
            )

    candidates = pd.concat([own, cover], ignore_index=True)
    if candidates["percentile"].isna().any():
        raise ValueError(f"{spot['spot']}: no percentile for {candidates.loc[candidates['percentile'].isna(), 'web_name'].tolist()}")
    return candidates.sort_values("spot_minutes", ascending=False, kind="stable")


# ---------- allocation ----------

def pick_top(candidates, count, taken, spot_name, label):
    """Top `count` candidates by spot minutes, skipping taken players.

    Stops if the last pick ties on minutes with the next candidate.
    """
    available = candidates[~candidates["player_code"].isin(taken)]
    if len(available) < count:
        raise ValueError(f"{spot_name}: only {len(available)} candidates for {count} {label} slot(s)")
    picked = available.head(count)
    if len(available) > count:
        last = picked["spot_minutes"].iloc[-1]
        tied = available[available["spot_minutes"] == last]
        if len(tied) > 1 and not tied.index.isin(picked.index).all():
            raise ValueError(
                f"{spot_name} {label}: tie on {last} minutes between {tied['web_name'].tolist()}"
            )
    return picked, available


def allocate(candidates_by_spot):
    """Pick every starter in spot order, then every backup."""
    taken, starters, backups, margins = set(), {}, {}, []

    for spot in config.SPOTS:
        name = spot["spot"]
        picked, available = pick_top(candidates_by_spot[name], spot["starters"], taken, name, "starter")
        starters[name] = picked
        taken |= set(picked["player_code"])
        if len(available) > spot["starters"]:
            nxt = available.iloc[spot["starters"]]
            margins.append((name, "starter", picked.iloc[-1], nxt))

    for spot in config.SPOTS:
        name = spot["spot"]
        available = candidates_by_spot[name][~candidates_by_spot[name]["player_code"].isin(taken)]
        if available.empty:
            backups[name] = None
            continue
        picked, available = pick_top(candidates_by_spot[name], 1, taken, name, "backup")
        backups[name] = picked.iloc[0]
        if len(available) > 1:
            margins.append((name, "backup", picked.iloc[0], available.iloc[1]))

    return starters, backups, margins


# ---------- quality benchmark ----------

def club_averages(players, clubs, role):
    """Average percentile of each club's most-used ranked players in a role.

    A club with too few ranked players uses the ones it has. A club with none
    is left out.
    """
    count = config.BENCHMARK_PLAYERS[role]
    pool = players[players["in_ranking_pool"] & (players["final_role"] == role) & (players["minutes_2026_27"] > 0)]
    averages = {}
    for club in clubs:
        squad = pool[pool["current_team_code"] == club].sort_values("minutes_2026_27", ascending=False, kind="stable")
        if len(squad) > count and squad["minutes_2026_27"].iloc[count - 1] == squad["minutes_2026_27"].iloc[count]:
            raise ValueError(f"Club {club} {role}: tie on minutes for the last place")
        if len(squad):
            averages[club] = squad["overall_percentile"].head(count).mean()
    return pd.Series(averages)


def build_benchmarks(table):
    """League and top four averages for every role. United are left out of the league average."""
    players = pd.read_csv(config.ROLE_PERCENTILES_FILE, encoding=config.ROLES_FILE_ENCODING)
    top = list(table.index[:config.TOP_CLUBS])
    benchmarks = {}
    for role in config.BENCHMARK_PLAYERS:
        clubs = club_averages(players, table.index, role)
        if not set(top) <= set(clubs.index):
            raise ValueError(f"A top club has no ranked {role}")
        others = clubs.drop(config.UNITED_TEAM_CODE, errors="ignore")
        benchmarks[role] = {"league": others.mean(), "clubs": len(others), "top": clubs[top].mean()}
    return benchmarks


# ---------- gaps ----------

def rating(gap_count):
    return (config.RESULT_NO_GAPS if gap_count == 0
            else config.RESULT_ONE_GAP if gap_count == 1
            else config.RESULT_TWO_PLUS_GAPS)


def is_borderline(starters, backup, availability_minutes, league_average, gaps):
    """True if crossing one nearby cutoff would change the spot's rating.

    Moves one number at a time to the other side of its cutoff, works out that
    check again, and compares the rating.
    """
    points, minutes = config.NEAR_CUTOFF_PERCENTILE, config.NEAR_CUTOFF_MINUTES
    now = rating(sum(gaps.values()))

    def changes(check, flagged):
        return rating(sum({**gaps, check: flagged}.values())) != now

    if abs(starters["percentile"].mean() - league_average) <= points and changes("quality", not gaps["quality"]):
        return True

    short = starters["minutes_2026_27"] < availability_minutes
    for i, played in starters["minutes_2026_27"].items():
        if abs(played - availability_minutes) <= minutes:
            crossed = short.copy()
            crossed[i] = not crossed[i]
            if changes("availability", bool(crossed.any())):
                return True

    if backup is not None:
        low = backup["percentile"] < config.DEPTH_PERCENTILE
        few = backup["spot_minutes"] < config.DEPTH_MINUTES
        if abs(backup["percentile"] - config.DEPTH_PERCENTILE) <= points and changes("depth", bool(not low or few)):
            return True
        if abs(backup["spot_minutes"] - config.DEPTH_MINUTES) <= minutes and changes("depth", bool(low or not few)):
            return True
    return False


def find_gaps(starters, backup, availability_minutes, league_average):
    reasons = []
    average = starters["percentile"].mean()
    quality = bool(average < league_average)
    if quality:
        reasons.append(f"quality: {average:.1f} against a league average of {league_average:.1f}")

    if backup is None:
        depth, why = True, "no backup"
    else:
        bits = []
        if backup["percentile"] < config.DEPTH_PERCENTILE:
            bits.append(f"{backup['percentile']:.1f} pctl")
        if backup["spot_minutes"] < config.DEPTH_MINUTES:
            bits.append(f"{backup['spot_minutes']:.0f} min")
        depth, why = bool(bits), f"{backup['web_name']} " + ", ".join(bits)
    if depth:
        reasons.append("depth: " + why)

    short = starters[starters["minutes_2026_27"] < availability_minutes]
    availability = not short.empty
    if availability:
        reasons.append("availability: " + ", ".join(f"{r.web_name} {r.minutes_2026_27:.0f} min" for r in short.itertuples()))

    # A cover starter's confirmed main role is a different spot
    unnatural = starters[starters["type"] == "cover"]
    natural_fit = not unnatural.empty
    if natural_fit:
        reasons.append("natural fit: " + ", ".join(f"{r.web_name} is {r.final_role}" for r in unnatural.itertuples()))

    gaps = {"quality": quality, "depth": depth, "availability": availability, "natural_fit": natural_fit}
    return gaps, "; ".join(reasons)


def person_columns(prefix, row):
    if row is None:
        return {f"{prefix}_{k}": pd.NA for k in
                ["name", "type", "spot_minutes", "minutes_2026_27", "percentile", "under_900"]}
    return {
        f"{prefix}_name": row["web_name"],
        f"{prefix}_type": row["type"],
        f"{prefix}_spot_minutes": row["spot_minutes"],
        f"{prefix}_minutes_2026_27": row["minutes_2026_27"],
        f"{prefix}_percentile": row["percentile"],
        f"{prefix}_under_900": row["minutes"] < config.UNDER_MINUTES_FLAG,
    }


def build_spot_audit(starters, backups, availability_minutes, league_minutes, benchmarks):
    rows = []
    max_starters = max(s["starters"] for s in config.SPOTS)
    for spot in config.SPOTS:
        name = spot["spot"]
        row = {"spot": name, "role": spot["role"], "starters_needed": spot["starters"]}
        for i in range(max_starters):
            player = starters[name].iloc[i] if i < len(starters[name]) else None
            row.update(person_columns(f"starter_{i + 1}", player))
        row.update(person_columns("backup", backups[name]))
        benchmark = benchmarks[spot["role"]]
        gaps, reasons = find_gaps(starters[name], backups[name], availability_minutes, benchmark["league"])
        row.update({f"{check}_gap": found for check, found in gaps.items()})
        row.update(gap_count=sum(gaps.values()), result=rating(sum(gaps.values())), gap_reasons=reasons,
                   team_league_minutes=league_minutes,
                   united_average=starters[name]["percentile"].mean(),
                   league_average=benchmark["league"], league_average_clubs=benchmark["clubs"],
                   top_four_average=benchmark["top"],
                   borderline=is_borderline(starters[name], backups[name], availability_minutes,
                                            benchmark["league"], gaps))
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- bands ----------

def band_for(percentile):
    if pd.isna(percentile):
        return pd.NA
    for name, cutoff in config.BANDS:
        if percentile >= cutoff:
            return name
    return config.BANDS[-1][0]


def build_player_bands(own_scored):
    rows = []
    for _, p in own_scored.iterrows():
        parts = config.ROLE_TEMPLATES[p["final_role"]]
        scores = {part: p[percentiles.part_column(p["final_role"], part)] for part in parts}
        scores = {k: v for k, v in scores.items() if pd.notna(v)}
        weakest = min(scores, key=scores.get) if scores else pd.NA
        rows.append({
            "player_code": p["player_code"],
            "web_name": p["web_name"],
            "final_role": p["final_role"],
            "side": p["side"],
            "minutes": p["minutes"],
            "minutes_2026_27": p["minutes_2026_27"],
            "in_ranking_pool": p["in_ranking_pool"],
            "under_900": p["minutes"] < config.UNDER_MINUTES_FLAG,
            "overall_percentile": p["overall_percentile"],
            "band": band_for(p["overall_percentile"]),
            "weakest_part": weakest,
            "weakest_part_score": scores.get(weakest, pd.NA) if scores else pd.NA,
            "missing_stats": p["missing_stats"],
        })
    order = {r: i for i, r in enumerate(s["role"] for s in config.SPOTS)}
    return pd.DataFrame(rows).sort_values(
        ["final_role", "overall_percentile"], key=lambda c: c.map(order) if c.name == "final_role" else c,
        ascending=[True, False],
    )


# ---------- near cutoffs ----------

def near_cutoffs(spot_audit, bands, margins, availability_minutes):
    notes = []
    m, p = config.NEAR_CUTOFF_MINUTES, config.NEAR_CUTOFF_PERCENTILE
    max_starters = max(s["starters"] for s in config.SPOTS)
    for _, row in spot_audit.iterrows():
        if abs(row["united_average"] - row["league_average"]) <= p:
            notes.append(f"{row.spot} starters average {row.united_average:.1f}, league average {row.league_average:.1f}")
        for i in range(1, max_starters + 1):
            name = row[f"starter_{i}_name"]
            if pd.isna(name):
                continue
            mins = row[f"starter_{i}_minutes_2026_27"]
            if abs(mins - availability_minutes) <= m:
                notes.append(f"{row.spot} starter {name}: {mins:.0f} 2026-27 min, availability cutoff {availability_minutes:.0f}")
        if pd.notna(row["backup_name"]):
            pct, mins = row["backup_percentile"], row["backup_spot_minutes"]
            if abs(pct - config.DEPTH_PERCENTILE) <= p:
                notes.append(f"{row.spot} backup {row.backup_name}: {pct:.1f} pctl, depth cutoff {config.DEPTH_PERCENTILE}")
            if abs(mins - config.DEPTH_MINUTES) <= m:
                notes.append(f"{row.spot} backup {row.backup_name}: {mins:.0f} spot min, depth cutoff {config.DEPTH_MINUTES}")

    for spot, label, chosen, nxt in margins:
        gap = chosen["spot_minutes"] - nxt["spot_minutes"]
        if gap <= m:
            notes.append(f"{spot} {label}: {chosen['web_name']} {chosen['spot_minutes']:.0f} min "
                         f"beat {nxt['web_name']} {nxt['spot_minutes']:.0f} min by {gap:.0f}")

    for _, b in bands.iterrows():
        for name, cutoff in config.BANDS[:-1]:
            if pd.notna(b["overall_percentile"]) and abs(b["overall_percentile"] - cutoff) <= p:
                notes.append(f"band {b.web_name}: {b.overall_percentile:.1f} pctl, {name} cutoff {cutoff}")
    return notes


# ---------- main ----------

def main():
    players = percentiles.load_players()
    united = players[players["current_team_code"] == config.UNITED_TEAM_CODE].copy()

    unsided = united[(united["final_role"] == "FB") & united["side"].isna()]
    if not unsided.empty:
        raise ValueError(f"Current United full-backs with no side: {unsided['web_name'].tolist()}")

    united_matches = load_united_matches()
    league_minutes = united_matches["match_id"].nunique() * config.MATCH_MINUTES
    availability_minutes = config.AVAILABILITY_SHARE * league_minutes

    lineup_minutes = validate_lineups(load_lineups(), united, united_matches)

    own_scored = pd.concat([
        percentiles.score_against_pool(
            players[(players["final_role"] == role) & players["player_code"].isin(united["player_code"])],
            percentiles.role_pool(players, role), role,
        )
        for role in config.ROLE_TEMPLATES
    ])
    own_scores = own_scored.set_index("player_code")["overall_percentile"]

    candidates = {
        s["spot"]: spot_candidates(s, united, own_scores, players, lineup_minutes) for s in config.SPOTS
    }
    starters, backups, margins = allocate(candidates)

    table = league_table()
    top_clubs = [int(code) for code in table.index[:config.TOP_CLUBS]]
    spot_audit = build_spot_audit(starters, backups, availability_minutes, league_minutes, build_benchmarks(table))
    spot_audit["top_four_clubs"] = "; ".join(str(code) for code in top_clubs)
    spot_audit["league_median_regulars"] = league_median_regulars()
    bands = build_player_bands(own_scored)
    notes = near_cutoffs(spot_audit, bands, margins, availability_minutes)

    config.SQUAD_AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    spot_audit.to_csv(config.SPOT_AUDIT_FILE, index=False, encoding=config.ROLES_FILE_ENCODING)
    bands.to_csv(config.PLAYER_BANDS_FILE, index=False, encoding=config.ROLES_FILE_ENCODING)

    # ---- printed report ----
    print(f"Current United players: {len(united)} | United league minutes {league_minutes} "
          f"| availability cutoff {availability_minutes:.0f}")

    print("\nSPOT TABLE")
    lines = []
    for s in config.SPOTS:
        for i, (_, p) in enumerate(starters[s["spot"]].iterrows()):
            lines.append({"spot": s["spot"], "slot": f"starter {i + 1}", "player": p["web_name"], "type": p["type"],
                          "spot_min": p["spot_minutes"], "min_26_27": p["minutes_2026_27"],
                          "pctl": round(p["percentile"], 1), "under_900": p["minutes"] < config.UNDER_MINUTES_FLAG})
        b = backups[s["spot"]]
        lines.append({"spot": s["spot"], "slot": "backup", "player": b["web_name"] if b is not None else "(none)",
                      "type": b["type"] if b is not None else "", "spot_min": b["spot_minutes"] if b is not None else pd.NA,
                      "min_26_27": b["minutes_2026_27"] if b is not None else pd.NA,
                      "pctl": round(b["percentile"], 1) if b is not None else pd.NA,
                      "under_900": (b["minutes"] < config.UNDER_MINUTES_FLAG) if b is not None else pd.NA})
    print(pd.DataFrame(lines).to_string(index=False))
    print()
    print(spot_audit[["spot", "quality_gap", "depth_gap", "availability_gap", "natural_fit_gap", "gap_count", "result", "gap_reasons"]].to_string(index=False))

    print("\nQUALITY BENCHMARK")
    print(f"Top {config.TOP_CLUBS} team codes: {top_clubs}")
    print(spot_audit[["spot", "united_average", "league_average", "league_average_clubs", "top_four_average",
                      "quality_gap", "borderline"]].round(1).to_string(index=False))

    print("\nMINUTES AT LB AND ST (lineup file)")
    summary = lineup_minutes.groupby(["spot", "web_name"]).agg(starts=("gameweek", "size"), lineup_minutes=("minutes", "sum")).reset_index()
    for s in LINEUP_SPOTS:
        cand = candidates[s["spot"]].set_index("web_name")
        rows = summary[summary["spot"] == s["spot"]]
        rows = rows.assign(type=rows["web_name"].map(cand["type"]), spot_minutes_used=rows["web_name"].map(cand["spot_minutes"]))
        print(rows.sort_values("lineup_minutes", ascending=False).to_string(index=False))

    print("\nNEAR A CUTOFF")
    print("\n".join(notes) if notes else "none")

    print("\nPLAYER BANDS")
    print(bands[["web_name", "final_role", "side", "minutes_2026_27", "under_900", "overall_percentile", "band",
                 "weakest_part", "weakest_part_score"]].round(1).to_string(index=False))

    print(f"\nSaved {config.SPOT_AUDIT_FILE}\nSaved {config.PLAYER_BANDS_FILE}")


if __name__ == "__main__":
    main()
