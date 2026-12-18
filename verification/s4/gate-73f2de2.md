# Stage 4 exact gate

Candidate `73f2de2a76a1f020d90a6bb0a92ce119e64ebbd9`, repository tree `bf60b490270e16db176dae21c16dd1b485672c2b`, and Stage 4 tree `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899`. The exact tree matches Builder integration `b652784c3b7f5ac05079a567fc890f3550445233` and policy pin `becd3471c787b863a7bd564808194b134ee4d8ab`. The fresh detached clone verified frozen Stage 1, 2 and 3 trees `c24a705181879127c734bb65a1bf25f97e51982f`, `d30d525d8cb2ec07390e1123067038b71590800e` and `3346d37b788bc49563777c4fd57fb7e9533e443b`. The protected root paths match the accepted Stage 3 revision. The delivered merge changes four Stage 4 planner and solver paths.

**Verdict ACCEPTED.** The exact locked gate exited 0 at 14:46:16 UTC, before the 14:48:54 fix-window end.

## Supplied suites

| Isolated invocation | Exact result lines | Passing checks and weighted file rates |
|---|---|---|
| Suites 1 and 4 with frozen Stage 3 previous build | `stage 1: pass`, `stage 4: pass`, `highest contiguous stage: 1` | Stage 1: 8/8, 1.0. Stage 4: 6/6, 1.0. |
| Suite 2 with frozen Stage 1 previous build | `stage 2: pass`, `highest contiguous stage: 0` | 12/12, 1.0. |
| Suite 3 with frozen Stage 2 previous build | `stage 3: pass`, `highest contiguous stage: 0` | 6/6, 1.0. |

Offline exited 1 with the prescribed output.

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

[Suites 1 and 4](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-1-4/report.json) · [Suite 2](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-2/report.json) · [Suite 3](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-3/report.json) · [Exact gate log](/srv/df/c/band-work/scratch/examiner/s4-exact-73f2de2.log)

## Independent contract and packaging

- The frozen probes passed 10 ordinary Stage 1 groups, 11 Stage 2 and 3 API and planner groups, three Stage 4 API groups, and four explicit starting-policy groups. They verified simultaneous requirements, canonical grouped slots, residual fill, acceptance expiry, same-day order, bounded late scans and the accepted-sequence knowledge cutoff.
- Direct migration from each frozen service preserved completed response bytes. Stage 2 kept its inherited historical floor. Stage 3 retained admissible `as_of` history and enforced separate late-scan and `known` floors. Native Stage 4 export/import and SIGKILL preserved revised and earlier knowledge views and accepted and refused replays.
- A clean Docker image built from the exact folder. The literal startup, sample and product-test commands passed. The sample showed accepted risk and revised historical knowledge. The Docker test command ran 61 cases with six Chromium skips, and the host command passed all 61. Ruff 0.15.7 format and lint and mypy 1.19.1 passed. The Python 3.12 base image is pinned by digest.
- The independent browser checks passed at 390×844, 768×1024 and 1440×900 and in desktop dark mode with reduced motion. They confirmed keyboard access, retained test IDs, the separate accepted-until field, the query and error states for `as_of` and `known`, supersession, and the ecosystem filter. Runtime networks were internal, dashboard assets were same-origin, and log scans found no submitted credentials or authorization headers. [Mobile history](/srv/df/c/band-work/scratch/examiner/s4-exact-evidence-73f2de2/screens/knowledge-dashboard/390-accepted-history.png) · [Dark loading state](/srv/df/c/band-work/scratch/examiner/s4-exact-evidence-73f2de2/screens/knowledge-dashboard/1440-known-loading-dark.png)

## Full-capacity and recovery margins

The containers ran on internal networks with a 2 vCPU, 3 GiB cap. The fixtures reached 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment and 180,000 exposures. The plain and grouped fixtures used 50 concurrent requests to verify shared replay, conflicts, one plan effect and the original response after import. Their request peaks were 0.2280 s and 0.245 s. The freeze-and-yank grouped wave peaked at 0.218 s.

