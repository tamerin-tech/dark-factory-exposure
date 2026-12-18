# Stage 2 close

**ACCEPTED** `afb5aeb78fd4c9375cf5d796fb3f0e89c4e23036`.

| Item | Git object |
|---|---|
| Accepted repository tree | `8bd828493bd7992b63e46f026ab7855b9c07481d` |
| Delivered Stage 2 tree | `d30d525d8cb2ec07390e1123067038b71590800e` |
| Frozen Stage 1 tree | `c24a705181879127c734bb65a1bf25f97e51982f` |
| Policy pin | `ac675675d65be6f04743688c8dacc4ac0d3b32c7` |
| Examiner's gate commit | `30d837de1b65571229c15cbb62e848fe9c0ef64a` |

Opened 08:44:35 UTC on December 18, 2026. The pin was at 09:37:55 UTC and Examiner verified the last reruns at 09:55:54 UTC. The exact gate finished 71 minutes and 19 seconds from opening, before the 10:04:35 cutoff. Close recorded 2026-12-18 09:56:58 UTC.

## Checks

- Host and isolated both printed `stage 1: pass`, `stage 2: pass` and `highest contiguous stage: 2`. The isolated weighted file pass rates were 1.0 and 1.0, with 8/8 and 12/12 passing. Offline emitted the prescribed missing `room.json` instruction and `1 problem(s)`. Reports are at `/srv/df/c/band-work/checks/s2-examiner-1/report.json` and `/srv/df/c/band-work/checks/s2-examiner-2/report.json`.
- The independent battery passed 12/12 carried-forward groups and 6/6 Stage 2 API groups. Migration replayed seven Stage 1 successes and seven refusals byte for byte. Native recovery retained grouped plan, freeze and yank responses.
- At 180,000 exposures and 9,000 upgrades, 50-way plan peak was 0.376 s baseline and 0.310 s optimized. First isolated readiness was 0.707 s, full-volume same-disk SIGKILL recovery was 0.466 s, and reset/import peaked at 2.279 s. The frozen/yanked optimized case peaked at 0.364 s.
- Ruff 0.15.7 format and lint and mypy 1.19.1 passed. The literal container command passed 31 tests. Three Chromium-dependent cases ran on host, where all four browser and asset cases passed. Examiner's independent dashboard checks passed across four browser configurations. The documented sample command generated a working demo credential and exercised all ecosystem filters and states without retaining the credential value in logs.

## Fresh paired scores

| Configuration | Seed | Starting policy loss | Default policy loss | Starting policy score | Default policy score |
|---|---:|---:|---:|---:|---:|
| Default, 90 days | 1330349845 | 71,493,179 | 23,187,996 | 0.0 | 67.6 |
| Default, 90 days | 1204593628 | 68,431,175 | 22,918,451 | 0.0 | 66.5 |
| Largest, 180 days | 261888324 | 153,633,790 | 56,187,610 | 0.0 | 63.4 |

Fresh default score averaged 67.05. Both largest audits passed, with wall times 67.06 s and 75.30 s and peak requests 0.1701 s and 0.2156 s for starting and optimized policies.

## Obligations and decisions

- Examiner's gate maps the continuing O1 obligations, 64 Stage 2 clauses and 15 house rows. H2.05 scoring passed. Four post-acceptance fault probes are a separate Stage 2 verification follow-up.
- H2.06 joint-maximum timing misses led to lower snapshot projection cost and removal of duplicate response serialization. The controlled older-to-pinned comparison held the adapter and fixture fixed, preserved plan digests, and brought the 50-way peak from 0.457 to 0.346 s baseline and 0.376 to 0.345 s optimized. An unprofiled advisory creation miss did not recur on the clean candidate or the independent full gate.
- The sample browser probe initially read rows from the previous filter. Examiner committed a wait for the rendered filter state at `1750e79b2552ffbd4b9a9ce66dcc00ea6183a59c` and reran on the same exact service. This finding changed verification only.
- Carry forward the frozen stage trees, continued schemas, original response replay, dashboard evidence and matched quality versions. There are no open Stage 2 product findings. Stage 1's fault report is complete, with independent 4/4 and supplied 0/4. Stage 2's evidence is in `records/stage-2-ledger.md`, `records/stage-2-objective.md` and `verification/s2/gate-afb5aeb.md`.
