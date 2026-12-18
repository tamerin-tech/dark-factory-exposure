# Stage 3 candidate verification

Candidate `4a9025a06de47c5f092b572c43da5015414e7576`, repository tree `942021cf86f5b8cff8c1e44f8bf716a7da1be414` and Stage 3 tree `3346d37b788bc49563777c4fd57fb7e9533e443b`. The exact clone contains pin `07e467b36f26be992a7dc9b16a4a3ea4cffe941b`. The annotation correction is in its ancestry. Frozen Stage 1 and 2 trees remain `c24a705181879127c734bb65a1bf25f97e51982f` and `d30d525d8cb2ec07390e1123067038b71590800e`. The protected root paths match their earlier accepted revisions.

**Verdict ACCEPTED.** The already-running gate exited 0 by 12:07:22 UTC, inside the close window.

Independent service checks used separate detached clones in `/srv/df/c/band-work/scratch/examiner/s3-tier1-4a9025a` and `/srv/df/c/band-work/scratch/examiner/s3-tier2-4a9025a`. The Stage 3 API and browser probes were committed at `85b452a7f3392d5f511892cb78832c6de0319597` before opening any Stage 3 implementation. Verification commit `5561344f204a97bfda5674198a15e09ab7f2d540` adds the two-policy 29/30-slot capacity check requested in the close handoff.

## Supplied checkers

| Run | Result lines | Passing checks | Weighted file rate |
|---|---|---:|---:|
| Host suites 1, 2 and 3, previous Stage 2 | `stage 1: pass`, `stage 2: pass`, `stage 3: pass`, `highest contiguous stage: 3` | 8/8, 12/12, 6/6 | 1.0, 1.0, 1.0 |
| Isolated suites 1 and 3, previous Stage 2 | `stage 1: pass`, `stage 3: pass`, `highest contiguous stage: 1` | 8/8, 6/6 | 1.0, 1.0 |
| Isolated suite 2, previous Stage 1 | `stage 2: pass`, `highest contiguous stage: 0` | 12/12 | 1.0 |

Each isolated suite reported a single file and passed every test in it. [Host report](/srv/df/c/band-work/checks/s3-examiner-1/report.json) · [Isolated suites 1 and 3](/srv/df/c/band-work/checks/s3-examiner-2/report.json) · [Isolated suite 2](/srv/df/c/band-work/checks/s3-examiner-3/report.json)

The offline check exited 1 with the two prescribed lines.

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Packaging and browser

The no-cache Docker build and the documented build and start commands passed. The literal sample command opened its demo with a generated credential, showed dependency ancestry, and navigated to a historical day and back. The credential was handled in memory and the container logs contained no authorization header or submitted value. The documented unit command passed 44 tests and skipped five host Chromium cases. The six host browser and asset checks passed. Ruff 0.15.7 format/lint and mypy 1.19.1 passed on the exact clone.

Tier 1 passed the continuing API smoke groups, ancestry and historical reads, exact dependency-plan examples, both earlier formats' migration, the Stage 3 selectable starting policy and both dashboard flows at 390×844, 768×1024 and 1440×900, including desktop dark mode and reduced motion. The desktop history view displays the requested day, `Via app, worker` and the remaining days relative to the historical snapshot. Keyboard focus is visible on mobile and desktop. Invalid-date handling retains the prior snapshot and provides a clear path to retry or return to current data. The delayed historical request preserves the visible loading indicator and prior snapshot, and its response is discarded after a newer selection.

[Tier 1 log](/srv/df/c/band-work/scratch/examiner/s3-tier1-4a9025a.log) · [Tier 2 log](/srv/df/c/band-work/scratch/examiner/s3-tier2-4a9025a.log) · [Mobile history](/srv/df/c/band-work/scratch/examiner/s3-tier1-screens-4a9025a/historical-dashboard/390-history.png) · [Invalid history](/srv/df/c/band-work/scratch/examiner/s3-tier1-screens-4a9025a/historical-dashboard/768-invalid-history.png) · [Loading previous view](/srv/df/c/band-work/scratch/examiner/s3-tier1-screens-4a9025a/historical-dashboard/1440-history-loading-dark.png)

## Functional gate and limits

Tier 2 passed 12/12 carried Stage 1 groups, 6/6 carried Stage 2 groups, 5/5 Stage 3 groups and 3/3 explicit starting-policy groups. The direct Stage 1 import verified its reconstructed pre-scan day and byte-exact historical write replay. The Stage 2 export's floor equaled day 7 despite a freeze through day 100. Eleven original Stage 2 outcomes, including a refusal, replayed exactly. A native round trip and SIGKILL kept that floor and subsequent Stage 3 ancestry. Both dashboard flows reran successfully in the separate tier-2 clone.

The isolated runtime had 2 vCPU, 3 GiB and internal networking. The plain and grouped carry-forward capacities passed. The dense Stage 3 graph reached 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 installed packages per deployment and 180,000 simultaneous exposures. Each 50-request wave returned identical bytes. Independent count, dependency and target checks passed.

| Case | Starting-policy peak | Optimized peak |
|---|---:|---:|
| 29 slots, zero upgrades | 0.374 s | 0.349 s |
| 30 slots, 9,000 upgrades | 0.345 s | 0.332 s |
| 50 simultaneous historical pages | — | 0.242 s |

