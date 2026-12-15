# Stage 3 closed

Examiner accepted `7198f7dea6026e7a3409e3abc9ea624ac0d49ba1` on a fresh clone of main. Repository tree `55e1513fc78b5c92b73c8de19a01eeb151d696a3` and delivered Stage 3 tree `61db27967647937bf469d16085705de220fa4e53`. Stage 1 and Stage 2 remain `676859d3252ae1615c4a9c60800eaa926fb2048f` and `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff`. Stage 3 was seeded from the identical Stage 2 tree in `c5a2f09e60ca01ce6e6bd295f77a95b2868ecc80`.

The opening HANDOFF began at 2026-12-15 17:31:35 UTC. Closure used about 40 minutes of 90. The first isolated gate passed and the fix window was unused.

## Checker results

- Isolated suites 1 and 3 together exited 0 in 6.391 s. Suite 1 passed 8/8 and suite 3 passed 6/6. Each passed 1/1 files at default weight 1 for a weighted rate of 1.00.
- Isolated suite 2 ran separately, exited 0 in 6.000 s and passed 12/12 tests and 1/1 files at the default weight. Its weighted rate was 1.00.
- Independent HTTP passed 32/32 in 21.755 s. It covered requirements, cycles, simultaneous plans, historical views, authorization, migration, and fifty historical requests in flight at a 51 ms maximum. Both documented launch and isolated runtime passed.
- Browser checks passed six keyboard and mouse workflows at three widths. The Stage 2 dashboard behavior remained intact.
- Stage 1 and 2 imports preserved ten and thirteen original status/body byte pairs respectively through re-export, transfer and SIGKILL.
- Independent checks caught 4/4 seeded faults and the supplied isolated suites caught 3/4. Seeded variants were disposable.
- Builder's maximum-volume run exercised 180,000 exposures, 180 days of history and fifty requests in flight. The distinct- and same-key plan races peaked at 469 ms and 430 ms. The dependency-heavy targeted HTTP rerun peaked at 487 ms. Native import peaked at 4.478 s and Stage 2 import at 4.342 s.

All six supplied simulator runs passed their audits.

| Configuration | Size | Wall | Maximum request | Loss |
| --- | --- | ---: | ---: | ---: |
| Standard | Default | 29.353 s | 32.227 ms | 153,625,178 |
| Standard | Largest | 80.716 s | 45.644 ms | 587,827,249 |
| Shared | Default | 32.798 s | 58.421 ms | 180,811,914 |
| Shared | Largest | 85.839 s | 226.181 ms | 1,231,907,608 |
| Staggered | Default | 31.014 s | 57.694 ms | 312,181,964 |
| Staggered | Largest | 77.589 s | 43.218 ms | 741,672,335 |

Offline exited 1 and matched these lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Obligations, decisions and carry-forward

The audited [Stage 3 ledger](stage-3-obligations.md) covers all 41 new IDs and 225 inherited dispositions. Examiner checked source excerpts and current spec digests. The audit updated 79 inherited proof pointers and O3.37's six workloads. O3.39's generated proof passed. The isolated reports emitted no held score.

O1.20 was blocked once on full-volume planning. Specialist batched legal dependency sets in `1d76257198b1f981da6d54d2b8561aee22c4bb6b`, bringing the exact component case from a 12-second timeout to 175 ms. Builder then verified the 487 ms HTTP rerun and exact replay through SIGKILL. That timing finding was resolved before pin. No contested verdict changed code. The adapted weighted policy remains in use, with the starting selector callable. Ruff, mypy, JavaScript syntax and five unit checks passed.

Carry forward the accepted Stage 3 tree, applicable prior behavior and reply replay, the historical-floor evidence and the unreported held-score scope. No open product finding carries forward.

## Evidence

- Examiner evidence commit `e10f7674c005233b88ebc51380db628ba007c801`, [gate](../verification/s3/gate-7198f7dea602.md) and [faults](../verification/s3/faults-7198f7dea602.md).
- Isolated report `/srv/df/a/band-work/checks/s3-examiner-gate-7198f7dea602-1-3/report.json`.
- Isolated report `/srv/df/a/band-work/checks/s3-examiner-gate-7198f7dea602-2/report.json`.
- Builder host report `/srv/df/a/band-work/checks/s3-builder-2/report.json` and pair rerun `/srv/df/a/band-work/scratch/builder/stage3-pair-http-4ca0b1c.log`.
