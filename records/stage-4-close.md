# Stage 4 closed

Examiner accepted `b5e0ef4b96c9892e22a1eb985944e12653bc40b6` on a fresh clone of main. Repository tree `274f779377a0eaaf580e407aee40a61a77a66f96` and delivered Stage 4 tree `41c5b72950f38fdbf472c08096b7c13f6af21662`. Copy commit `07fedf5f8bef6d039d5c3281dc6502fb14e9d05a` started Stage 4 from the accepted Stage 3 service tree. Stage 1, 2 and 3 tree hashes still match their respective acceptance records.

The Stage 4 opening HANDOFF began 2026-12-15 18:13:21 UTC. Closure used about 59 minutes of 120. The first isolated gate passed and the fix window was unused.

## Checker results

- Isolated suites 1 and 4 ran together with Stage 3 as previous build and exited 0 in 9.530 s. Suites 2 and 3 ran separately with their prescribed previous builds and exited 0 in 5.976 s and 5.388 s.
- Suites 1, 2, 3 and 4 passed 8/8, 12/12, 6/6 and 6/6 tests. Each passed one file of default weight 1 for a weighted rate of 1.00.
- Independent HTTP passed 40/40 in 24.799 s. It included 104 temporal oracle snapshots, accepted-risk bounds, partial application, concurrency, and the documented isolated Docker launch. The 50-way corrected reads, prior-knowledge reads and late scans peaked at 71, 145 and 31 ms respectively in Examiner's fixture.
- Chromium passed six keyboard and mouse workflows at 390, 768 and 1,440 CSS pixels. The dashboard remained same origin.
- Real Stage 1, 2 and 3 exports preserved 10, 13 and 11 original status/body byte pairs respectively through migration, re-export, transfer and SIGKILL. Historical and scan or knowledge floors were verified.
- The independent checks detected 4/4 seeded faults and the supplied suites detected 3/4. The fault comparisons used disposable copies.
- Builder tested 180,000 exposures, 3,000 releases, 180 days and fifty in flight. The 50-way plan races peaked at 461 and 459 ms. Native import peaked at 4.262 s. The separate post-import HTTP checks peaked at 440 ms for late scans and 477 ms for plans.

All eight fresh supplied simulator runs passed audit.

| Configuration | Size | Wall | Maximum request | Loss |
| --- | --- | ---: | ---: | ---: |
| Standard | Default | 48.219 s | 46.821 ms | 163,472,923 |
| Standard | Largest | 112.344 s | 157.316 ms | 554,860,076 |
| Shared | Default | 41.731 s | 98.045 ms | 315,982,848 |
| Shared | Largest | 112.390 s | 144.823 ms | 1,016,579,455 |
| Staggered | Default | 40.625 s | 109.003 ms | 210,681,780 |
| Staggered | Largest | 114.864 s | 146.665 ms | 1,140,187,086 |
| Interrupted | Default | 40.566 s | 122.852 ms | 303,965,015 |
| Interrupted | Largest | 134.162 s | 246.599 ms | 1,316,802,731 |

Pinned-clone Offline exited 1 and matched both required lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Coverage, decisions and remaining verification

The audited [Stage 4 ledger](stage-4-obligations.md) contains 54 new IDs and 266 inherited dispositions with proving checks. Examiner verified the 54 quotes, all inherited dispositions and all four source digests. O4.52 has passing generated-workload evidence. The isolated reports emitted no held score.

No blocked or contested verdict changed delivered code. The Stage 3 planner and dependency rules continue with accepted exposures removed from the planning inputs. Ruff lint and format, mypy, JavaScript syntax, and Builder's generated temporal checks passed. No product finding carries forward. O4.51 and O4.54 retain the separate fresh-main Offline result and final publication.

## Evidence

- Examiner's complete evidence revision `3d75c0f21fe08b8f51c49329beb413c29b368646`, [gate](../verification/s4/gate-b5e0ef4b96c9.md) and [fault table](../verification/s4/faults-b5e0ef4b96c9.md).
- Isolated report `/srv/df/a/band-work/checks/s4-examiner-gate-b5e0ef4b96c9-1-4/report.json`.
- Isolated report `/srv/df/a/band-work/checks/s4-examiner-gate-b5e0ef4b96c9-2/report.json`.
- Isolated report `/srv/df/a/band-work/checks/s4-examiner-gate-b5e0ef4b96c9-3/report.json`.
- Builder host `/srv/df/a/band-work/checks/s4-builder-7/report.json` and capacity `/srv/df/a/band-work/scratch/builder/stage4-capacity-29d1022.log`.
