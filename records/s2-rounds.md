# Exposure Stage 2 policy selection

The objective is the scored reduction in post-plan exposure weight across the quarter. Each plain upgrade consumes a slot. A shared slot can change multiple deployments at the same nonplain package and release. The starting policy selects the oldest affordable closure for each ranked exposure. The Stage 2 adaptation ranks the total daily relief of the best per-installation targets after grouping releases by ecosystem, package and version.

All rounds ran the supplied World legality and loss calculation through the planner adapter with the Builder's canonical comparator. Each command exited 0. The paired scores are development evidence. The independent gate uses fresh seeds through HTTP.

| Round | Candidate | Loss wins | Prior score total | Candidate score total | Mean gain per quarter | Peak planner time | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Group the Stage 1 net-risk choices by eligible released target | 4/4 | 0.0 | 225.7 | 56.425 | 15.243 ms | Promote |
| 2 | Consolidate up to eight candidate targets per package on days when the groups outnumber the slots | 0/4 | 230.4 | 230.4 | 0 | 14.842 ms | Retain Round 1 |
| 3 | Add nonplain preventive bundles and free joins with unchanged known advisory coverage | 4/4 | 251.5 | 253.8 | 0.575 | 15.677 ms | Promote and pin |

The stop threshold uses mean gain per paired quarter so it remains on the scoring scale of one quarter. Rounds 2 and 3 both gained less than 2 points by that measure. Lead directed the Round 3 pin at 12:04 UTC, ahead of the planned 12:48:09 UTC pin. The integration must invoke the selected policy with nonzero slots even on a day with no open exposures, while preserving release and deployment eligibility filters.

## Paired runs

| Round | Size | Seed | Starting loss | Prior winner loss | Candidate loss | Prior score | Candidate score |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Default | 106249723 | 31811867 | 31811867 | 16850729 | 0.0 | 47.0 |
| 1 | Default | 272351199 | 45419196 | 45419196 | 22997451 | 0.0 | 49.4 |
| 1 | Maximum | 634872023 | 142734363 | 142734363 | 52420615 | 0.0 | 63.3 |
| 1 | Maximum | 912653449 | 246264819 | 246264819 | 83839924 | 0.0 | 66.0 |
| 2 | Default | 156028313 | 48151819 | 22856614 | 22856614 | 52.5 | 52.5 |
| 2 | Default | 294375061 | 58374451 | 24999615 | 24999615 | 57.2 | 57.2 |
| 2 | Maximum | 722931773 | 192540025 | 82255019 | 82255019 | 57.3 | 57.3 |
| 2 | Maximum | 887149651 | 208655148 | 76264316 | 76264316 | 63.4 | 63.4 |
| 3 | Default | 149276593 | 40094301 | 22717151 | 22501040 | 43.3 | 43.9 |
| 3 | Default | 315242007 | 67498193 | 20679362 | 20032870 | 69.4 | 70.3 |
| 3 | Maximum | 696044037 | 167905040 | 58444481 | 57226742 | 65.2 | 65.9 |
| 3 | Maximum | 828775813 | 181180309 | 47882354 | 47714018 | 73.6 | 73.7 |

Specialist results and exit statuses are under `/srv/df/b/band-work/scratch/specialist/` in the named `s2round1`, `s2round2`, and `s2round3` log and status files. Each candidate was registered before measurement.
