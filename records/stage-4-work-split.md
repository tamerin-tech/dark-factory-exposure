# Stage 4

- stage-1.md (14,284 bytes), SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5`
- stage-2.md (10,527 bytes), SHA-256 `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8`
- stage-3.md (5,327 bytes), SHA-256 `228908b55ac0d330fd1d553bf01548bc2d7ddd82104d1092a37f863c3cf9119b`
- stage-4.md (5,566 bytes), SHA-256 `fe46c716be02b5615b9f56b8ec45240d63ed9f5eac799b5b5c4983dbae986923`

Stage 4 opened 2026-12-15 18:13:21 UTC. Ledger due 2026-12-15 18:25:21 UTC, candidate pin target 2026-12-15 19:38:21 UTC, timebox ends 2026-12-15 20:13:21 UTC.

## Stage 4 work split

Start from main `bfb4f60dba1a0add5bf484c739838adaf4d8dac4`. Lead's mechanical copy `07fedf5f8bef6d039d5c3281dc6502fb14e9d05a` made stage-4/ identical to the accepted Stage 3 service tree `61db27967647937bf469d16085705de220fa4e53` before extensions. In each own worktree, merge this baseline under the prescribed lock using git merge --no-ff --no-edit bfb4f60dba1a0add5bf484c739838adaf4d8dac4.

| Item | Owner | Writable paths | Obligations and proof |
| --- | --- | --- | --- |
| W4.1 | Builder | stage-4/ except temporal.py | Continue applicable prior behavior. Implement advisory amendments, withdrawal and late reported exploitation, late scans, corrected and prior-knowledge HTTP reads, accepted risk and plan input filtering, Stage 3 snapshot import and floors, exact cached replies, durable restart and Docker deliverables. Integrate the pure timeline helper and pass representative HTTP, migration and host suites 1–4. |
| W4.2 | Specialist | stage-4/temporal.py | Implement pure event-time and acceptance-order helpers for episode openings, recorded knowledge cutoffs, and acceptance interval projection. Prove same-day order, accepted-prefix filtering, gaps, late scan supersession, withdrawal and interval boundaries with an independent small oracle. Benchmark full-volume integration inputs without altering the service contract. |
| W4.3 | Examiner | verification/s4/ | Audit the ledger and freeze independent temporal, acceptance, migration and interrupted-upgrade cases. Gate the exact integrated revision from a fresh clone including earlier suites, browser, supplied simulator profiles, and Offline. Final main Offline is a separate post-closure verification. |
| W4.4 | Lead | records/ | Record obligations, disjoint integration, exact revision closure and final report. The Stage 4 baseline copy is already integrated. |

## Interfaces

- temporal.knowledge_cutoff(day_advances, known) returns the exclusive acceptance sequence of the first successful mutation dated after known, or None if the accepted history has no such mutation. day_advances is indexable, with (event_day, accepted_sequence) in strictly increasing event_day order. It contains the first accepted write for each newly reached high day. Accepted sequence is an increasing integer in acceptance order, with gaps allowed.
- temporal.exposure_start(scan_moments, advisory_moments, *, day, stop_before=None) returns the opened_day of an exposure open at the end of day, or None. The sequences are sorted by (event_day, accepted_sequence). Scan rows are (event_day, accepted_sequence, canonical installed version key or None when absent) for the deployment and package. Advisory rows are (event_day, accepted_sequence, tuple of (canonical introduced key or None, canonical fixed key or None) intervals, or None for withdrawn). Before publication and before the first scan the corresponding value is absent. Consider only rows with event_day at most day and sequence strictly below stop_before when that cutoff is present. In the resulting event-time sequence, retain the original opening through changes that leave the exposure open.
- temporal.accepted_until(acceptances, *, day, stop_before=None) returns the greatest end day of an interval covering day, or None. Each input is (from_day, until_day, accepted_sequence). Respect the same exclusive cutoff and inclusive interval endpoints. All helpers are pure and leave their inputs intact.
- Builder owns journal order, timeline construction, routing and durable projections. Current and corrected as_of views use the full accepted history. known restricts the view to an accepted prefix before evaluating effective days. Preserve the inherited as_of floor and the separate Stage 3 import limits for scans and known. At read time use the advisory severity for fix_by and exclude accepted exposures from overdue and risk while retaining their open records.
- Keep the Stage 3 planner contract and dependency checks. Builder supplies it open exposures excluding accepted ones on the plan day. Subsequent scanner reports remain authoritative when a deployment applies none, some or all of a plan. Keep queued or prepared response replay unchanged on disk and across earlier-service imports.

## Integration and timing

Specialist publishes temporal.py for Builder to integrate. Lead merges disjoint component, service and verification deliveries under the merge lock, then pins the integrated candidate for Examiner. Stage 1–3 service trees remain fixed. Carry forward earlier behavior, exact response and historical-floor checks, and the absence of an emitted held score. The Stage 3 timing finding was resolved before its pin.

Stage 4 timebox is 120 minutes from part 1. Ledger due +12 minutes, candidate pin target +85 minutes, fix window 10 minutes, and reply time 15 minutes from the final part. Use half the written time limits as engineering targets. The local fault-seeding budget is four faults or fifteen minutes.

Host iteration from /srv/df/a/starfield-buildathon-2026 uses --build /srv/df/a/band-work/wt/builder/stage-4 --implementation-stage 4 --previous-build /srv/df/a/band-work/result/stage-3 --stages 1 2 3 4. Isolated acceptance uses clone stage-4 with clone stage-3 for --stages 1 4, clone stage-1 for --stages 2, and clone stage-2 for --stages 3, each in its own run. Use unique /srv/df/a/band-work/checks folders and detached log and status paths. The complete lock commands and retry rule follow below. Keep task materials read-only during Python runs.


## Obligation allocation

- W4.1 owns O4.3–O4.16, O4.24–O4.32, O4.34–O4.38, O4.41–O4.42 and O4.44–O4.48.
- W4.2 owns O4.17–O4.23, O4.33 and O4.39–O4.40.
- W4.3 owns O4.43 and O4.49–O4.52 and supplies independent proof for the integrated service.
- W4.4 owns O4.1–O4.2 and O4.53–O4.54.
