# Scouting Philosophy

These are my decisions for every report in this series. I wrote them before looking at any rankings, so the results can't bend my rules.

## Time window
I use every Premier League match from 1 January 2026 onward. That covers the second half of 2025-26 and all of 2026-27 so far.

Why. A full two seasons includes form from August 2025, which says little about a player today. Starting in January gives up to about 35 matches per player, which is enough to trust, while still reflecting current form, current roles and current managers.

What I give up. Players who were injured in early 2026 will have small samples, and a hot or cold spell counts for more.

## Minimum minutes
A player needs at least 900 minutes in my window to be ranked. That is about 10 full matches.

Why. Below that, one great or terrible match can swing a per 90 number too much.

## Roles
How I assign roles. Goalkeepers and forwards keep their FPL label. A model splits defenders into CB and FB, and midfielders into DM/CM and AM/W, using stats that show where a player operates and not how good he is. It learns from players with 900 or more minutes. United players below 900 minutes get a role too, because I need to judge the backups, but they are not part of the ranking pool. My hand check always overrides the model.

## Role definitions

### Full-back (FB)
**The job.** A United full-back has to stop wingers one on one, win the ball back quickly, and give the team width in attack.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Stop wingers one on one | tackles_total, ground_duels_won_percent, dribbled_past (lower is better) | A full-back is a defender first, so winning duels and making tackles comes first. |
| Win the ball back | interceptions, recoveries | Shows anticipation and reading of the game. |
| Give width in attack | accurate_crosses, chances_created, touches_opposition_box, final_third_passes | A modern full-back has to push forward, not just defend. |

Tackles. I use total tackles because the source has no true tackles won number for 2026-27. Its tackles_won column holds total tackles that season.

Adjustments. tackles_total, interceptions, recoveries and dribbled_past are adjusted for possession in every match. I multiply each count by 50 and divide by the opponent's possession, so a player isn't rewarded just because his team had less of the ball.

Percentages. ground_duels_won_percent is total ground duels won divided by total attempted across the window, not averaged match by match. When a player won no ground duels, I work out his attempts from his total duels minus his aerial duels. If he won no aerial duels either, I count all his lost duels as ground duels.

Missing data. If a stat wasn't recorded in a match, I leave that match's minutes out of the per 90 for that stat.

### Centre-back (CB)
(my version goes here)

### Defensive and central midfield (DM/CM)
(my version goes here)

### Attacking midfield and wide (AM/W)
(my version goes here)

### Striker (ST)
(my version goes here)

### Goalkeeper (GK)
(my version goes here)

## What counts as a weak spot
A role is a weak spot if United's most-used player there ranks below the 40th percentile for his role, or if the backup ranks below the 25th percentile or has played under 300 minutes.

Why. (my reasoning goes here)
