# Stage 1 closed

Examiner accepted revision `f848705fa627a92bcd6c7533f7d879c505b0a8eb` on a fresh clone of main. Its repository tree was `699c3475d9e41cddd9fd538f78a55447366daa55` and the delivered `stage-1/` tree is `676859d3252ae1615c4a9c60800eaa926fb2048f`. The pinned Stage 1 service matches Builder's delivery byte for byte.

The Stage 1 opening HANDOFF began at 16:28:34 UTC on 2026-12-15. Closure took about 32 minutes of the 60-minute timebox. The isolated pin passed on the first gate and the fix window was unused.

## Checker results

| Checker | Result |
| --- | --- |
| Isolated suite 1 | Exit 0. Eight of eight tests in one file, zero failures or errors. Weighted file rate 1/1 = 1.00 at default weight 1, exceeding the 0.50 threshold. Report span 3.961 s. |
| Independent HTTP battery | Passed 12/12 in 14.704 s, including transfer, role access, request precedence, exact arithmetic, 50-way concurrency, SIGKILL and replay. Documented Docker build, published port and constrained internal runtime passed. |
| Supplied simulator, default | Audit passed. 5,128 requests, 14.036 ms maximum, 16.643 s wall. Loss 46,207,675 versus the §14 baseline 82,238,795. |
| Supplied simulator, largest | Audit passed. 10,598 requests, 18.884 ms maximum, 37.792 s wall. Loss 94,610,361 versus the §14 baseline 167,670,459. |
| Fault comparison | Independent battery caught 4/4 intentionally seeded faults in disposable variants. Shipped suite caught 0/4. The variants changed no delivered paths. |
| Builder host and capacity | Host suite passed 8/8. The 180-day build and maximum-capacity check exercised 3,000 releases, 180,000 open exposures and 50 in flight. Slowest ordinary response 366 ms, reset 3.047 s and import 3.542 s. |

Offline exited 1 with exactly the expected lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Coverage and decisions

All 129 obligation IDs have owners and proving checks in [the ledger](stage-1-obligations.md). Examiner audited all excerpts and mapped obligations to check groups in [the verification README](../verification/s1/README.md). O1.129's generated-quarter behavior and timing passed. The isolated report emitted no held score, so the held result is unreported.

No blocking or contested verdict changed the delivered code. Builder's pre-pin capacity work changed snapshot restoration to an atomic database replacement and reran the full transfer and forced recovery checks. The registered planner experiment qualified the weighted policy and Lead selected it for acceptance. It won all five paired generated quarters and reduced combined loss by 45.6%. The shipped planner retains the separately callable §14 baseline. The broader Ruff 0.17.7 default reported nine diagnostics outside the lint families used for the comparable run. The gate's comparable lint, formatting, mypy and unit results passed.

## Carry-forward

- All Stage 1 behavior remains in force wherever the next spec continues it. The accepted service tree is the starting point for the copy and for state-transfer regression checks.
- O1.129 has generated evidence and an unreported held result. Record future held evidence only if a supplied report emits it.
- No open product finding or unresolved verdict carries forward.

## Evidence

- Examiner evidence commit `26c85ec5c75d6968ffc34e9d1f3351c9115c9e1b`, [gate](../verification/s1/gate-f848705fa627.md) and [fault table](../verification/s1/faults-f848705fa627.md).
- [Planner comparison](../verification/s1/planner-comparison.md) and [work split](stage-1-work-split.md).
- Isolated report `/srv/df/a/band-work/checks/s1-examiner-gate-f848705fa627/report.json`.
- Builder report `/srv/df/a/band-work/checks/s1-builder-3/report.json` and capacity log `/srv/df/a/band-work/scratch/builder/stage1-capacity-b26b950.log`.
