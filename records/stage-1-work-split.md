# Stage 1 work split

Baseline `f9b4a5202dc5eed26ce92fb40fe344d2a44ce2eb`. Stage 1 specification SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5` (14,284 bytes). No carry-forward items.

| Item | Owner | Writable paths | Obligations and observable result |
| --- | --- | --- | --- |
| W1.1 | Builder | `stage-1/`, excluding `stage-1/planner.py` | HTTP contract, version and input validation, authorization, business state, retries, durability and state transfer. Publish a buildable service and call the planner from `POST /plans` inside the transaction that records its response. See the obligation ledger for the complete allocation. |
| W1.2 | Specialist | `stage-1/planner.py` | Plan eligibility, distinct deployment/package upgrades, slot fill, and quarter loss. Publish a pure planner and evidence for legal plans, including overlaps, zero-weight exposures and numerical version order. |
| W1.3 | Examiner | `verification/s1/` | Audit the ledger, construct independent behavioral checks, seed bounded local service faults, and gate the pinned integrated revision in a fresh clone. Record isolated suite, simulator and offline evidence. |
| W1.4 | Lead | `records/` | Commit the ledger, coordinate disjoint merges, settle contested verdicts, pin the gate revision, and record closure or the stage outcome. |
| W1.5 | Specialist | `stage-1/planner.py` after W1.2 completed | Activate the selected weighted policy for O1.112 and O1.124. Preserve the section 14 callable and verify the public alias and a legal-plan case. |

## Planner interface

`planner.select_upgrades(*, day, slots, deployments, releases, exposures)` returns a JSON-compatible list of `{"deployment_id": str, "package": str, "version": str}` dicts. It must not mutate its inputs or perform network or disk I/O.

- `day` and `slots` are validated integers.
- `deployments` maps deployment IDs to dicts containing `windows`, a list of weekday integers.
- `releases` maps package names to lists of released version strings. A planner cannot assume list order.
- `exposures` is an iterable of dicts with `deployment_id`, `advisory_id`, `package`, current `version`, `ranges` as the advisory's JSON list, and integer `weight` on the plan day. It contains only currently open exposures. Different exposures can share the same deployment and package.

## Obligation allocation

- W1.1 owns O1.1–O1.124 except the Specialist and Examiner rows below.
- W1.2 owns O1.6–O1.8, O1.28, O1.103, O1.105, O1.112 and O1.124.
- W1.3 owns O1.87, O1.107, O1.125–O1.127 and O1.129 and provides independent proof for the other rows.
- W1.4 owns O1.128.

## Integration and timing

Specialist commits the planner and supplies its SHA for Builder's local smoke test if needed. Lead merges the Specialist branch, the Builder branch, Examiner's verification branch when ready, and Lead records under the designated merge lock. Lead will pin the integrated candidate after confirming the deployed entry point has the planner. Merge the pre-gate verification material before pinning when available. Gate results and the closure record follow separately, with no changes to the accepted stage service tree.

Times are relative to the opening HANDOFF. Ledger due +8 min, candidate pin target +45 min, stage timebox +60 min, fix window 10 min, seats reply within 15 min. Use half of the stated request and readiness time limits for engineering targets. Examiner's local fault-seeding budget is four targeted faults or eight minutes, whichever comes first. Preserve time for the acceptance gate.

The opening HANDOFF began at 16:28:34 UTC on 2026-12-15 and its final part posted at 16:28:37 UTC. The initial ledger is due at 16:36:34 UTC. The candidate pin target is 17:13:34 UTC and the timebox ends at 17:28:34 UTC.

## Planner selection for the pinned candidate

The registered comparison required the candidate to pass all compared plan rules and timing limits and reduce loss in more than half the paired quarters. Examiner's comparison at `2d70c81b69796ddc2210a0eb671ef58cf84ebe0a` found that the weighted selector won all five paired quarters, including both largest profiles. Combined loss fell from 652,621,041 to 355,258,500, a 45.6% reduction. Both policies passed the daily legality, slot-fill and immutability checks. The slowest weighted planner call was 11.8 ms. Include W1.5 in the integrated acceptance candidate and verify end-to-end HTTP behavior and timing in the required gate. The full paired evidence is in `verification/s1/planner-comparison.md`.