The full-volume historical view restored after native import and hard shutdown. The 9,000-upgrade reply replayed byte for byte after recovery. Native reset/import peaked at 2.278 s, full-volume same-container recovery was 0.559 s and first tier-2 readiness was 0.813 s. The respective targets were 5 s, 30 s and 30 s. [Measurements](/srv/df/c/band-work/scratch/examiner/s3-tier2-4a9025a.log)

## Objective

The nine distinct seeds were drawn at 11:18:22 UTC, after the 11:17:51 pin. Each pair ran the same input against both policies using the supplied `world_3.World.play` and default `world_3.audit` in place. The official measure is `held.quarter_score(optimized_loss, baseline_loss)`.

| Profile and workload | Seed | Baseline loss | Optimized loss | Score | Baseline wall / peak | Optimized wall / peak |
|---|---:|---:|---:|---:|---:|---:|
| Standard default | 1067410159 | 221,047,696 | 71,736,652 | 67.5 | 54.15 s / 0.0676 s | 56.25 s / 0.0716 s |
| Standard default | 1520703597 | 234,516,761 | 108,557,051 | 53.7 | 56.79 s / 0.1597 s | 56.89 s / 0.1267 s |
| Standard largest | 1038112028 | 705,454,294 | 181,944,430 | 74.2 | 123.31 s / 0.1907 s | 128.80 s / 0.1611 s |
| Shared default | 1415696227 | 415,424,469 | 135,100,391 | 67.5 | 48.50 s / 0.0699 s | 50.25 s / 0.0865 s |
| Shared default | 1636714191 | 358,964,793 | 58,368,929 | 83.7 | 50.72 s / 0.1188 s | 50.61 s / 0.0654 s |
| Shared largest | 399330381 | 1,395,569,408 | 267,893,817 | 80.8 | 130.53 s / 0.4911 s | 132.74 s / 0.1172 s |
| Staggered default | 555157810 | 274,061,378 | 51,515,441 | 81.2 | 51.31 s / 0.1010 s | 54.58 s / 0.0812 s |
| Staggered default | 1083044990 | 310,136,834 | 72,121,409 | 76.7 | 53.61 s / 0.1213 s | 58.46 s / 0.1461 s |
| Staggered largest | 1693946814 | 1,502,911,333 | 284,448,730 | 81.1 | 145.18 s / 0.4082 s | 141.63 s / 0.2758 s |

The default means were 60.60 standard, 75.60 shared and 78.95 staggered. The 90-to-180-day wall-time projection from the defaults is approximately 97–117 s per run before increasing package, advisory and fleet sizes. The actual largest runs took 123–146 s per run and their final audits passed. Every optimized loss was below its paired baseline. The largest shared baseline's 0.4911 s peak was within the 0.5 s half-limit, with 0.0089 s remaining. [Paired run log](/srv/df/c/band-work/scratch/examiner/s3-tier2-4a9025a.log)

## Obligation map

| Rows | Independent evidence |
|---|---|
| O3.001 and continuing O1 and O2 | Earlier closed trees, current API regression groups and isolated suites 1 and 2. |
| O3.002–O3.009 | Required response field, omitted and explicit lists, invalid nested shapes, limits and same-ecosystem version bounds. Alias and installed-yanked requirement coverage. |
| O3.010–O3.012 | Diamond ancestry, top-level self, rooted and rootless cycles, broken but declared edges, historical ancestry and dashboard fields. |
| O3.013–O3.016 and O3.026–O3.028 | Exact final-state and residual bundle fixtures, coordinated caps, grouped reuse, freeze exclusion, minimum-size starting policy and ranked rewalk. |
| O3.017–O3.022 | Historical status and query precedence, same-day ordering, refused writes and late retries, older scan/version/ancestry, risk recomputation, scope, cursor and recovery. |
| O3.023–O3.025 | Both earlier runtime exports, byte-exact legacy success and refusal replays, Stage 2-specific floor and native round trip. |
| H3.01–H3.04 | Pure copy and standalone packaging, literal sample, unit and host checks, and selectable dependency-aware baseline. |
| H3.05–H3.09 | Profile score table, conditional fault seeding, exact joint cap, timing, matched quality, image digest, and credential-safe logs. |
| H3.10–H3.12 | Separate isolated and offline reports, exact tree and ownership boundaries. |
| H3.13–H3.15 | The pinned objective record, exact gate and dashboard interaction and visual evidence. |

## Post-acceptance faults

The scheduled comparison launched at 12:07:47 UTC after the verdict and finished during the follow-up at 12:09 UTC with exit 0. Each fault was applied in its own disposable copy. Both prescribed isolated runs were repeated on each copy.

| Seeded fault | Independent assertion | Supplied suites 1, 2, 3 |
|---|---|---:|
| Accept eleven requirements | The release returned 201 where the list limit required 422. | 8/8, 12/12, 6/6 |
| Stop following ancestry edges beyond the top-level package | The diamond exposure had zero ancestors where two were expected. | 8/8, 12/12, 4/6 |
| Exclude the highest accepted day from history | `as_of=9` returned 422 where the current historical boundary required 200. | 8/8, 12/12, 6/6 |
| Omit the historical date from dashboard exposure requests | The day 1 row showed the version from the current scan. | 8/8, 12/12, 6/6 |

The independent suite caught 4/4 faults. The supplied suites caught 1/4, with two suite 3 tests detecting the ancestry mutation. The accepted Stage 3 tree stayed unchanged. [Fault log](/srv/df/c/band-work/scratch/examiner/s3-fault-4a9025a.log)
