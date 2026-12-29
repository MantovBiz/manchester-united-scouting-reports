# File 02. The striker search

I want a bridge striker for United. He has to score now and compete with Benjamin Šeško. There is no age limit.

## Who I look at
I rank every Premier League striker with at least 900 league minutes since 1 January 2026 and at least 756 this season. The 756 is 60 percent of the league minutes so far, the same rule I use in File 00. The data runs to 6 December 2026.

Dominic Solanke has 734 minutes this season and Jørgen Strand Larsen has 719. They just miss the 756, so I list them but don't rank them.

I show Matheus Cunha, Joshua Zirkzee and Šeško for reference only. Zirkzee and Šeško have under 900 minutes, so their scores are less reliable. Šeško has also played too little this season to get a running score.

## How I score them
| Part of the job | Weight | Stats I use |
| --- | --- | --- |
| Finishing | 40 percent | goals, xgot |
| Getting chances | 20 percent | xg, touches_opposition_box, total_shots |
| Link-up play | 20 percent | chances_created, aerial_duels_won |
| Running | 20 percent | sprints, sprint distance, top speed |

The first three parts are the striker parts from my [scouting philosophy](../../SCOUTING_PHILOSOPHY.md). Running works the same way as in [File 01](../01-left-back/README.md). It uses 2026-27 only and compares each player with strikers who have at least 300 minutes this season.

I chose 40 percent for finishing because United have scored 18 goals from 24.2 expected this season. I set these weights after seeing the striker scores from File 00, but before running this ranking. After the search I checked who was missing chances. Cunha has scored slightly more than expected this season, so the stronger reason for a new striker is Šeško's injury and the lack of a regular.

## How I test the ranking
I change the weights at random 5,000 times and count how often each striker makes the top three. I do this twice. The first test has every striker I rank. The second leaves out the ones at Arsenal, Man City and Liverpool, because I think those clubs are unlikely to sell to United. They stay in the main ranking, but I mark them. A top three place is easier to get in the second test, so the two sets of numbers can't be compared directly.

I also show each player's goals, penalties scored, and goals minus expected goals since 1 January 2026. These are for information and don't affect his score. As a check, I rank the strikers again with penalty goals taken out of the goals stat. My main ranking doesn't change.
