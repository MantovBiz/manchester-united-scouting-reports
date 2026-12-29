# Scouting Philosophy

These are my decisions for every report in this series. I wrote the first version before looking at any role rankings. When I changed a rule after seeing results, I say so and explain why. I tested a few single stats along the way to check they were fair.

## Time window
I use every Premier League match from 1 January 2026 onward. That covers the second half of 2025-26 and all of 2026-27 so far.

Why. A full two seasons includes form from August 2025, which says little about a player today. Starting in January gives up to about 35 matches per player, which is enough to trust, while still reflecting current form, current roles and current managers.

What I give up. Players who were injured in early 2026 will have small samples, and a hot or cold spell counts for more.

## Minimum minutes
A player needs at least 900 minutes in my window to be ranked. That is about 10 full matches.

Why. Below that, one great or terrible match can swing a per 90 number too much.

## Roles
GK, CB, FB, DM/CM, AM/W, ST. I confirm the role by hand for every United player and anyone who reaches a shortlist.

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
**The job.** A United centre-back has to win his duels, read danger early and play out from the back.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Win duels | duels_won_percent, aerial_duels_won, dribbled_past (lower is better) | Strong physical presence, especially in the air. |
| Read danger | tackles_total, interceptions, recoveries | Shows awareness and anticipation. |
| Play out | accurate_passes, accurate_passes_percent | Has to be comfortable on the ball and be consistent. |

### Defensive and central midfield (DM/CM)
**The job.** A United central midfielder has to win the ball back, win his battles, use the ball well and create chances.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Win the ball back | tackles_total, interceptions, recoveries | Needs to be in front of the back line and clean up. |
| Win his battles | duels_won_percent, aerial_duels_won, dribbled_past (lower is better) | Needs to be able to win duels and defend. |
| Use the ball | accurate_passes, accurate_passes_percent, final_third_passes, final_third_pass_share | Winning the ball only helps if he keeps it and moves it forward. |
| Create chances | chances_created | A midfielder should also set up chances, not just win the ball and pass it on. |

**What the midfield scores miss.** My data has no carries, and dribbles are missing for 2026-27. A midfielder like Kobbie Mainoo, who moves the ball forward by carrying it, gets less credit than one who does it by passing. Creating chances rests on a single stat, so that stat counts more than any other in the midfield score.

### Attacking midfield and wide (AM/W)
**The job.** A United attacker has to create chances and be a goal threat himself.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Create chances | chances_created, xa, accurate_crosses | Creating chances is why you are on the field. |
| Threaten the goal | xg, total_shots, touches_opposition_box | Can you create and finish? |
| Work off the ball | recoveries, duels_won_percent | Pressing is a team game. Can you do the dirty work? |

### Striker (ST)
**The job.** A United striker has to get into scoring positions, finish and bring others into play.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Get chances | xg, touches_opposition_box, total_shots | Are you getting into scoring positions? |
| Finish | goals, xgot | Are you finishing your dinner? |
| Link play | chances_created, aerial_duels_won | Are you creating value for others? |

### Goalkeeper (GK)
**The job.** A United goalkeeper has to stop shots, control his box and start attacks.

| Part of the job | Stats I use | Why |
| --- | --- | --- |
| Stop shots | goals_prevented | Compares goals conceded with the quality of shots faced. |
| Control his box | high_claim | Strong presence. |
| Start attacks | gk_accurate_passes | The first pass sets up the build-up. |

### Rules for every role
Shared rules. The tackles and missing data rules in the full-back section apply to every role.

Adjustments. The possession adjustment applies to tackles_total, interceptions, recoveries, dribbled_past and aerial_duels_won in every role except striker, where aerial_duels_won stays raw.

Duels. duels_won_percent is total duels won divided by total duels won plus total duels lost across the window.

Passing. For centre-backs, accurate_passes is adjusted in every match by multiplying by 50 and dividing by his own team's possession. accurate_passes_percent is total accurate passes divided by total attempted. Attempts are worked out from the match percentages.

