# Exposure track final report

All four stages were independently accepted and closed on fresh-clone revisions. Each delivered service has its own Dockerfile, run instructions and source. The four accepted service trees were verified on main after the final stage closed. `README.md`, `FACTORY.md`, `LICENSE` and `mandates/` match the operator baseline.

## Stage outcomes

| Stage | Accepted revision | Delivered service tree | Weighted isolated suites | Independent HTTP | Time used | Evidence |
| --- | --- | --- | --- | ---: | ---: | --- |
| 1 | `f848705fa627a92bcd6c7533f7d879c505b0a8eb` | `676859d3252ae1615c4a9c60800eaa926fb2048f` | 1 required suites at 1.00 | 12/12 | About 32/60 min | [Run](../stage-1/RUN.md) · [Close](stage-1-close.md) · [Gate](../verification/s1/gate-f848705fa627.md) |
| 2 | `dcac16ca6d5ee667c2c7d4d5d7f0f1da3d118a3b` | `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff` | 2 required suites at 1.00 | 23/23 | About 28/75 min | [Run](../stage-2/RUN.md) · [Close](stage-2-close.md) · [Gate](../verification/s2/gate-dcac16ca6d5e.md) |
| 3 | `7198f7dea6026e7a3409e3abc9ea624ac0d49ba1` | `61db27967647937bf469d16085705de220fa4e53` | 3 required suites at 1.00 | 32/32 | About 40/90 min | [Run](../stage-3/RUN.md) · [Close](stage-3-close.md) · [Gate](../verification/s3/gate-7198f7dea602.md) |
| 4 | `b5e0ef4b96c9892e22a1eb985944e12653bc40b6` | `41c5b72950f38fdbf472c08096b7c13f6af21662` | 4 required suites at 1.00 | 40/40 | About 59/120 min | [Run](../stage-4/RUN.md) · [Close](stage-4-close.md) · [Gate](../verification/s4/gate-b5e0ef4b96c9.md) |

- Stage 1 delivered the HTTP contract, durable requests and patch planning. The selected weighted planner won all five paired quarters and reduced combined loss 45.6%. The starting policy remained callable. [Planner comparison](../verification/s1/planner-comparison.md)
- Stage 2 added ecosystem versioning, grouped slots, yanks, freezes, migration and the same-origin dashboard. The browser passed six workflows at three widths. Ten original Stage 1 status/body pairs replayed byte for byte through migration and restart.
- Stage 3 added dependencies, simultaneous upgrade bundles and end-of-day history. Six supplied simulator profiles audited successfully. Migration preserved original Stage 1 and 2 response bytes, and the Stage 2 history floor survived restart.
- Stage 4 added advisory amendments and withdrawal, late scans and exploitation dates, known-date history, and accepted-risk accounting. The independent oracle checked 104 temporal snapshots. Eight supplied simulator runs audited successfully, with a 246.599 ms worst request. Real earlier-service exports preserved 10, 13 and 11 response pairs through restart.

## Obligations and findings

The ledgers contain 320 distinct obligation IDs across the four stages. The final ledger records 266 inherited dispositions and 54 new obligations. Each row links or contains the specification clause and records an owner and proving check. Examiner audited coverage at each stage. [Stage 1](stage-1-obligations.md) · [Stage 2](stage-2-obligations.md) · [Stage 3](stage-3-obligations.md) · [Stage 4](stage-4-obligations.md)

- Stage 2's first 50-way plan race took 581 ms. Builder reduced the selector input and verified 348 ms on the delivered revision. [Stage 2 capacity evidence](stage-2-close.md)
- Stage 3 had one blocking O1.20 capacity finding. The dependency-heavy workload exceeded 12 s. Specialist batched legal dependency sets in `1d76257198b1f981da6d54d2b8561aee22c4bb6b`, and the component rerun completed in 175 ms. The integrated HTTP rerun peaked at 487 ms, and all 50 replies survived SIGKILL. [Stage 3 blocker and rerun](stage-3-close.md)
- No blocking or contested verdict remained open at any closure. Independent checks caught all 16 seeded faults in disposable copies. The supplied suites caught 7. [Stage 1 faults](../verification/s1/faults-f848705fa627.md) · [Stage 2 faults](../verification/s2/faults-dcac16ca6d5e.md) · [Stage 3 faults](../verification/s3/faults-7198f7dea602.md) · [Stage 4 faults](../verification/s4/faults-b5e0ef4b96c9.md)
- The isolated reports emitted no held score at any stage. The named supplied generated workloads passed the recorded audits. Stage 1's comparable lint profile passed, and the broader Ruff profile reported nine diagnostics documented in the Stage 1 gate evidence. [Stage 1 evidence scope](../verification/s1/gate-f848705fa627.md)

## Final-main Offline

Examiner ran `.venv/bin/python -m harness check` for Exposure on a fresh clone of main at `45b63a39859ce79c4578cc49968823330a30e7e5`, repository tree `b844fe98628961b290642ef97da8e1697c6117b5`. The clone was clean, all four service tree IDs matched, and the exit status was 1 with exactly the expected two lines.

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

Examiner's original log is `/srv/df/a/band-work/scratch/examiner/final-main-offline-45b63a39859c.log` and the exit status is `/srv/df/a/band-work/scratch/examiner/final-main-offline-45b63a39859c.status`. The report-only merge is checked from a second fresh main clone with comparison evidence in `/srv/df/a/band-work/scratch/lead/final-main-with-report.log` and `/srv/df/a/band-work/scratch/lead/final-main-with-report.status`. The final room publication identifies the repository revision containing this report.