| 50-request wave | Starting-policy peak | Optimized peak |
|---|---:|---:|
| 29-slot dense plan, zero legal upgrades | 0.272 s | 0.274 s |
| 30-slot dense plan, 9,000 legal upgrades | 0.245 s | 0.247 s |
| Duplicate acceptance writes | 0.034 s | 0.023 s |
| Duplicate late scans | 0.047 s | 0.044 s |
| Historical pages with the earlier knowledge cutoff | 0.249 s | 0.243 s |
| Historical pages with the later knowledge cutoff | 0.049 s | 0.047 s |
| Distinct 14-day-late scans, each affecting 600 exposures | 0.268 s | 0.276 s |

The distinct scans completed after native import and SIGKILL in both modes. Their edits preserved the last known installation and corrected only the earlier intervals. Exact replay and both knowledge windows survived recovery. The plain and grouped reset/import peaks were 1.5825 s and 1.6762 s. Full-fleet starting-policy snapshot import completed in 1.573 s. Full-fleet restart readiness was 0.457 s starting and 0.483 s optimized. The enforced limits were 0.500 s for ordinary requests, 5 s for reset/import and 30 s for readiness.

V4.1 initially reproduced after Stage 4 integration and projection tuning. It cleared independently on `5c67f2e96d1918a86ddfe798dd96969362b21ef9` and passed again on the exact pinned tree. [Initial finding](integration-716a52.md) · [Projection recheck](projection-fa871f.md) · [Correction](correction-5c67f2.md)

## Fresh paired scores

The 12 distinct inputs were drawn at 13:49:37 UTC after pin `becd3471c787b863a7bd564808194b134ee4d8ab`. Each pair played the same generated quarter with the selectable starting and optimized policies, followed by the supplied `world_4.audit`. `held.quarter_score` used the starting loss for the pair. The interrupted largest used shared bundle sizing.

| Profile and size | Seed | Starting loss | Optimized loss | Score | Starting / optimized peak (s) | Starting / optimized wall (s) | Both audits |
|---|---:|---:|---:|---:|---:|---:|---|
| Standard default | 1323097354 | 272,734,672 | 128,569,736 | 52.9 | 0.0645 / 0.1226 | 64.94 / 62.90 | Pass |
| Standard default | 1678771409 | 165,708,543 | 54,608,295 | 67.0 | 0.0843 / 0.0749 | 68.49 / 62.72 | Pass |
| Standard largest | 422309510 | 1,170,231,880 | 364,794,415 | 68.8 | 0.2754 / 0.1387 | 191.93 / 174.23 | Pass |
| Shared default | 422229466 | 300,050,330 | 63,700,782 | 78.8 | 0.1044 / 0.1428 | 64.22 / 64.46 | Pass |
| Shared default | 1270050000 | 501,307,413 | 127,976,354 | 74.5 | 0.0882 / 0.0766 | 72.61 / 69.68 | Pass |
| Shared largest | 492646228 | 1,273,146,891 | 288,174,766 | 77.4 | 0.2765 / 0.1032 | 187.65 / 169.67 | Pass |
| Staggered default | 1262053925 | 278,380,777 | 86,536,528 | 68.9 | 0.0832 / 0.0752 | 67.74 / 63.79 | Pass |
| Staggered default | 1417264443 | 293,768,079 | 100,289,103 | 65.9 | 0.0870 / 0.0710 | 71.93 / 64.89 | Pass |
| Staggered largest | 111902050 | 1,490,230,366 | 359,331,479 | 75.9 | 0.2272 / 0.1588 | 202.14 / 174.54 | Pass |
| Interrupted default | 216851503 | 364,789,469 | 112,774,280 | 69.1 | 0.0653 / 0.1250 | 64.82 / 64.36 | Pass |
| Interrupted default | 1890797737 | 324,513,156 | 104,968,202 | 67.7 | 0.0630 / 0.0750 | 64.39 / 61.04 | Pass |
| Interrupted largest | 1696363508 | 1,807,790,299 | 353,212,194 | 80.5 | 0.1258 / 0.1721 | 195.87 / 173.84 | Pass |

