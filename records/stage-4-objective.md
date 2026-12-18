# Stage 4 objective record

Stage 4 opened 2026-12-18 12:08:54 UTC. The two-thirds cutoff was 13:48:54, 100 minutes into the 150-minute timebox. Specialist pinned `becd3471c787b863a7bd564808194b134ee4d8ab` at 13:49:07. Stage 4 tree `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899` includes the independently checked service projection and late-scan corrections. The selected policy changes how the optimizer ranks dependency support releases at equal projected risk. It retains the exact selectable starting policy, excludes accepted-on-day exposures from that policy and checks simultaneous requirements, canonical slots and residual fill.

## Paired screens

Eleven preregistered rounds covered 132 paired case sets and 636 screened quarters. Every round used two fresh defaults and one largest pair per profile across standard, shared, staggered and interrupted. The interrupted largest uses the shared bundle sizing. Promotion required legal plans and exact residual fill, confirmed served output and timing, no loss above the starting policy, more than half the matched pairs improved and lower total loss.

| Round | Starting loss | Control loss | Retained or selected loss | Wins against control | Outcome |
|---|---:|---:|---:|---:|---|
| 1 | 8,941,493,610 | 2,654,885,982 | 2,654,885,982 | — | Stage 3 adaptation confirmed |
| 2 | 7,397,866,440 | 2,268,817,903 | 2,268,817,903 | — | Incumbent retained |
| 3 | 8,283,429,387 | 2,546,114,222 | 2,530,858,827 | 7/12 | Delay pricing |
| 4 | 9,087,259,993 | 2,750,210,236 | 2,750,210,236 | — | Incumbent retained |
| 5 | 8,312,186,564 | 2,336,892,701 | 2,311,992,469 | 9/12 | Support target risk |
| 6 | 8,274,029,807 | 2,583,769,410 | 2,583,769,410 | — | Incumbent retained |
| 7 | 8,440,651,984 | 2,822,970,054 | 2,822,970,054 | — | Incumbent retained |
| 8 | 7,009,006,678 | 2,036,079,832 | 2,036,079,832 | — | Incumbent retained |
| 9 | 8,423,106,823 | 2,522,862,714 | 2,522,862,714 | — | Incumbent retained |
| 10 | 8,120,598,974 | 2,506,535,274 | 2,506,535,274 | — | Incumbent retained |
| 11 | 7,882,611,178 | 2,336,642,587 | 2,291,288,862 | 8/12 | Newer support tie-break |

The Stage 3 adaptation uses current advisory amendments, reported installations and acceptance status. Round 3 priced risk through the next feasible repair. Round 5 credited dependency support upgrades for exposures they closed. Round 11 selected the newer support release when projected risk ties. It reduced loss by 45,353,725 versus the previous policy and beat the starting policy in all 12 pairs. Paid shared repairs also cleared the paired screen, saving 11,991,438 with nine wins. Both finalists passed served samples. The newer-support tie-break had the lower total loss.

| Final screen profile | Prior default mean / largest | Paid shared repairs | Pinned default mean / largest |
|---|---:|---:|---:|
| Standard | 51.75 / 71.50 | 52.55 / 71.80 | 53.60 / 71.10 |
| Shared | 64.65 / 78.80 | 64.75 / 78.40 | 65.45 / 79.20 |
| Staggered | 67.70 / 64.80 | 67.55 / 65.50 | 67.40 / 65.90 |
| Interrupted | 66.95 / 76.70 | 67.00 / 76.70 | 67.45 / 77.40 |

| Pinned residual loss cause | Weight |
|---|---:|
| Outside window | 1,416,624,698 |
| Requirements, slot or target | 664,338,352 |
| No released unyanked fix | 113,771,439 |
| Exploitation not yet reported | 38,503,863 |
| Upgrade not carried out | 17,988,956 |
| New from upgrade | 17,861,460 |
| Reported inventory differs | 11,662,778 |
| Frozen | 10,537,316 |

The largest reductions against the prior policy were 23,389,490 outside maintenance windows, 13,408,279 in requirements, slots or targets, and 6,264,162 in exploitation before its report. Round 9's freeze extension tied all 12 pairs. The generated cases did not contain a second known freeze beyond the forecast schedule. Per-candidate loss and regression diagnoses are in the round summaries under `/srv/df/c/band-work/scratch/specialist/`.

## Exact pin checks

- The exact source reproduced all 12 screened plan digests and losses over 1,440 plan days, with a 0.158 s chooser peak. Each finalist matched 96 served plan days across the four profiles. Peaks were 0.111 s for the pin and 0.129 s for paid shared repairs. The exact source, served and capacity checks finished before the cutoff.
- The capped native fixture used 180,000 exposures and 50 concurrent requests. Both policies returned 0 upgrades at 29 slots and 9,000 legal upgrades at 30. The reference digests and all three plan bodies per policy survived restart and native import byte for byte. Peaks were 0.239382 s starting and 0.255154 s optimized.
- The clean image built and passed the container suite. All 61 host unit and browser tests, Ruff and mypy across 15 source files passed. The literal sample showed 240 exposures, both day 2 knowledge views, and acceptance through day 20.
- Evidence includes `/srv/df/c/band-work/scratch/specialist/s4-round11-summary.txt`, `s4-final-exact-quarter-01-summary.txt`, `s4-finalists-http-01.log`, `s4-final-capacity-01.log` and `s4-quality-final-candidate-01.log`. Examiner drew the fresh acceptance inputs at 13:49:37 UTC, after the pin. Independent scores and the exact integrated verdict belong to the final gate.
