# How to work on this project

This is Manny's portfolio project. Manny makes every analytical decision. Claude writes code from his specs and explains it so he can defend every line in an interview.

## Rules
- Work on one step at a time. Never build ahead of the step Manny asks for.
- Before writing code, say in a few bullets what you plan to do and wait for Manny to say go.
- After writing code, explain each part in plain language and list every assumption you made.
- Never make analytical choices on your own. That means time windows, stats, weights, thresholds and role definitions. If one is needed and not in SCOUTING_PHILOSOPHY.md, stop and ask.
- Keep shared code in core/ and report-specific code in reports/<report-name>/.
- Put settings like dates, paths and thresholds in a config file, never hardcoded inside functions.
- Never open or read the AI version of this project (united-left-back-report or its zip).
- Do not commit. Manny reviews and commits himself.

## Project context
- Goal is a series of Manchester United scouting reports. File 00 audits the squad for weak spots, later files scout replacements.
- Data is Premier League match stats from github.com/olbauday/FPL-Core-Insights, using only data/<season>/By Tournament/Premier League/GW*/ for 2025-2026 and 2026-2027. Pinned to commit f20328972b75f72d8e1e3e44b93bad56d826d514 while building.
- Files used per gameweek are playermatchstats.csv, players.csv, matches.csv and teams.csv. Join on player_id and match_id. Team codes are stable across seasons, team ids are not.

## Writing style for anything Manny will publish
- No em dashes.
- Avoid semicolons and colons in prose.