The eight default scores averaged 68.10. Profile means were 59.95 standard, 76.65 shared, 67.40 staggered, 68.40 interrupted. Largest scores averaged 75.65. The optimized loss was lower in 12/12 pairs. The largest measured HTTP peak was 0.2765 s. [Paired run log](/srv/df/c/band-work/scratch/examiner/s4-exact-73f2de2.log) · [Seed manifest](/srv/df/c/band-work/scratch/examiner/s4-seeds-becd347.json)

## Obligation evidence

| Rows | Evidence |
|---|---|
| O4.001–O4.002 and continuing Stage 1–3 obligations | Frozen service trees, protected paths, prior ledgers, continuing contract and capacity groups and the four exact isolated suites. |
| O4.003–O4.011 | Advisory edits, withdrawal, status and response shape, role and nested validation order, exact replay and backdated observation boundaries. |
| O4.012–O4.021 | Ordered-event oracle, same-day close/reopen, read-day severity and due, 14/15-day scan boundary, prior and corrected views, knowledge prefix after an accepted no-inventory-write event. |
| O4.022–O4.029, O4.033 | Acceptance role and scope, greatest covering until, risk exclusion and expiry, retained exploited state, selectable starting-policy omission, simultaneous legality and undo-free failed application. |
| O4.030–O4.032 | Direct Stage 1–3 transfers with old bytes, imported days and scope, distinct Stage 3 scan and known floors, and native snapshot/restart proof. |
| H4.01–H4.04, H4.07–H4.09 | Standalone frozen stages, literal startup, sample and tests, exact starting policy, matched quality tools, digest, isolation and credential hygiene. |
| H4.05–H4.06, H4.13 | Post-pin paired inputs, full-fleet margins, prior clearance and the objective record. |
| H4.10–H4.12, H4.14 | Exact fresh clone and isolation partitions, report rates, offline output, protected paths and close record. |
| H4.15 | Same-origin desktop and responsive browser groups, historical controls and accepted risk, literal sample and screenshots. |

[Stage 4 ledger and audit](ledger-audit.md) · [Lead's objective record](../../records/stage-4-objective.md)

## Post-acceptance fault comparison

The already-prepared comparison started at 14:47:28 UTC after acceptance and exited 0 at 14:49:54 UTC during close follow-up. Every fault was applied in its own disposable Stage 4 copy. The independent probes caught all four. The supplied suites caught two, each with one Stage 4 test failure.

| Seeded fault | Independent detection | Supplied checks passed by stage 1 / 2 / 3 / 4 |
|---|---|---|
| Reduce the late-scan allowance from 14 days to 13 | A scan dated exactly 14 days late returned 409 where 200 was required. | 8/8 · 12/12 · 6/6 · 5/6 |
| Move the knowledge boundary to the start of the selected day | Day 6 risk was 5,610 where the accepted prefix and effective history required 5,400. | 8/8 · 12/12 · 6/6 · 5/6 |
| Choose the earliest covering `until` in historical exposures | The read for day 15 returned `accepted_until` 16 where the highest covering day was 24. | 8/8 · 12/12 · 6/6 · 6/6 |
| Omit `known` from dashboard exposure requests | The earlier-knowledge row displayed version `1.1.0` where the expected version was `1.0.0+installed`. | 8/8 · 12/12 · 6/6 · 6/6 |

Main's Stage 4 tree remained `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899` after all four comparisons. [Independent and supplied comparison log](/srv/df/c/band-work/scratch/examiner/s4-fault-73f2de2.log)
