# Stage 2 closed

Examiner accepted `dcac16ca6d5ee667c2c7d4d5d7f0f1da3d118a3b` on a fresh clone of main. Repository tree `cf25d9bfccd617c70baed87e1e3f4f144e58b8aa`. Delivered `stage-2/` tree `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff`. Stage 1 remains `676859d3252ae1615c4a9c60800eaa926fb2048f`. The Stage 2 folder began as the identical Stage 1 tree at copy commit `41fb8e8053b933352d5e67a4db5578bafdd1e1f3`.

The Stage 2 opening HANDOFF began at 17:02:14 UTC on 2026-12-15. Closure used about 28 minutes of 75. The first isolated gate passed and the fix window was unused.

## Checker results

| Checker | Result |
| --- | --- |
| Isolated suite 1 | 8/8 tests and 1/1 file at default weight 1. Weighted rate 1.00. |
| Isolated suite 2 | 12/12 tests and 1/1 file at default weight 1. Weighted rate 1.00. The joint run exited 0 in 7.542 s. |
| Independent HTTP | 23/23 in 17.774 s, including all version and slot rules, yanks, freezes, restart, migration and 50 in flight. Documented launch and confined runtime passed. |
| Browser | Six workflows passed by keyboard and mouse at 390, 768 and 1,440 CSS pixels. Same-origin loading, signed-out and invalid views, all filters, refresh, clipping and focus checked. |
| Migration and reply replay | Ten original Stage 1 status/body byte pairs replayed exactly after upgrade and after Stage 2 re-export, third-container import and SIGKILL. |
| Supplied simulator, default | Audit passed. 5,813 calls, 24.996 ms maximum, 18.340 s wall. Loss 16,719,463, starting policy 30,191,043. |
| Supplied simulator, largest | Audit passed. 13,075 calls, 16.719 ms maximum, 44.899 s wall. Loss 90,219,996, starting policy 300,267,823. |
| Fault comparison | Independent checks caught four of four seeded faults in disposable variants. Shipped isolated suites caught one. Delivered code remained unchanged. |
| Builder full-capacity checks | 3,000 releases, 180,000 open exposures, 180 days of history and 50 in flight. Final plan race peaked at 348 ms, own-format import 4.164 s and Stage 1 import 4.026 s. |

Offline exited 1 and printed exactly:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Coverage, decisions and carry-forward

The audited [Stage 2 ledger](stage-2-obligations.md) assigns all 96 new IDs and accounts for 129 prior IDs. Examiner verified 81 unchanged, 43 amended and five superseded. Check mappings are in [the verification README](../verification/s2/README.md). O2.94 has passing generated-quarter evidence. The isolated report emitted no held score.

No contested or blocking verdict changed code. Builder's pre-pin selector input optimization brought the 50-way plan race from 581 ms to 348 ms. The prior weighted winner was adapted to score risk reduction across deployments sharing a slot. Both measured simulator profiles beat the separate Stage 2 starting policy. Ruff lint and format, mypy, JavaScript syntax, and seven pinned-clone unit checks passed.

Carry forward the accepted Stage 2 tree, prior capabilities wherever continued, exact Stage 1 and Stage 2 transfer evidence, and the unreported held-score scope. No unresolved product finding carries forward.

## Evidence

- Examiner evidence commit `05e9c2e13f8a5033508e6f946e11cd15f9218c9d`, [gate](../verification/s2/gate-dcac16ca6d5e.md) and [faults](../verification/s2/faults-dcac16ca6d5e.md).
- Isolated report `/srv/df/a/band-work/checks/s2-examiner-gate-dcac16ca6d5e/report.json`.
- Builder host report `/srv/df/a/band-work/checks/s2-builder-2/report.json` and capacity log `/srv/df/a/band-work/scratch/builder/stage2-capacity-46c21c6.log`.
