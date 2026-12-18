# Stage 3 close

**ACCEPTED** `4a9025a06de47c5f092b572c43da5015414e7576`.

| Item | Git object |
|---|---|
| Accepted repository tree | `942021cf86f5b8cff8c1e44f8bf716a7da1be414` |
| Delivered Stage 3 tree | `3346d37b788bc49563777c4fd57fb7e9533e443b` |
| Frozen Stage 1 tree | `c24a705181879127c734bb65a1bf25f97e51982f` |
| Frozen Stage 2 tree | `d30d525d8cb2ec07390e1123067038b71590800e` |
| Planner pin | `07e467b36f26be992a7dc9b16a4a3ea4cffe941b` |
| Annotation-only correction | `e71f43c0fef8776f109ee400ed20183c1568dc96` |
| Examiner verification merge | `76ba5dcd22703297f1bda0a528090a28abee411d` |

Opened 09:57:51 UTC on December 18, 2026. The policy pin was at 11:17:51 and the exact gate was dispatched at 11:38:42. New work ended at 11:57:51. The running gate exited 0 at 12:07:17, 129 minutes and 26 seconds after opening. Examiner's verdict arrived at 12:07:33, 18 seconds before the fix window ended.

## Checks

| Run | Exact result lines | Pass counts and weighted file rates |
|---|---|---|
| Host suites 1, 2 and 3 | `stage 1: pass`, `stage 2: pass`, `stage 3: pass`, `highest contiguous stage: 3` | 8/8, 12/12 and 6/6. All 1.0. |
| Isolated suites 1 and 3, previous Stage 2 | `stage 1: pass`, `stage 3: pass`, `highest contiguous stage: 1` | 8/8 and 6/6. Both 1.0. |
| Isolated suite 2, previous Stage 1 | `stage 2: pass`, `highest contiguous stage: 0` | 12/12. Rate 1.0. |
| Offline | Prescribed missing `room.json` line and `1 problem(s)` | Expected exit 1. |

- The independent battery passed 12/12 continuing Stage 1 groups, 6/6 Stage 2 groups, 5/5 Stage 3 groups, and 3/3 explicit starting-policy groups. Both legacy migrations kept byte-exact success and refusal replays. Stage 1 history was reconstructed, the Stage 2 history floor survived native transfer, and post-import ancestry survived a hard restart.
- At 180,000 exposures and 50 concurrent requests, both policies returned zero upgrades at 29 slots and 9,000 legal upgrades at 30. Starting and optimized peaks were 0.374 s and 0.349 s at 29 slots and 0.345 s and 0.332 s at 30. Concurrent historical pages peaked at 0.242 s. Native reset/import peaked at 2.278 s, same-container recovery at 0.559 s and first tier-2 readiness at 0.813 s.
- The clean build and documented start passed. The documented unit command passed 44 tests, with five Chromium cases exercised on host instead. All six host browser and asset checks passed. Ruff 0.15.7 lint and formatting and mypy 1.19.1 passed. The literal sample command exercised history and ancestry and the credential scan passed.
- See [Examiner's gate](../verification/s3/gate-4a9025a.md), [tier-2 log](/srv/df/c/band-work/scratch/examiner/s3-tier2-4a9025a.log), [host report](/srv/df/c/band-work/checks/s3-examiner-1/report.json), [isolated suites 1 and 3](/srv/df/c/band-work/checks/s3-examiner-2/report.json) and [isolated suite 2](/srv/df/c/band-work/checks/s3-examiner-3/report.json).

## Fresh paired scores

| Workload | Seed | Starting loss | Optimized loss | Starting score | Optimized score | Peak requests, starting / optimized (s) |
|---|---:|---:|---:|---:|---:|---:|
| Standard default | 1067410159 | 221,047,696 | 71,736,652 | 0.0 | 67.5 | 0.0676 / 0.0716 |
| Standard default | 1520703597 | 234,516,761 | 108,557,051 | 0.0 | 53.7 | 0.1597 / 0.1267 |
| Standard largest | 1038112028 | 705,454,294 | 181,944,430 | 0.0 | 74.2 | 0.1907 / 0.1611 |
| Shared default | 1415696227 | 415,424,469 | 135,100,391 | 0.0 | 67.5 | 0.0699 / 0.0865 |
| Shared default | 1636714191 | 358,964,793 | 58,368,929 | 0.0 | 83.7 | 0.1188 / 0.0654 |
| Shared largest | 399330381 | 1,395,569,408 | 267,893,817 | 0.0 | 80.8 | 0.4911 / 0.1172 |
| Staggered default | 555157810 | 274,061,378 | 51,515,441 | 0.0 | 81.2 | 0.1010 / 0.0812 |
| Staggered default | 1083044990 | 310,136,834 | 72,121,409 | 0.0 | 76.7 | 0.1213 / 0.1461 |
| Staggered largest | 1693946814 | 1,502,911,333 | 284,448,730 | 0.0 | 81.1 | 0.4082 / 0.2758 |

The six default scores averaged 71.72. Profile default means were 60.60 standard, 75.60 shared and 78.95 staggered. The largest scores averaged 78.70. All nine audits passed. The shared largest baseline was nearest to the half-second margin, at 0.4911 s. The pin's producer screen used smaller default quarters. Examiner's independent gate proved the largest workloads on the accepted tree.

## Obligations, findings and carry-forward

- The ledger maps 28 Stage 3 clauses, 15 house rows and all continuing Stage 1 and 2 clauses. Examiner covers them in the obligation map. The Stage 3 tree above is frozen for the next stage. [Obligation ledger](stage-3-ledger.md)
- H3.06 capacity misses in prototypes led to reducing close-scan work, repeated exact dependency walks and snapshot projection. At 30 slots, early peaks were 0.599 s starting and 0.559 s optimized. Another preview's 29/30-slot runs included a 0.713 s starting-policy wave. The ordered requirement and underfill checks, exact replay and 50-way checks passed on the accepted tree. A separate shared-largest simulator run attributed one slow day to simulator garbage collection. The controlled 180-day HTTP repeat matched loss and digest with a 0.126 s peak.
- H3.07 failed on the integrated planner previews and the objective pin because two local caches needed annotations under mypy 1.19.1. Specialist added both types in the pin descendant above. Builder verified compile parity apart from line metadata, then reran pinned tools and corrected-tree runtime checks. Examiner reran the tools on the accepted clone.
- A closed Stage 2 source exceeded the half-second initial plan margin during Stage 3 migration setup at 0.556 s. Import and original byte replay passed. The source remained frozen and subsequent transfers passed the timing gate.
- Stage 1 and Stage 2 fault comparisons are complete, with independent counts of 4/4 each and supplied counts of 0/4 and 1/4. Examiner launched four Stage 3 post-acceptance comparisons in disposable copies. Their results remain pending at close. There are no open Stage 3 product findings or contested verdicts. [Objective rounds](stage-3-objective.md)

## Post-acceptance fault comparison

Examiner launched the four disposable-copy runs at 12:07:47 UTC and the comparison finished at 12:09 UTC with exit 0. The independent checks detected all four mutations. The supplied suites detected one, a change that stopped following dependency ancestry beyond the top-level package. Suite 3 fell from 6/6 to 4/6 on that copy. The accepted service tree stayed frozen. The evidence was merged at `a178e89eb522b1b3aad60ae83aafbc446f3bf9f7`. [Fault evidence](../verification/s3/gate-4a9025a.md#post-acceptance-faults)
