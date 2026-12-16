# Exposure Stage 1 policy selection

The objective is total quarter loss after each day's plan, scored with `held.quarter_score` against the Stage 1 starting policy on the same quarter. The starting policy ranks individual fixable exposures by current weight and chooses the oldest release that fixes the chosen exposure. The selected policy compares a release's combined effect across all affected advisories on each deployment-package pair.

Each round used the supplied World to check plan legality and measure loss through the isolated planner adapter. All three round commands exited 0. The peak times below are component times. The fresh-clone gate has a separate HTTP audit and timing requirement.

| Round | Candidate | Loss wins | Prior score total | Candidate score total | Peak planner time | Decision |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 1 | Net daily risk reduction, preferring newer releases at equal risk | 4/4 | 0.0 | 203.8 | 10.374 ms | Promote |
| 2 | Round 1 plus preventive upgrades with unchanged known advisory coverage in spare slots | 2/4 | 205.5 | 205.4 | 14.321 ms | Retain Round 1 |
| 3 | Net risk reduction summed to the next deployment maintenance window | 0/4 | 219.9 | 194.5 | 11.285 ms | Retain Round 1 and stop |

The two successive rounds with a gain below 2 points triggered the early stop rule at 11:23 UTC. The Lead directed pinning Round 1 before the scheduled 11:56:53 UTC pin. The selected candidate must still pass integration checks and the close gate.

## Paired runs

| Round | Size | Seed | Starting loss | Prior winner loss | Candidate loss | Prior score | Candidate score |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Default | 106713689 | 64605527 | 64605527 | 38687932 | 0.0 | 40.1 |
| 1 | Default | 290510141 | 73095067 | 73095067 | 34949560 | 0.0 | 52.2 |
| 1 | Maximum | 792434269 | 294307151 | 294307151 | 116309635 | 0.0 | 60.5 |
| 1 | Maximum | 880963147 | 219807858 | 219807858 | 107711619 | 0.0 | 51.0 |
| 2 | Default | 186674543 | 76291181 | 41487556 | 41511032 | 45.6 | 45.6 |
| 2 | Default | 280773739 | 64071925 | 31403808 | 31500178 | 51.0 | 50.8 |
| 2 | Maximum | 718738043 | 291715717 | 125546994 | 125151536 | 57.0 | 57.1 |
| 2 | Maximum | 968106971 | 291387338 | 140280449 | 140225242 | 51.9 | 51.9 |
| 3 | Default | 161858933 | 71588859 | 38296969 | 40934276 | 46.5 | 42.8 |
| 3 | Default | 362873411 | 65332869 | 31657993 | 36485903 | 51.5 | 44.2 |
| 3 | Maximum | 625095697 | 306936889 | 133979320 | 158422123 | 56.3 | 48.4 |
| 3 | Maximum | 819260941 | 300693638 | 103484936 | 122845944 | 65.6 | 59.1 |

Specialist evidence is in `/srv/df/b/band-work/scratch/specialist/round1.log`, `round2.log` and `round3.log` with their corresponding `.status` files. Each alternative was registered in the room before its round.
