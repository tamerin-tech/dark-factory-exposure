# Exposure Stage 4 obligation ledger

Source `/srv/df/b/starfield-buildathon-2026/challenges/exposure/spec/stage-4.md` (5,566 bytes, SHA-256 `fe46c716be02b5615b9f56b8ec45240d63ed9f5eac799b5b5c4983dbae986923`). The [Stage 1](s1-ledger.md), [Stage 2](s2-ledger.md) and [Stage 3](s3-ledger.md) obligations continue subject to the changes below. Stage 4 opened at 14:44:37 UTC on 2026-12-16. There are no carried product gaps.

New work ends at 16:44:37 UTC. Pin at 16:04:37 UTC or after two successive rounds each gain under 2 mean paired quarter-score points. Lead ledger due at 14:52:37 UTC and Examiner audit at 14:59:37 UTC. Reply time is 15 minutes and the blocked gate has one 10-minute fix window. Halved written time limits are 30 s to health, 0.5 s ordinary responses and 5 s resets/imports. Use two fresh pairs in each profile and size for rounds, and two different default pairs plus maximum workload per profile at the gate. Post-acceptance fault testing uses disposable copies and two wall-clock minutes.

## Work split and integration

| Work item | Owner | Files and interface |
| --- | --- | --- |
| W4.1 (#18) | Builder | Merge a pure copy of the accepted Stage 3 product into `stage-4/` before implementation, with tree equality to `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578`. |
| W4.2 (#19) | Builder | `stage-4/core.py`, `history.py`, `storage.py`, `server.py`, `validation.py`, `versions.py`, Dockerfile, RUN.md and API/temporal modules and tests outside W4.3–4. Own O4.1, O4.101–599, O4.601–608, O4.701–899, H4.2–3. |
| W4.3 (#20) | Specialist | `stage-4/policy.py`, `dependency_plan.py`, `tests/test_policy.py` and additional planner-only code or tests if needed. Own O4.609, O4.901–999, H4.4 and H4.7. Keep the existing planner signature and comparison keys. Core supplies freeze-eligible deployment data, all released versions with internal yank state, active advisories and exposures with `accepted_until`. |
| W4.4 (#21) | Specialist | `stage-4/sample.py`, `tests/test_dashboard.py`. Own H4.5–6, preserving the browser and Docker entry point and exercising an acceptance and amendment through the live API. |
| W4.5 (#22) | Examiner | `verification/s4/`. Own H4.8–10 and H4.13. Commit independent checks before implementation inspection, run the isolated exact-revision gate and final offline check from fresh clones. |
| W4.6 (#17) | Lead | `records/`. Own H4.11–12 and H4.14. Keep ledger, score and verdict records, coordinate the exact close and issue the final report after all work. |

Builder merges pure copy, its core, the pinned planner, then the sample. Examiner and Lead evidence can merge separately. The product on the final exact gate contains all four frozen stage folders after Stage 4 closes.

## Continued obligations

All prior specification rows apply unless amended below. [Stage 3 close](s3-close.md)

| Earlier IDs | Stage 4 treatment |
| --- | --- |
| O1.1–2, O1.5 and O1.901–907 | Amended by O4.301–309, O4.401–405 and O4.606–608. Recompute installed and covered state by effective moment. A continuous exposure keeps its opening day while its fix-by follows the advisory's applicable severity. Accepted exposures have no overdue flag or weight during acceptance. |
| O1.3–4, O2.301–304, O3.301–305 | Same eligibility and simultaneous bundle constraints, including the concrete three-package example. O4.609 excludes currently accepted exposures from the closure requirement. Verify actual state only from scans even when a planned upgrade fails by O4.701–702. |
| O1.301–305 and O1.406 | Amended by O4.401–405 for a scan's limited tardiness and by O4.804 for the Stage 3 import floor. All other mutation date checks continue. Accepted late scans do not reduce the highest day. |
| O1.501 and O1.504, O1.506–507 | Existing roles continue with feed advisory amendments and withdrawals, and team/ops acceptance of risk. Own-deployment concealment applies. |
| O1.701–708 | Amended by O4.101–109 and O4.201–204. Advisory records add amendment and withdrawal fields and exploited day can be before the flag request. |
| O1.801–807 and O3.409–412 | Current and historical deployment reads follow effective scan dates and same-date acceptance order, and present last_scan_day is the highest scan date. |
| O1.908–912, O1.1101–1106, O2.109–110, O3.401–406 and O3.408 | O4.301–309, O4.501–504 and O4.606–608 add revised history, a knowledge cutoff and accepted risk. Existing filters, cursor/validation order and daily loss calculations continue with the revised weights. |
| O1.1201–1207 | Amended to cover advisory amendments, withdrawals and acceptances, plus the optional flag `since`. Earlier wire response bytes remain exact. |
| O1.1301–1305, O2.601–603 and O3.501–506 | O4.801–805 add actual Stage 3 imports with new scan and known floors. Keep continued predecessor and native transfer behavior, including direct Stage 1 history and Stage 2's as_of floor. |
| O1.1401–1404, O2.801–804 and O3.601–606 | O4.901 excludes accepted exposures from the Stage 3 baseline ranking and bundle walks. |
| H1.1–14, H2.1–12 and H3.1–12 | Continue archived copies, code and documentation, prior suites, quality, UI and sample, timing, exact acceptance and recorded outcomes. H4.1–14 provide the Stage 4 and final evidence. |

## Amendments, withdrawals and late flags

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O4.1 | The requirements of stages 1 to 3 continue to apply, with the changes below. | Builder | Verify all prior suites with their required donors and exercise amended and unchanged API behavior. |
| O4.101 | `POST /advisories/{advisory_id}/amendments` | Builder | Exercise the exact feed request and 200 response, including authorization and matching path ID. |
| O4.102 | An amendment carries `day` and at least one of `ranges` and `severity`, each as in §7. | Builder | Accept each alone and both together. Reject no change, extra fields, invalid severity and invalid range grammar. |
| O4.103 | From then on, the advisory has the new values. | Builder | Amend multiple times, including one field at a time and repeated same-day edits. |
| O4.104 | `POST /advisories/{advisory_id}/withdrawal` | Builder | Exercise the exact feed request and success body and check its route-specific role and ID errors. |
| O4.105 | A withdrawal carries `day` only. | Builder | Reject extra fields and missing or invalid days. |
| O4.106 | From then on, the advisory exposes nothing. | Builder | Verify current exposures close and pre-withdrawal historical states remain readable. |
| O4.107 | Both take an `Idempotency-Key` as in §12. | Builder | Test missing, scoped and conflicting keys, cached refusals, and replay through restart. |
| O4.108 | Amending, withdrawing or flagging (§7) a withdrawn advisory is `409 withdrawn`. | Builder | Try all three operations against a withdrawn advisory with distinct keys and verify earlier acknowledgments still replay. |
| O4.109 | The advisory record shows its current `ranges` and `severity`, and always carries `amended_day` (the day of its last amendment, or `null`) and `withdrawn_day` (or `null`). | Builder | Compare exact fields at publication, amendment, flag and withdrawal and after import. |
| O4.201 | A flag may carry `since`: the day from which the advisory has been exploited, an integer from 0 to the flag's `day`. | Builder | Test omitted, zero, same-day and earlier valid dates. |
| O4.202 | Anything else is `422 validation_failed`. | Builder | Reject negative, future, missing day and wrong-type since values. |
| O4.203 | A `since` earlier than the advisory's `published_day` is `409 before_publication`. | Builder | Test before and exactly on publication, and validate key and stale-time ordering. |
| O4.204 | The advisory's `exploited_day` becomes `since`; without it, the flag's `day`, as in §7. | Builder | Assert exact flag response and exploit state before and after its effective and known days. |

## Exposures over time and late scans

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O4.301 | Requests are ordered by `day`, and requests with the same `day` by the order the service accepted them. | Builder | Compare cross-date, same-date, repeated and refused requests, including late scans. |
| O4.302 | A deployment runs, at a moment, what its last scan up to that moment reported. | Builder | Insert a late scan between two accepted scans and verify end-of-day deployment states. |
| O4.303 | An advisory has, at a moment, the `ranges` and `severity` of its last amendment up to that moment, or those it was published with. | Builder | Reconstruct successive amendments with versions crossing the applicable ranges. |
| O4.304 | It covers nothing before its publication or after its withdrawal. | Builder | Insert a scan before publication, then withdraw the advisory and check before, on and after its effective events. |
| O4.305 | An exposure of a deployment to an advisory runs from the moment rule 2 starts to hold until the moment it stops. | Builder | Induce a close and reopen via late scans, same-day transitions and range edits. |
| O4.306 | Its `opened_day` is the day of its first moment. | Builder | Verify a late scan can move the opening day and a still-covered amendment preserves the continuous episode. |
| O4.307 | an exposure's `fix_by` is its `opened_day` plus the days §9 gives for the advisory's `severity` on the day read: the highest accepted `day`, or `as_of`. | Builder | Compare all severity tiers and an amendment affecting a continuous exposure at historical and present dates. |
| O4.308 | An open exposure is one that holds now. | Builder | Compare current listing and summary to the effective state after all accepted events. |
| O4.309 | "Reading the past" shows each day as it is known now, including what a late scan received afterwards says about it. | Builder | Read a date before and after accepting a late scan and assert the reconstruction changes. |
| O4.401 | A scan's `day` may be up to 14 lower than the highest accepted `day`. | Builder | Check deltas 0, 13 and 14, with multiple deployments and scan retries. |
| O4.402 | Any lower is `409 stale_time`. | Builder | Check delta 15 and earlier and verify state unchanged. |
| O4.403 | Every other request keeps §3's rule. | Builder | Try older releases, amendments, acceptances, plans and withdrawals and compare exact stale response. |
| O4.404 | A scan with a lower `day` than another scan of the same deployment changes what that deployment runs only until the later scan. | Builder | Confirm insertion affects only the appropriate interval and not the later installed view. |
| O4.405 | `last_scan_day` is the highest `day` among the deployment's scans. | Builder | Check the current deployment and scan reply fields after a late insertion and a same-day replacement. |


## Knowledge, accepted risk and transfer

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O4.501 | `GET /exposures` and `GET /summary` also accept `known` together with `as_of`: a day from `as_of` up to the highest accepted `day`. | Builder | Check equality at both bounds, gap days, and ordinary and known history results. |
| O4.502 | Anything else, or `known` without `as_of`, is `422 validation_failed`, checked after `as_of`. | Builder | Exercise malformed, past, future, and standalone known, and priority with an invalid as_of and pagination. |
| O4.503 | With `known`, the response shows day `as_of` as the service knew it at the end of day `known`: | Builder | Compare exact state before and after the knowledge day, including an exploit learned later and earlier effective scan. |
| O4.504 | as if the only requests made were those it accepted before it first accepted a request with a `day` greater than `known`. | Builder | Create the cutoff via an accepted mutation on a later day. Accept an earlier-effective scan afterward and confirm the recorded cutoff excludes it. Verify a refused future mutation does not create a cutoff. |
| O4.601 | `POST /acceptances` | Builder | Exercise the exact success response and route authorization for an owning team and ops. |
| O4.602 | `until` is a day, at least `day`. | Builder | Test same-day and later acceptance and reject invalid and earlier dates. |
| O4.603 | An unknown deployment, or another team's to a team, is `404 not_found`. | Builder | Compare hidden other-team and unknown identifiers with a valid body and role. |
| O4.604 | An advisory to which the deployment has no open exposure, including an unknown one, is `409 not_exposed`. | Builder | Accept a currently exposed pair, refuse a closed or withdrawn exposure and a missing advisory. |
| O4.605 | An acceptance is idempotent as in §12. | Builder | Check scoped keys, byte-exact replies, refusals, body conflicts, and 50-way races. |
| O4.606 | An exposure is **accepted** on a day when an acceptance of its deployment and advisory has `from` at most that day and `until` at least that day. | Builder | Verify inclusive endpoints, gaps, and continuity of a pair's acceptance if its exposure closes and reopens. |
| O4.607 | Every exposure record carries `accepted_until`: the highest `until` among the acceptances covering the day read, or `null`. | Builder | Check overlapping intervals and exact current, as_of and known appearances. |
| O4.608 | On a day it is accepted, an exposure is not `overdue` and its weight (§11) is 0. | Builder | Recompute exposure flags and risk, verify an accepted exposure still counts as open, and restore weight after expiry. |
| O4.609 | Rule 4 does not count an exposure accepted on the plan's day. | Specialist | Prove underfill against a complete legal bundle reference, excluding accepted exposure targets. |
| O4.701 | A team may fail to carry out an upgrade of a plan. | Builder | Run a quarter with equivalent accepted plans and failed executions and verify the service follows the scans it receives. |
| O4.702 | The deployment then runs what it ran before, and the scanner reports a change only when there is one (§8). | Builder | Observe plan ledger, actual inventory and exposure on a failed day, plus a later successful scan. |
| O4.801 | `POST /_test/import` also accepts a document exported by the stage-3 service. | Builder | Import genuine frozen Stage 3 bytes into Stage 4. |
| O4.802 | Its advisories were never amended or withdrawn, there are no acceptances, and the quarter continues from where the export left it. | Builder | Check upgraded field defaults, preserved history and dependencies, and resume the quarter. |
| O4.803 | A response completed before the export is repeated exactly as it was. | Builder | Compare old successes and refusals byte for byte after direct Stage 3 import and restart. |
| O4.804 | After such an import, a scan dated before the highest `day` the document records is `409 stale_time`, | Builder | Reject one day before the Stage 3 donor's highest accepted day even inside 14, then accept on boundary with a new key. |
| O4.805 | and `known` must also be at least that day; earlier is `422 validation_failed`. | Builder | Check earlier, equal and later known values, retain permitted original as_of history and verify persistence through native transfer and restart. |

## Starting policy

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O4.901 | The policy of stage 3 applies, with every open exposure accepted on the plan's day left off the list. | Specialist | Compare the exact starting policy to its independent Stage 3 reference filtered for accepted exposures, including grouped and simultaneous closures. |

## Factory requirements

| ID | Requirement | Owner | Proving check |
| --- | --- | --- | --- |
| H4.1 | Merge a pure copy of accepted Stage 3 before product branches and preserve its tree, the earlier trees and protected root files. | Builder | Verify copy ancestry and all four tree hashes at the gate and final main. |
| H4.2 | Ship a standalone Stage 4 Docker folder with a digest-pinned base and pinned dependencies, code map and RUN.md for clean start, all tests, baseline and Docker-only sample. | Builder | Follow the documented commands with an empty cache and a standalone clone folder. |
| H4.3 | Commit colocated tests and meet prior quality, timing, capacity, durability and no-credential-logging requirements. | Builder | Exercise maximum retained temporal data, 50 concurrent requests, both modes and hard recovery under resource and runtime network limits. |
| H4.4 | Ship the selectable Stage 4 starting policy with deterministic count-based candidate work and exact output validation or fallback. | Specialist | Check accepted exclusions, dependency legality, target eligibility and candidate fallback. |
| H4.5 | Preserve required dashboard states, literal content, keyboard and pointer interaction, focus, loading and recovery. | Specialist | Use multiple widths, screenshots and stale-response fixtures against packaged assets. |
| H4.6 | Keep one Docker-only sample loader and dashboard access instructions with representative Stage 4 data. | Specialist | Run the documented command and verify sample amendment and acceptance via HTTP. |
| H4.7 | Pre-register fresh paired rounds across every profile at default and maximum size. Compare against the baseline and current winner. Pin by time or the two-round mean-score condition. | Specialist | Record legality, per-pair loss/score, peak time and promotion decisions. |
| H4.8 | Commit independent verification before implementation review and run current and prior contract, capacity, transfer, browser and quality checks. Compare seeded faults after acceptance. | Examiner | Verify committed suite ancestry, retained state, restart and seed-fault outcomes in disposable copies. |
| H4.9 | Gate the exact integrated revision from a fresh clone in the prescribed isolated modes, every suite's weighted file pass rate at least 0.5, and expected offline output. | Examiner | Use suites 1 and 4 with Stage 3, suite 2 with Stage 1, suite 3 with Stage 2, or the authorized final repo mode, with exact reports. |
| H4.10 | Run at least two fresh default paired quarters per profile after pin and maximum workload in each profile. | Examiner | Match fresh seeds, start/candidate loss, score, audit, timing and projected scale. |
| H4.11 | Keep the current, inherited and checker-derived obligation ledger, and record evidence and gaps by stable ID. | Lead | Verify source quotes and audit; compare counts and results before close. |
| H4.12 | Commit and post Stage 4 close for the exact accepted revision with product tree, named results, scores, coverage, verdicts, carry-forward and time used. | Lead | Match exact accepted gate and frozen trees on main. |
| H4.13 | Run the named offline checker from a separate fresh clone of final main after stage close records, with only the expected room-file report. | Examiner | Record exact output and exit, revision and all frozen trees. |
| H4.14 | Once all seats finish and final offline check agrees, commit the final four-stage report and post it to every seat as the last room message. | Lead | Verify evidence on main and final chat delivery. |

No checker-derived requirements or Stage 4 verdicts at opening.


## Examiner audit amendments

Examiner audited all 49 specification rows and 14 house rows in [verification/s4/ledger-audit.md](../verification/s4/ledger-audit.md) at `db39f30cd451459be6422ff63bfeb2c45f08c0dc`. The independent suite `b15cef80494f91f6cd9b1e01dce18c088a6ad1a3` predates product inspection. The gate repeats exact tree and pure-copy checks, including the copy's 18 additions.

- O4.101–109 and O1.406, O1.1201–1207 exercise each amendment shape, role and path priority, replay before stale or withdrawn state, and withdrawal precedence on an advisory already flagged.
- O4.201–204 compare ordinary and known histories across late exploit discovery. A refused future request neither raises the highest accepted day nor creates a knowledge cutoff.
- O4.301–309, O4.401–405 and O3.409–412 cover event order, same-day rescans, late boundary 14 versus 15, current high scan day, exact historical spelling and all severity tiers.
- O4.501–504 confirm the first accepted later-day request cuts off recording order even if a subsequent scan has an earlier effective day. Check bounds and validation priority with paging, filters and current caller scope.
- O4.601–609 and O1.1101–1106 verify inclusive overlapping acceptances, maximum accepted_until, continuity through reopen, retained open/exploited counts, and zero overdue and weight while accepted. Exercise scoped 50-way conflicts and replay after SIGKILL.
- O4.609 and O4.901 permit a package with an accepted exposure to support a legal bundle closing another unaccepted exposure. Check the concrete Stage 3 bundle and the 30-package ring.
- O4.801–805 preserve all genuine predecessor and native archive behavior. Stage 3 donor scan and known floors coexist with any inherited Stage 2 as_of floor. Exercise an intermediate Stage 3 import of Stage 2 so the two floors differ, and confirm direct Stage 1 ordinary history survives.
- H4.7 and H4.10 use Standard, Shared, Staggered and Interrupted at the profile-specific largest size and default. The gate verifies 24 audited HTTP runs with fresh post-pin seeds, including ordered known-prefix reads. Capture raw losses, scores and latency per profile.
- H4.8–14 include isolated verification across all four suites, continued browser and sample load, disposable fault catches and the final separate fresh-main offline check after the close record.