Forward passing. My data has no progressive or line-breaking passes. For midfielders I use passes into the final third as the closest stand-in. final_third_pass_share is total final third passes divided by total accurate passes, using only matches where both were recorded.

Scoring. Each part of the job is the average of its stat percentiles. The overall score is the average of the parts, so every part counts the same. The one exception is AM/W, where creating chances and threatening the goal count for 40 percent each and working off the ball counts for 20 percent, because attackers are on the field to attack.

I changed the AM/W weights and added pass completion for midfielders after seeing the first results. The old rules didn't match how I described those jobs. The left-back finding is the same under both versions.

I added creating chances to the DM/CM role after seeing the first results. The top four's midfields scored below the league average, and my definition ignored creativity. No spot's rating changed.

## What counts as a weak spot
A spot is weak if its starters aren't good enough, its backup can't be trusted, its starters miss too many matches, or a starter's main role is a different spot. The exact cutoffs are below.

Only players still listed at United count. Left-back and right-back are judged as separate spots. Centre-back and DM/CM have two starters each and AM/W has three.

The percentile is a player's overall score compared with the ranking pool for his role. United players under 900 minutes are compared with that pool but are not part of it. If a stat was never recorded for a player, I average the other stats in that part and flag him.

Each player can only start in one spot, and a starter can't be the backup somewhere else, because he can't play both at once. A backup can cover more than one spot. I pick the striker first, using who has actually played there, and fill AM/W last from who is left.

Minutes decide who starts and who is the backup. A player in his own role gets all his 2026-27 minutes. A player covering another role only gets his minutes in that spot. His score still uses all his matches in my window, compared with the pool for the spot he is covering.

A spot has up to four gaps. Quality means the average score of United's starters is below the league average for that spot. Depth means the backup is below the 25th percentile, under 300 minutes, or doesn't exist. Availability means any starter has played less than 60 percent of United's league minutes. Natural fit means any starter's confirmed main role is different from that spot. For full-backs, left and right count as different spots. One gap makes it a weak spot. Two or more make it a priority.

My original rule only had the quality and depth cutoffs. I added the rest after seeing the first rankings, because the lineups showed players covering more than one spot. The availability rule was already in my build guide.

I also added the natural fit rule after seeing the first results. The audit had missed that United's usual striker is an attacking midfielder. The rule moved striker from OK to a weak spot and changed no other rating.

I changed the quality rule after seeing the results too. My first version was a fixed cutoff of the 40th percentile for any starter. It passed a striker who scores below the league average. The new rule moved striker from a weak spot to a priority and changed no other rating.

**How I work out the league average.** For every club I take the most-used players in each role by 2026-27 minutes and average their overall percentiles. That is one goalkeeper, two centre-backs, two full-backs, two DM/CM, three AM/W and one striker. Only players in the ranking pool count. The league average is the mean of the other 19 clubs. I also show a top four average, from the top four clubs in the table on 6 December 2026, but it doesn't affect any rating. Left-back and right-back both use the full-back average.

**Three decisions behind it.**
- If a club has too few ranked players in a role, I average the ones it has. If it has none, I skip it. That leaves Coventry out at striker.
- If a player changed clubs this season, all his 2026-27 minutes count for his current club.
- A number is near a cutoff if it is within 2 points or 10 minutes. I only call a spot borderline if crossing that cutoff would change its rating.

**What to keep in mind.** Striker's two gaps partly share a cause. Cunha scores low there partly because he isn't a natural striker. The roles of players at other clubs mostly come from the model, so the averages are less certain than United's own scores.

Why. Manchester United is a club with history and big aspirations. They only want the best players to help them compete in the best competitions, like the Premier League, Champions League, FA Cup and Carabao Cup. A backup has to provide healthy competition to the starters so the players don't get complacent. Having better players will help with squad depth and playing in all the competitions.