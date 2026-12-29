# Manchester United Scouting Reports

I use public Premier League data to find Manchester United's weakest spots and the players who could fix them.

*Independent fan project. Not affiliated with Manchester United.*

## What I found
![Pitch map of United's squad with left-back and striker marked as Priorities](reports/00-squad-audit/charts/squad_audit_pitch_map_1600x1000.png)

United have two Priorities, left-back and striker. Both start a player who scores below the league average. Luke Shaw had played 605 of 1,260 league minutes by 6 December 2026. Ian Maatsen of Aston Villa is my pick for left-back. A striker search is next.

## The files
| File | Question | Answer |
| --- | --- | --- |
| [File 00. The squad audit](reports/00-squad-audit/README.md) | Where do United need help most? | Left-back and striker |
| [File 01. The left-back search](reports/01-left-back/README.md) | Who should United sign at left-back? | Ian Maatsen is my best fit |

## How it works
1. Download the match data.
2. Clean it and keep every match from 1 January 2026.
3. Give each player a role.
4. Score each player against others in the same role.
5. Find United's weak spots and rank the players who could fix them.

My role definitions, rules and cutoffs are in my [scouting philosophy](SCOUTING_PHILOSOPHY.md).

## Who did what
I chose the time window, the stats, the weights, the cutoffs and the shortlist. When the audit missed that United's usual striker is an attacking midfielder, I added a rule to catch it.

I directed Claude Code to write the code from my instructions, then reviewed and tested the results.

## Run it yourself
You need Git and Python. I tested this on Windows with Python 3.14.

Set it up first. On Windows, use Command Prompt, because PowerShell can block the fourth line.

```
git clone https://github.com/MantovBiz/manchester-united-scouting-reports
cd manchester-united-scouting-reports
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

On Mac or Linux, use `source .venv/bin/activate` for the fourth line. I haven't tested it there.

Then run these in order.

```
python -m core.fetch_data
python -m core.build_dataset
python -m core.build_seasons
python -m core.roles
python -m core.percentiles
python reports/00-squad-audit/audit.py
python reports/00-squad-audit/charts.py
python reports/01-left-back/search.py
python reports/01-left-back/charts.py
```

## Data and limits
- All match data comes from [FPL-Core-Insights](https://github.com/olbauday/FPL-Core-Insights). Thank you to its author.
- The download is fixed to one version of the data, so you should get the same results as me.
- I only use Premier League matches, up to 6 December 2026.
