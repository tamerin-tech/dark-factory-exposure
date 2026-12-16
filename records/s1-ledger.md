# Exposure Stage 1 obligation ledger

Source `/srv/df/b/starfield-buildathon-2026/challenges/exposure/spec/stage-1.md` (14,284 bytes, SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5`). O rows quote the source with line wraps folded and split by testable clause where one sentence defines several behaviors. API examples are evidence for the associated endpoint rows. Stage 1 has no prior obligations. Rows are open until the Examiner records evidence or a gap.

The stage opened at 11:16:53 UTC on 2026-12-16. The objective pin is at 11:56:53 UTC or the second successive round with a gain under 2 score points. New work ends at 12:16:53 UTC, with one 10-minute fix window after a blocked close gate. Ledger due 11:24:53 UTC and audit due 11:31:53 UTC. The response margin is half each written time limit. Two fresh paired quarters per profile are required for the close record. After acceptance, fault seeding gets two wall-clock minutes in disposable copies.

## Work split

| Work item | Owner | Files | Obligations and interface |
| --- | --- | --- | --- |
| W1.1 | Builder | `stage-1/Dockerfile`, `RUN.md`, `server.py`, `core.py`, `tests/test_service.py` and other necessary local service files outside W1.2 | API, durable state, transfer, exposure lifecycle, plan wrapper and risk summary. Core calls `policy.choose_upgrades(day, slots, deployments, releases, advisories, exposures, *, policy)` with read-only lists of public record dictionaries. It receives upgrade dictionaries, and selects policy with `EXPOSURE_POLICY`. |
| W1.2 | Specialist | `stage-1/policy.py`, `stage-1/tests/test_policy.py` | Candidate and selectable starting policy, output validation and fallback, pre-registered paired rounds. A planner returns deployment ID, package and version, and uses no wall time, filesystem or network. |
| W1.3 | Examiner | `verification/s1/` | Independent API, persistence, capacity, timing and simulator verification, then the exact-revision fresh-clone gate and audit. |
| W1.4 | Lead | `records/` | Ledger, work split, pin, verdict rulings, carry-forward and close record. |

Examiner and Lead records can merge when ready. Specialist delivers to Builder. Builder merges Specialist into its branch, rechecks and merges the product to main. Lead then names the exact integrated gate revision.

## Scope and delivery

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O1.1 | What a deployment runs is what its latest scan reported. Nothing else changes it. | Builder | Inspect the deployment before and after each non-scan mutation, including the plan, then submit a replacement scan. |
| O1.2 | A deployment is exposed to an advisory exactly while it runs the advisory's package at a version inside one of the advisory's ranges. | Builder | Compare exposure listing to the intersection of installed packages and advisory ranges after publication and scans. |
| O1.3 | A plan upgrades only deployments whose windows include the plan's day, only packages the deployment runs, and only to a released version newer than the one it runs. It makes at most `slots` upgrades and at most one per deployment and package. | Specialist | Validate every generated upgrade against inventory, releases, windows, slots and pair uniqueness. |
| O1.4 | A plan makes fewer than `slots` upgrades only when no further upgrade allowed by 3 would close an open exposure. | Specialist | Enumerate remaining legal deployment-package pairs and releases when a plan stops under capacity. |
| O1.5 | An exposure's fix-by day is set when the exposure opens and never changes. | Builder | Observe the same deadline across in-range version scans and configuration changes. |
| O1.6 | Days are integers and all arithmetic is exact. | Builder | Boundary-date and integer risk fixtures, including large accepted days. |
| O1.7 | Teams and deployments all exist before they can be referenced. | Builder | Reject unknown teams and deployments with the specified validation or path result. |
| O1.8 | Only the HTTP API is required. | Builder | Exercise all deliverable behavior through HTTP. |
| O1.9 | Source code, API documentation and schemas from existing products in this domain must not be used. | Builder | Review source provenance and dependency map. |
| O1.10 | The following apply to all operations, including concurrent requests and retries: | Builder | Recheck invariants through simultaneous requests and a repeated request after recovery. |
| O1.201 | Deliver an HTTP service, a `Dockerfile` and a `RUN.md` with a command that builds and starts the service without manual setup. | Builder | Follow RUN.md verbatim in a clean clone and confirm health. |
| O1.202 | The submitted `Dockerfile` is built, the resulting image is started with `-e PORT=<port>` and a port mapping, and only its HTTP behaviour is exercised. | Builder | Run the built image with a nondefault PORT in an isolated harness run. |
| O1.203 | Runtime networking has no outbound access. | Builder | Run the delivered API on the isolated harness network. |
| O1.204 | 2 vCPU | Builder | Apply the published CPU cap during full-size tests. |
| O1.205 | 3 GiB | Builder | Apply the published memory cap during full-size tests. |
| O1.206 | 60 s | Builder | Measure from container start to the first healthy response, with a 30 s margin target. |
| O1.207 | up to 50 in flight | Builder | Synchronize 50 requests with duplicates and conflicting mutations. |
| O1.208 | up to 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment and 180 days | Builder | Exercise the largest published data dimensions. |
| O1.209 | 1 s (10 s for `POST /_test/reset` and `POST /_test/import`) | Builder | Time each operation at the stated scale using 0.5 s and 5 s margin targets. |
| O1.210 | available during `docker build`, **none at run time** | Builder | Clean image build followed by an isolated execution with no egress. |
| O1.211 | kept across a restart of the container | Builder | Restart the container on the same disk. |
| O1.212 | State survives a restart of the container, including one that gives the process no chance to shut down: every response the service has sent stays true after it. | Builder | Hard-kill after successful and refused responses, restart, and verify state plus retries. |

## Validation, runtime and callers

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O1.301 | Every request that changes state carries `day`, an integer 0 or more. | Builder | Omit day and try negative, Boolean, fractional, string and null days on each ordinary mutation. |
| O1.302 | The service takes the day from the request and never from its own clock. | Builder | Use a synthetic day sequence independent of real time. |
| O1.303 | A request whose `day` is lower than the highest `day` the service has accepted is refused with `409 stale_time`, changing nothing. | Builder | Submit lower-day valid mutations and compare export and reads before and after. |
| O1.304 | The highest accepted `day` rises only with a `200` or `201` response. | Builder | Follow high-day refusals with a lower but current mutation and inspect the summary. |
| O1.305 | A day `d` is in a deployment's windows when `d mod 7` is one of its `windows`. | Builder | Verify window wrap across successive weeks through the HTTP planner. |
| O1.306 | A version is `MAJOR.MINOR.PATCH`: three non-negative integers of at most 9 digits each, separated by dots, with no leading zero (`0` itself is allowed) and nothing else. | Builder | Try field limits, extra components, signs, leading zeros, whitespace and trailing newlines. |
| O1.307 | Versions compare component by component, as numbers: `1.10.0` is newer than `1.9.0`. | Builder | Test numeric ordering through advisory boundaries and upgrade legality. |
| O1.308 | Any other text where a version is expected is `422 validation_failed`. | Builder | Exercise releases, scan versions and both endpoints of advisory ranges. |
| O1.309 | A range is `{"introduced": <version or null>, "fixed": <version or null>}`. | Builder | Exercise missing, extra, malformed and null range fields. |
| O1.310 | A version `v` is inside it when `introduced` is null or `v` is at least `introduced`, and `fixed` is null or `v` is older than `fixed`. | Builder | Check inclusive introduction, exclusive fixed version and two unbounded edges. |
| O1.311 | When both are versions, `introduced` is older than `fixed`. | Builder | Reject equal and descending range limits. |
| O1.312 | A package name matches `^[a-z0-9][a-z0-9-]{0,63}$`. | Builder | Check pattern, cardinality, case and trailing newline across package fields. |
| O1.313 | Ids (`team_id`, `deployment_id`, `advisory_id`) match `^[A-Za-z0-9_.:-]{1,64}$`. | Builder | Check boundary IDs and invalid characters, including final newline. |
| O1.314 | Wherever names or ids give an order, they compare as strings, character by character. | Builder | Compare mixed byte-order IDs and names at sort and page boundaries. |
| O1.401 | `GET /health` returns `200` once the service is ready. | Builder | Poll health while starting the service with the requested PORT. |
| O1.402 | Errors are `{"error": {"code": "<code>", "message": "<text>"}}` with the status given in this document. | Builder | Assert exact error shape, code and HTTP status for each rejection class. |
| O1.403 | A malformed body, a missing field, a wrong type or a value out of range is `422 validation_failed`. | Builder | Check malformed JSON and isolated field faults at each depth. |
| O1.404 | A request body, or an object inside it, with a field that is not named for it is `422 validation_failed`. | Builder | Insert one unexpected field per object depth, preserving all other fields. |
| O1.405 | An unknown id in a path is `404 not_found`. | Builder | Use known allowed callers with unknown deployment and advisory paths. |
| O1.406 | A request is checked in this order, and the first failure is the response: the token, what the caller may do, the ids in the path, the body, a repeated key (§12), `stale_time` (§3), then the state the request needs. | Builder | Send each error alone and in pairs, and assert the first result. |
| O1.407 | `POST /_test/reset` replaces all state with the body below and returns `204`. | Builder | Populate every state family, reset with distinct seed data, then verify each old family was cleared. |
| O1.408 | An invalid body is `422 validation_failed` and changes nothing. | Builder | Compare export and observable state around invalid resets. |
| O1.409 | Ids and tokens are unique non-empty strings. | Builder | Reject empty, non-string and duplicate reset IDs and tokens. |
| O1.410 | `criticality` is an integer from 1 to 5. | Builder | Boundary and wrong-type reset cases. |
| O1.411 | `windows` is a non-empty list of distinct integers from 0 to 6. | Builder | Reject empty windows, duplicates and invalid member types or values. |
| O1.412 | Every deployment's `team_id` is a listed team. | Builder | Attempt a reset with an orphan deployment. |
| O1.413 | After a reset the highest accepted `day` is 0 and there are no releases, advisories, scans or plans. | Builder | Assert summary day, empty data and first usable idempotency keys after reset. |
| O1.501 | Every endpoint except `/health` and the `/_test/` endpoints requires `Authorization: Bearer <token>`. | Builder | Sweep every method and endpoint with, and without, the bearer header. |
| O1.502 | A missing or unknown token is `401 unauthenticated`. | Builder | Send missing and unrecognized authorizations. |
| O1.503 | A token that is known but not allowed to make the call is `403 forbidden`. | Builder | Exercise the full role-to-endpoint access matrix. |
| O1.504 | publish releases and advisories; flag an advisory exploited | Builder | Only the feed role can invoke each feed mutation. |
| O1.505 | report scans | Builder | Only the scanner role can replace deployment inventory. |
| O1.506 | read its own deployments and their exposures | Builder | Team reads only its own inventory and open exposures. |
| O1.507 | ask for plans; change deployments; give new tokens; read every deployment, exposure and advisory, and the summary | Builder | Ops role covers its complete authorization table. |
| O1.508 | Another team's deployment is `404 not_found` to a team, not `403`. | Builder | Compare missing and other-team deployment responses. |
| O1.509 | Ops gives the feed, the scanner or a team a new token. | Builder | Rotate each supported caller through `POST /tokens`, checking status and response. |
| O1.510 | The body names exactly one of `role`, `feed` or `scanner`, and `team_id`; anything else is `422 validation_failed`. | Builder | Verify one selector, no extra fields and feed, scanner and team inputs as specified. |
| O1.511 | An unknown team is `404 not_found`. | Builder | Rotate using an unknown team ID. |
| O1.512 | A token that any caller holds or has held is `409 token_taken`. | Builder | Try current and historical tokens across roles. |
| O1.513 | From then on the caller's old token is unknown and the new one acts as that caller. | Builder | Verify old token gives 401, new token preserves role and scope. |
| O1.514 | The answer does not repeat the token. | Builder | Assert the success response contains only allowed public selectors and day. |


## Releases, advisories, deployments and exposures

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O1.601 | `POST /releases` | Builder | Submit the §6 example and assert 201 with the canonical release fields. |
| O1.602 | A package exists once it has a release. | Builder | Attempt a scan before and after the first release. |
| O1.603 | Releasing a package and version that are already released is `409 already_released`. | Builder | Repeat the same package and version under a fresh idempotency key. |
| O1.701 | `ranges` holds 1 to 10 ranges. | Builder | Exercise 0, 1, 10 and 11 valid ranges and mixed range validation. |
| O1.702 | `severity` is an integer from 0 to 100 and `likelihood` an integer from 0 to 1,000 (per mille). | Builder | Check both included limits, exclusions and wrong types independently. |
| O1.703 | The package need not have a release yet. | Builder | Publish an advisory before any release for its package. |
| O1.704 | A known `advisory_id` is `409 already_exists`. | Builder | Publish a second advisory with the same ID under a new key. |
| O1.705 | Accepted: `201` with | Builder | Assert the §7 advisory response, including published_day and null exploited_day. |
| O1.706 | `POST /advisories/{advisory_id}/exploited` | Builder | Submit the §7 flag example and verify 200 with the accepted day. |
| O1.707 | An advisory already flagged is `409 already_exploited`. | Builder | Flag the same advisory twice under distinct keys. |
| O1.708 | `GET /advisories/{advisory_id}` (ops) returns `{"advisory": {...}}`. | Builder | Read the published advisory before and after the exploited flag. |
| O1.801 | `POST /deployments/{deployment_id}/scans` | Builder | Submit the §8 scan example and assert 200 with a deployment record. |
| O1.802 | The list replaces everything the deployment runs; an empty list means it runs nothing. | Builder | Replace a populated scan with a subset and then an empty scan. |
| O1.803 | A package listed twice is `422 validation_failed`. | Builder | Repeat a package with identical and differing versions, preserving prior scan. |
| O1.804 | A package and version that have not been released is `409 unknown_release`. | Builder | Reject unknown packages and known packages at unknown versions. |
| O1.805 | `GET /deployments/{deployment_id}` | Builder | Read as an owning team and as ops, asserting the §8 response fields. |
| O1.806 | `packages` is in package order. | Builder | Submit an unsorted scan and check both write and read responses. |
| O1.807 | `last_scan_day` is `null` before the first scan. | Builder | Observe before and after the first scan. |
| O1.808 | `POST /deployments/{deployment_id}/changes` | Builder | Submit the §8 change example and assert 200 with the updated record. |
| O1.809 | A change carries `day` and at least one of `criticality` and `windows`, each as in §4. | Builder | Check each optional field alone, both, neither and malformed values. |
| O1.810 | From the change's `day` on, the deployment has the new values: its record, its weights (§11) and the plans asked for after the change (§10) use them. | Builder | Check changed read, risk total and next plan with controlled windows and criticality. |
| O1.811 | A change does not move the fix-by day of an exposure already open. | Builder | Change both deployment attributes and compare the exposure deadline. |
| O1.812 | The scanner reports a deployment on the first day it sees a change in what it runs. What runs changes when a team carries out an upgrade from a plan, and when a team deploys on its own. | Builder | Exercise simulator scan sequences for planned upgrades and unsolicited changes. |
| O1.901 | An exposure is one deployment exposed to one advisory (§1, rule 2). | Builder | Exercise several deployments and overlapping ranges without duplicate pairs. |
| O1.902 | It opens on the day rule 2 starts to hold, through a scan or through the advisory's publication, and closes on the day it stops holding. | Builder | Test both scan/publication orderings and a closing scan. |
| O1.903 | An exposure that closes and later holds again is a new exposure. | Builder | Reopen a pair and check the new opening day and deadline. |
| O1.904 | `version` is the version the deployment runs. | Builder | Scan a second affected version and check version changed while opening day stayed fixed. |
| O1.905 | `fix_by = opened_day + 7` for `severity` 90 or more, `+ 30` for 70 to 89, `+ 90` for 40 to 69 and `+ 180` below 40. | Builder | Verify both sides of all severity thresholds. |
| O1.906 | `exploited` is true once the advisory has an `exploited_day`. | Builder | Flag a published advisory and observe each matching open exposure. |
| O1.907 | `overdue` is true when the highest accepted `day` is greater than `fix_by`. | Builder | Check day before, on and after the deadline without changing the exposure. |
| O1.908 | `GET /exposures` returns `{"exposures": [...], "has_more": bool}`: the open exposures in `deployment_id` order, then `advisory_id`. | Builder | Check response shape, compound order and exact-boundary has_more. |
| O1.909 | A team sees only its own deployments' exposures; ops sees all. | Builder | Compare a mixed-team result to each individual team result. |
| O1.910 | Optional query parameters: `deployment_id` (only that deployment's), `limit` (1 to 500, default 100) and `after` (`<deployment_id>/<advisory_id>`: the list continues with the exposures that sort after it). | Builder | Exercise filters, default and max limits, cursor ordering and empty tail. |
| O1.911 | A `deployment_id` that is unknown, or is another team's to a team, is `404 not_found`. | Builder | Check unknown and cross-team filters under the correct role. |
| O1.912 | A `limit` outside its range or an `after` that is not two ids joined by `/` is `422 validation_failed`. | Builder | Exercise malformed query limits and cursors at boundaries. |

## Plans, risk, retries and transfer

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O1.1001 | `POST /plans` | Builder | Submit the §10 request and assert 201 with exact plan fields and upgrade shape. |
| O1.1002 | `slots` is an integer from 0 to 1,000. | Builder | Exercise both inclusive limits, negative, too-large and wrong-type values. |
| O1.1003 | The plan follows rules 3 and 4 of §1. | Builder | Compare the HTTP wrapper's output with O1.3 and O1.4 validation. |
| O1.1004 | There is one plan per day: asking for a plan for a day that already has one is `409 already_planned`. | Builder | Submit competing plan requests on one day with different keys, then a next-day request. |
| O1.1005 | An upgrade closes an exposure when the advisory's ranges do not contain the upgrade's version. | Builder | Apply simulator upgrades over overlapping or discontinuous ranges and compare scans. |
| O1.1006 | A plan changes nothing a deployment runs (§1, rule 1). | Builder | Read before and after a plan, then after its scan. |
| O1.1007 | Each deployment's team carries out the plan's upgrades for it on the plan's day, and the scanner reports the result (§8). | Builder | Run a quarter and audit without advancing inventory ahead of a scanner report. |
| O1.1101 | An open exposure's **weight** on day `d` is | Builder | Verify the exact §11 formula, each factor independently and all combined. |
| O1.1102 | with the criticality the deployment has on day `d` (§8). | Builder | Check weight and summary before and after a criticality change. |
| O1.1103 | `GET /summary` (ops) returns the fleet as of the highest accepted `day`: | Builder | Assert the exact §11 response shape and values for a controlled fleet. |
| O1.1104 | `exploited_open` counts open exposures whose `exploited` is true. | Builder | Include flagged closed, flagged open and unflagged open exposures. |
| O1.1105 | `risk` is the sum of the weights of the open exposures on that day. | Builder | Recompute weights independently from API reads over a mixed fleet. |
| O1.1106 | A quarter's **loss** is the sum, over its days, of the weights of the exposures that hold once that day's plan has been carried out. | Builder | Use the simulator audit and recompute a short hand-derived daily sequence. |
| O1.1201 | `POST /releases`, `POST /advisories`, `POST /advisories/{id}/exploited`, `POST /deployments/{id}/scans`, `POST /deployments/{id}/changes`, `POST /tokens` and `POST /plans` require an `Idempotency-Key` header of 1 to 200 characters; a missing or invalid one is `422 validation_failed`. | Builder | Test missing, empty, limit length and one past the limit on each route. |
| O1.1202 | Keys are scoped to the caller, not to its token: a caller keeps its keys when it gets a new token. | Builder | Rotate a caller, repeat a prior accepted mutation under the new token, and use the same key as a different caller. |
| O1.1203 | Repeating a request with the same key and the same body returns the first response again, status and body, and changes nothing: no second release, advisory, scan, change or plan. | Builder | Compare response bodies and statuses, and count one durable effect on simultaneous and delayed duplicate requests. |
| O1.1204 | That includes a first response that was a refusal. | Builder | Repeat a state refusal after intervening valid changes would otherwise make it succeed. |
| O1.1205 | The same key with a different body or on a different path is `409 idempotency_key_reuse`. | Builder | Reuse a valid key with one changed body field, then on a different known path. |
| O1.1206 | A repeat is recognised before the `stale_time` check, so a retry of an earlier request still returns its response. | Builder | Repeat a success and refusal after raising the accepted day. |
| O1.1207 | A repeat is recognised after a restart of the container (§2). | Builder | Hard-kill and restart, then repeat a past success and past refusal. |
| O1.1301 | `GET /_test/export` returns a JSON document from which `POST /_test/import` restores the service: the teams, deployments and tokens of the reset, every release, advisory, scan, change, new token, exposure and plan, the highest accepted `day`, and the completed responses of §12. | Builder | Transfer a state with every named family from one instance to another, including prior responses. |
| O1.1302 | A successful import returns `204`. | Builder | Import a valid export and verify the empty success response. |
| O1.1303 | After an import, the service behaves as the exporting one would have. | Builder | Continue both instances with identical operations and compare responses and future reads. |
| O1.1304 | The format of the document is the service's own. | Builder | Test the service's export/import pair through the public endpoints. |
| O1.1305 | An import of a document the service did not produce is `422 validation_failed` and changes nothing. | Builder | Import an arbitrary or malformed document and compare state before and after. |
| O1.1401 | For a plan, list each open exposure on a deployment whose windows include the plan's day and which some released version newer than the one the deployment runs would close. | Specialist | Verify baseline eligibility on closed windows, missing fixes and disjoint ranges. |
| O1.1402 | Rank them by weight on that day, highest first; on a tie, the lower `deployment_id`, then the lower `advisory_id`. | Specialist | Construct equal-weight and varying-weight baseline sequences. |
| O1.1403 | Take them in order: if the plan has no upgrade yet for that deployment and package, add one to the oldest released version newer than the one the deployment runs that lies outside every range of that advisory. | Specialist | Check one upgrade per pair and oldest valid release across multiple advisories and ranges. |
| O1.1404 | Stop when the plan has `slots` upgrades or the list ends. | Specialist | Verify exact capacity and list-exhaustion stops under the baseline. |
| O1.1405 | How well a quarter went is its loss (§11). A service that plans better than this policy ends the same quarter with a lower one. | Specialist | Compare baseline, candidate and winner using paired fresh quarters per profile. |

The §14 policy is a spec-defined starting point. H1.5 requires the factory to ship it as a selectable baseline.

## Factory requirements

| ID | Requirement | Owner | Proving check |
| --- | --- | --- | --- |
| H1.1 | Ship a standalone `stage-1/` folder with Dockerfile, RUN.md, source and a short code map. Pin dependencies and base image digests. | Builder | Inspect the folder and test from a fresh standalone copy. |
| H1.2 | From Stage 2, RUN.md gives one Docker-only command that loads representative sample data and tells a reviewer how to open the page. | Builder | Carry forward into Stage 2. |
| H1.3 | From Stage 2, first merge a pure copy of the closed predecessor into the next stage. Keep all closed stage trees, README.md, FACTORY.md, LICENSE and mandates/ unchanged. | Builder | Compare tracked tree hashes and verify the pure copy commit before branching. |
| H1.4 | Commit unit tests beside their code and document one command that runs them. Keep formatting, lint and type checks within the mandate. | Builder | Run the documented commands from the fresh clone. Each producer owns its local test files. |
| H1.5 | Keep the starting policy runnable and selectable by a documented switch. Validate candidate upgrades and fall back to the baseline on invalid output. Bound computation by counts. | Specialist | Exercise both modes and inject an invalid candidate in a test. |
| H1.6 | Build and start with Docker, measure applicable full capacity and response times at half the written limits, and avoid credential logging. | Builder | Build from clean state, then run concurrent traffic and startup, request and recovery measurements. Review logs and error paths. |
| H1.7 | Commit an independent black-box suite before reading implementation. Run required tiers and record results, and after acceptance seed faults in disposable copies. | Examiner | Check test commit ancestry, review evidence and compare caught seeded defects. |
| H1.8 | Pre-register rounds, compare against current winner and baseline, and pin by the time or stop rule. | Specialist | Check round records for declared rules, paired evidence and selected policy. |
| H1.9 | Accept only a named exact revision from a fresh clone with Stage 1 isolated harness suite at weighted file pass rate at least 0.5 and the expected offline check output. | Examiner | Preserve exact harness result lines, report JSON pass rate and the offline lines. |
| H1.10 | Use only the allowed material and current suites, required run modes, locks and merge workflow. Never commit task materials. | Builder | Inspect commands, evidence paths, provenance and merge ancestry. |
| H1.11 | Commit the obligation ledger and account for every verdict, checker-printed requirement and gap. | Lead | Reconcile audited IDs to durable records and evidence. |
| H1.12 | Commit a close record and post the exact accepted revision, tree hash, named results, score table, coverage, fixes, carry-forward and elapsed time before opening the next stage. | Lead | Match Examiner acceptance, Git trees and room close message. |
| H1.13 | After all seats finish, verify offline on a fresh clone of main then commit and send the final report as the last room message. | Lead | Match final evidence and record to main and the room. |
| H1.14 | Close with two fresh default-size paired quarters per profile and verify simulator workloads at default and maximum scale. | Examiner | Record loss, starting loss, score, legality and time for each fresh pair and full-scale run. |

No checker-printed requirements or verdicts are recorded at opening. Examiner audit and named checker results will amend this ledger by ID.


## Examiner audit amendments

Examiner's opening audit is in [verification/s1/ledger-audit.md](../verification/s1/ledger-audit.md) at main revision `d63ccd97708372f24be05a2c660f1d135898be03`. It reviewed O1.1–O1.1405 and H1.1–H1.14. The following proving checks refine the opening entries.

- O1.301 and O1.208 exercise a day above signed 64-bit separately from the 180-day capacity run.
- O1.406, O1.908 and O1.911 exercise mixed-case cursor order, exact-tail `has_more` and other-team concealment with a malformed query present.
- O1.1204 checks that a valid authenticated and keyed request to flag a missing advisory returns 404. After publication, the same request must replay that first 404 when the request reaches key checking. O1.406 retains precedence. An unknown caller or a missing or invalid key has no valid ledger scope.
- O1.1305 checks rejection of both unrelated input and a modified service export. Compare state before and after the rejected import.
- O1.202–O1.212, H1.1, H1.4 and H1.6 collect the exact clean-cache commands, isolated runtime and resource cap evidence, and actual formatter, lint and type-check results. H1.3 checks protected root files in Stage 1 and adds the pure-copy check from Stage 2.
- H1.8 and H1.14 preserve starting and candidate raw losses, paired seeds, mode, audit outcome, day count, call count, peak HTTP time and total runtime per size. The Stage 1 world provides one profile with default and maximum sizes. Raw losses preserve comparisons when the score clips a loss regression to zero.
- H1.9 and H1.11 record the exact named-checker output and each published suite's weighted file pass rate. Add any checker-printed requirement as a new ID when observed.
