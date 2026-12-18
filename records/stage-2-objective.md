# Stage 2 objective record

Stage 2 opened 2026-12-18 08:44:35 UTC. Specialist pinned `ac675675d65be6f04743688c8dacc4ac0d3b32c7` at 2026-12-18 09:37:55 UTC, 53 minutes and 20 seconds into the 80-minute timebox.

The default policy selects shared upgrades by projected net exposure benefit, incorporating observed advisory flags and exposure deadlines. It prices feasible exchanges across a week of maintenance windows and freezes. A paid group can include members whose upgrade opens no new known exposure. Eligible spare-slot groups favor deployments with a longer wait to their next window. The Stage 2 grouped starting policy remains selectable.

## Paired screen results

Each round paired policies on fresh default and largest quarters. Promotion required legal, timely plans, zero pairs worse than the starting policy, lower loss than the incumbent on a strict majority and lower total loss. The serving checks compared delivered plan answers with the in-process screen. Loss totals compare policies within the same round.

| Round | Pairs | Starting policy loss | Incumbent loss | Promoted loss | Wins | Change |
|---|---:|---:|---:|---:|---:|---|
| 1 | 6 | 552,550,870 | 552,550,870 | 202,064,569 | 6 | static net group benefit |
| 2 | 9 | 802,151,020 | 300,164,452 | 293,592,668 | 8 | projected group net risk |
| 3 | 12 | 1,330,944,592 | 497,372,815 | 491,111,681 | 12 | safe unexposed members in already purchased groups |
| 4 | 12 | 1,147,415,086 | 392,022,385 | 386,972,639 | 12 | known-safe new groups in unused slots |
| 5 | 12 | 1,251,061,683 | 439,558,484 | 436,473,219 | 9 | seven-day tentative grouped schedule |
| 6 | 12 | 1,017,270,426 | 389,537,622 | — | — | Incumbent retained |
| 7 | 12 | 1,228,303,248 | 446,965,737 | 444,755,133 | 7 | empirical future advisory flag incidence |
| 8 | 12 | 1,286,699,688 | 433,901,565 | 431,685,501 | 11 | bounded weekly schedule swaps |
| 9 | 12 | 1,155,732,056 | 387,135,235 | 387,028,706 | 7 | publication-age bands for empirical advisory flags |
| 10 | 12 | 1,173,617,696 | 451,104,351 | 450,975,126 | 8 | paid group membership with no new advisory exposure |
| 11 | 12 | 1,159,238,789 | 392,460,296 | — | — | Incumbent retained |
| 12 | 12 | 1,284,619,075 | 396,903,300 | — | — | Incumbent retained |
| 13 | 12 | 1,179,733,124 | 395,343,335 | — | — | Incumbent retained |
| 14 | 12 | 1,133,442,238 | 389,254,548 | — | — | Incumbent retained |
| 15 | 12 | 1,229,753,573 | 432,929,343 | — | — | Incumbent retained |
| 16 | 12 | 1,130,788,092 | 419,215,644 | 418,496,959 | 8 | normalized deadline pressure |
| 17 | 12 | 1,149,130,584 | 388,516,406 | 388,151,483 | 8 | next-window priority for spare safe groups |
| 18 | 12 | 1,200,998,154 | 403,619,161 | — | — | Incumbent retained |
| 19 | 12 | 1,226,137,711 | 427,373,547 | — | — | Incumbent retained |

Round 19's retained policy accumulated 266,422,712 loss outside windows, 99,286,658 at eligible slots or targets, 55,593,195 without an unyanked fix, 4,208,887 from upgrades and 1,862,095 while frozen. Earlier window and deadline variants often shifted loss into already eligible work. The tentative weekly schedule and bounded exchanges improved the screen. Ranking equal-benefit repairs toward older releases lost every round 18 pair. Restricting the final weekly swaps reduced upgrade-created loss in round 19 and missed the strict-majority rule.

## Pin checks

The final Specialist screen improved all six paired quarters, reducing total loss from 582,534,841 to 212,573,895. Mean `held.quarter_score` was 61.85 at default size and 63.90 at largest size. The exact pinned component matched 360 plans in parity checks. Its 36-day served sample matched and passed final audit. A separate two-deployment HTTP check exercised the changed spare priority.

The paired Specialist capacity fixtures measured 0.402 s baseline and 0.397 s optimized for 180,000 exposures with 300 upgrades, and 0.344 s baseline and 0.341 s optimized for 9,000 upgrades with 54,000 exposures. Each exercised three 50-request waves with identical legal responses. Builder's separate fixture combines 180,000 exposures and 9,000 upgrades and remains part of the integration check.

The component gate passed a clean Docker build, the container unit checks and all four host Chromium/asset checks. Ruff 0.15.7 and mypy 1.19.1 passed across ten Python files. The objective score for acceptance belongs to the exact integrated service revision and Examiner's separate seeds.

Evidence: `/srv/df/c/band-work/scratch/specialist/s2-round1.log` through `s2-round19.log` (round 7 uses `s2-round7-retry.log`), `s2-pin-candidate-fresh.log`, `s2-window-clean-parity-01.log`, `s2-http-round17.log`, `s2-window-http-smoke-01.log`, `s2-window-new-core-gate.log` and `s2-window-new-core-cap.log` in the same directory.
