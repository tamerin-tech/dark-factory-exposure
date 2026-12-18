# Stage 3 obligation ledger

Continues Stage 1 spec `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5` (14,284 bytes) and Stage 2 spec `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8` (10,527 bytes). Stage 3 spec SHA-256 `228908b55ac0d330fd1d553bf01548bc2d7ddd82104d1092a37f863c3cf9119b` (5,327 bytes).

Opened 2026-12-18 09:57:51 UTC. Ledger and audit due 2026-12-18 10:12:51 UTC. Objective pin 2026-12-18 11:17:51 UTC. New-work cutoff 2026-12-18 11:57:51 UTC. One fix window ends 2026-12-18 12:07:51 UTC.

Examiner independently verifies every row. Previous ledgers supply verbatim text and checks for unchanged obligations. Add separately identified requirements when a supplied checker prints them.

## Stage 3 clauses

| ID | Spec lines | Verbatim clause | Owner | Proving check |
|---|---:|---|---|---|
| O3.001 | 3–5 | The stage-1 and stage-2 requirements continue to apply, with the changes below. Numbered<br>section references such as §3 and §10 refer to `stage-1.md`; named sections such as<br>"Versions" refer to `stage-2.md`. | Lead + Examiner | Map previous-stage rows and compare amended behavior against both accepted services. |
| O3.002 | 13–19 | A release may carry `"requires"`: a list of up to 10 requirements, each naming another<br>package of the same ecosystem and a range of its versions:<br><br>```json<br>{"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 3,<br>"requires": [{"package": "libz", "range": {"introduced": "1.2.0", "fixed": "2.0.0"}}]}<br>``` | Builder | Accept missing and 0–10 requires entries. Exercise nested shape, package name, same-ecosystem bounds and extra keys. |
| O3.003 | 21 | A release without `requires` requires nothing. | Builder | Omit requires and assert no edge plus response requires: []. |
| O3.004 | 21–22 | Ranges are as in §3, in the ecosystem's order ("Versions"). | Builder + Specialist | Use null/half-open bounds and equivalent or reversed versions from each ecosystem. |
| O3.005 | 22–23 | A requirement names a package other than the release's own, at most once per release. | Builder | Reject self-dependencies and duplicate targets independently. |
| O3.006 | 23 | The package it names need not have a release yet. | Builder | Publish a requirement before any target release. |
| O3.007 | 23–24 | The release record always shows `requires`, `[]` when there is none. | Builder | Assert requires is always present and preserves declared Range shape and original spelling. |
| O3.008 | 26–27 | A package **requires** another on a deployment when the release of the version the deployment runs lists it. | Builder + Specialist | Resolve requirements for an equivalent installation spelling, including a release that was later yanked. |
| O3.009 | 27–28 | The requirement **holds** when the deployment runs the required package at a version inside the requirement's range. | Builder + Specialist | Compare installed, missing and boundary versions against known requirement ranges. |
| O3.010 | 32–33 | A package a deployment runs is **top-level** when no other package the deployment runs requires it. | Builder | Check top-level detection in directed graphs over current installed packages, even when a declared requirement does not hold. |
| O3.011 | 33–36 | Every exposure gains `via`: the top-level packages from which the exposure's package can be reached by following requirements between packages the deployment runs, including the package itself when it is top-level. Each is named by its package name, in package order, without repeats; the list is empty when no top-level package reaches it. | Builder | Exercise self inclusion, converging paths, cycles with and without roots, original name order and deduplication. |
| O3.012 | 38–41 | ```json<br>{"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "wren", "package": "libz",<br>"version": "1.4.0", "via": ["api", "worker"], ...}<br>``` | Builder + Specialist | Check the response's exact field and representative lists through API and dashboard. |
| O3.013 | 47–48 | 3. … After a deployment's upgrades in a plan are carried out together, every requirement of<br>an upgraded package holds, and so does every requirement on an upgraded package. | Specialist + Builder | Independently check constraints on incoming and outgoing edges against the deployment's final synchronized versions. Cover unchanged neighbors, absent dependencies, alias equality, cycles and unrelated broken edges. |
| O3.014 | 49–51 | 4. A plan's upgrades take fewer than `slots` slots only when no set of upgrades of one<br>deployment, which rule 3 allows to be added to the plan together, would close an open<br>exposure. | Specialist | Exhaust legal joint upgrades where plan cost is below slots. Check sharing, dependencies, required closures and failure to fit. |
| O3.015 | 53 | A deployment's upgrades on one day are carried out at the same time. | Specialist + Builder | Run an example whose upgrades conflict in isolation and succeed when applied together. Verify a plan stores proposed effects only. |
| O3.016 | 55–62 | For example, a deployment runs `libz`, `api` and `worker` at `1.0.0`. Both clients require<br>`libz` below `1.1.0`, and an advisory covers `libz` below `1.1.0`. The released `api 2.0.0`<br>requires `libz` at `1.1.0` or newer. The released `worker 2.0.0` requires `libz` from<br>`1.1.0` up to, but excluding, `2.0.0`. When the deployment has a window and three slots are<br>available, moving both clients to `2.0.0` and `libz` to `1.1.0` together closes the exposure,<br>so rule 4 requires a plan that takes fewer than three slots to close it. Moving to the also<br>released `libz 2.0.0` would break the worker's requirement. With two slots no set fits, and<br>the exposure may stay open. | Specialist + Examiner | Check the three-slot worked example, incompatibility at the higher library release and no feasible set at two slots. |
| O3.017 | 66–68 | `GET /exposures` and `GET /summary` accept an `as_of` query parameter: a day, an integer from<br>0 to the highest accepted `day`. Anything else is `422 validation_failed`, checked after<br>`limit` and `after`. | Builder | Exercise absent, malformed, duplicate, zero, highest, future and negative days. Pair an invalid as_of with invalid limit or after and verify precedence. |
| O3.018 | 70–71 | With `as_of`, the response shows the fleet as it stood at the end of that day, after every<br>request whose `day` was at most `as_of`, and nothing later: | Builder | Make multiple same-day accepted requests, refused/retried requests and later writes. Compare the end-of-day response before and after restart. |
| O3.019 | 73–75 | - The exposures are those open at the end of that day, with the `version` and `via` they had<br>then. `exploited` is whether the advisory's `exploited_day` is at most `as_of`, and<br>`overdue` whether `as_of` is greater than `fix_by`. | Builder | Open, close and reopen exposures. Change versions and via while keeping an exposure open. Check exploited and overdue boundaries relative to the requested day. |
| O3.020 | 76–77 | - The summary's `day` is `as_of`, and its counts and `risk` are worked out from those<br>exposures with weights on that day (§11). | Builder | Independently recompute historical totals and weights with the earlier criticality, flags and due dates. |
| O3.021 | 79 | Every other query parameter of `GET /exposures` applies as without `as_of`. | Builder | Apply scope, ecosystem, deployment, cursor and limit to historical and current exposures. Assert prior response ordering. |
| O3.022 | 81–84 | `GET /deployments/{deployment_id}` accepts `as_of` too, with the same rule, and shows the<br>deployment as it stood at the end of that day: the criticality and windows it had then, what<br>its latest scan up to that day reported, and that scan's `day` as `last_scan_day` (`null`<br>when there was none). | Builder | Query team and ops views before first scan, after two same-day changes and after later scans, and compare prior windows, criticality, package spellings and last_scan_day. |
| O3.023 | 88–90 | `POST /_test/import` also accepts a document exported by the stage-2 service. Its releases require nothing, every package keeps its ecosystem, and the quarter continues from where the export left it. | Builder | Import an actual accepted Stage 2 export. Preserve ecosystems and running data, make requires empty on migrated releases and continue the quarter. |
| O3.024 | 90 | A response completed before the export is repeated exactly as it was. | Builder | Compare raw completed success and refusal status/body before and after import, after rotation and on subsequent restart. |
| O3.025 | 90–92 | After such an import, `as_of` must also be at least the highest `day` the document records; earlier is `422 validation_failed`. | Builder | After Stage 2 transfer, read at the imported day, reject prior days, then preserve that floor across native export/import. |
| O3.026 | 96–98 | The policy of §14 applies, with one change: an upgrade is added only when rule 3 allows it to be added to the plan; the version it moves to is the oldest that closes the exposure and that rule 3 allows. An exposure that no such version closes is passed over. | Specialist | Run exact selectable baseline against fixture groups. Test oldest legal closing target, including shareable groups and rejection of incompatible choices. |
| O3.027 | 98–99 | When a walk adds an upgrade, walk the list again. | Specialist | Test scanning the priority list again after a successful single upgrade changes legality or group use. |
| O3.028 | 99–102 | When a walk adds nothing, take the first exposure on the list that a set of upgrades of its deployment, which rule 3 allows to be added to the plan together, would close; add such a set with the fewest upgrades and walk again. Stop when there is none. | Specialist | After no single move, choose the highest-ranked exposure with a legal bundle and minimum bundle cardinality. Recheck after adding it and stop only when none fits. |

## Carry-forward

Previous O1 and O2 rows outside this table are unchanged as carried by Stage 2. Stage 1 and Stage 2 service trees are frozen. Stage 2 post-acceptance faults are complete at `1093eb529c6f55252ef9fd016b6ebf124c797bea`, independent 4/4 and supplied 1/4. Stage 1 had independent 4/4 and supplied 0/4. There are no open earlier product findings.

| Previous IDs | Status | Stage 3 effect |
|---|---|---|
| O1.005, O1.052–O1.054 | Amended | O3.010–012 and O3.019 add current and historical dependency ancestry. Exposure membership and opening rules remain in force. |
| O1.006–O1.007, O1.062–O1.064, O2.037–O2.040 | Amended | O3.013–016 add final constraints, simultaneous deployment application and legal-set fill. Prior windows, yanks, freezes and group cost still apply. |
| O1.039–O1.040, O2.004, O2.006, O2.009–O2.011 | Amended | O3.002–009 add release requirements, range checking and response fields to the prior identity and spelling rules. |
| O1.048, O1.058–O1.061, O1.069, O2.008 | Amended | O3.017–022 add historical reads, retaining filtering, scope, order and exact calculation. |
| O1.077–O1.078, O2.047 | Amended | O3.023–025 extend transfer to Stage 2, preserve original responses and add a historical floor for Stage 2 imports. Preserve existing Stage 1 portability. |
| O1.079, O2.063–O2.064 | Superseded as policy | O3.026–028 define the dependency-aware starting policy while retaining earlier legality and output spelling. |
| O1.080 | Amended | Score Stage 3 standard, shared and staggered profiles against the Stage 3 starting policy. |
| O2.048–062 | Unchanged contract | Stage 2 browser fields and behavior remain. H3.15 extends the surface to the new history and via fields with the Specialist mandate. |

## House obligations

| ID | Prior ID | Owner | Source clause | Proving check |
|---|---|---|---|---|
| H3.01 | H2.01, H2.12 | Builder + Lead | one complete service per stage with its own Dockerfile, RUN.md and source | Verify the pure copy equals accepted Stage 2, stages 1/2 stay frozen, and all new files are within scope. |
| H3.02 | H2.02 | Specialist + Builder | one command, needing only Docker and the folder, that loads sample data into the running service and prints how to open the page, credentials included | Run the literal command from a clean instance and view history, via and current state using its generated demo credential. |
| H3.03 | H2.03 | Builder | the one command that runs the tests | Follow Docker build/start/test and verify the code map and host browser checks. |
| H3.04 | H2.04 | Specialist + Builder | keep any stated baseline runnable and selectable by a documented switch, as floor and fallback, never target | Verify exact baseline behavior, count-bounded candidate search, legal-plan guard and fallback. |
| H3.05 | H2.05 | Specialist + Examiner | Each close reports the score on 2 fresh default-size quarters per profile. Faults to seed per stage: 4. | Pair the starting and optimized policies on two fresh defaults and largest workload per standard/shared/staggered profile. Compare four post-acceptance benign faults. |
| H3.06 | H2.06 | Builder + Specialist + Examiner | Margin on written time limits: half. | Exercise 0.5 s ordinary/5 s reset/import and 30 s readiness at full volume. Time dense grouped/dependency plans, historical reads, transfer, hard kill and 50-way requests. |
| H3.07 | H2.07 | Builder + Specialist | formatter clean, linter and type-check findings no more than at the previous stage, unit tests green and committed beside the code they cover | Use Ruff 0.15.7 and mypy 1.19.1. Verify committed product tests and browser checks. |
| H3.08 | H2.08 | Builder + Specialist | pinned dependencies; base images, if any, by digest | Verify digest pins, standalone files, isolated runtime and same-origin assets. |
| H3.09 | H2.09 | Builder + Specialist | the deliverable never logs credentials or authorization headers | Check auth, sample and browser state without retaining any supplied or generated credential in logs. |
| H3.10 | H2.10 | Examiner | ACCEPTED needs every suite's weighted file pass rate in report.json at 0.5 or more. | On the same candidate clone run isolated suites 1 and 3 with stage-2 previous-build and suite 2 alone with stage-1 previous-build. Record individual rates and result lines. |
| H3.11 | H2.11 | Examiner | Until the operator adds the room file it prints only the room.json-is-missing line and "1 problem(s)"; anything else is a defect. | Record exact offline output and exit status on the fresh clone. |
| H3.12 | H2.12 | Lead + Examiner | verification/s1/ to s4/: Examiner's. records/: Lead's. Leave README.md, FACTORY.md, LICENSE and mandates/ unchanged. | Audit exact trees, protected root paths, product/verification ownership and task-material exclusions. |
| H3.13 | H2.13 | Specialist + Lead | objective rounds run to two thirds of each timebox, no earlier stop | Preregister candidates, report loss by cause and diagnoses in each profile, prove HTTP equivalence, enforce paired promotion and independent pin. |
| H3.14 | H2.14 | Lead + Examiner | A stage closes when Examiner has ACCEPTED one revision on a fresh clone and you post STAGE CLOSED rev <full sha> with its record in records/. | Verify SHA, evidence, tree IDs, scores, coverage, handling of findings and carry-forward. |
| H3.15 | H2.15 | Specialist + Examiner | every field and query option the current interface version adds is visible | Exercise via and date selection with Stage 2 filters and field text, loading, invalid date, retry and superseded responses. Check sample, contrast, responsiveness, keyboard, reduced motion and dark mode. |

## Work split

- W3.1 Builder merges a pure copy of `stage-2/` from accepted `afb5aeb78fd4c9375cf5d796fb3f0e89c4e23036` with subtree `d30d525d8cb2ec07390e1123067038b71590800e`.
- W3.2 Builder owns the remaining `stage-3/` files, including requirement and history storage, routes, adapter, tests, packaging and docs. The planner receives all released rows with `requires` and `yanked_day`, along with the earlier facts. Eligibility excludes yanked targets while keeping the requirements of installed yanked releases.
- W3.3 Specialist owns `planner.py`, `test_planner.py`, and dependency solver and test files if used. It retains canonical slot and version identity, returns original release spelling, selects simultaneous legal sets and independently checks underfill.
- W3.4 Specialist owns dashboard assets, sample loader and its tests. Builder owns serving and RUN.md. Keep existing browser behavior and show the new history and via information.
- W3.5 Examiner owns `verification/s3/`, including independent tests committed before reading product implementation, tier-1 previews and the exact-revision tier-2 gate.
- W3.6 Lead owns `records/`, audit, findings, objective pin and close.

After the pure copy, producers branch from it and work on disjoint paths. Builder merges Specialist into Builder, reruns checks and merges the integrated revision into main. Examiner and Lead merge their records under the same merge lock.

## Audit

Examiner reviewed all 28 O3 and 15 H3 rows and the carry-forward changes in `verification/s3/ledger-audit.md` at `2357b44974751be43185e94bfedb3be255fdbbff`. O3.010–011 follow installed dependency edges even if the installed target version fails the declared range. O3.013 checks requirements involving upgraded endpoints after all upgrades take effect. An unrelated pre-existing failure does not invalidate the plan. O3.014 prices a residual set on one deployment against the groups already paid for. O3.028 then minimizes added upgrade count for the selected exposure, which can differ from slot cost.

For O3.025, use the Stage 2 export's highest accepted day as the floor, even if a freeze or due date extends later. Check direct Stage 1 transfer separately for exact replay and continuity at the first provable state. For O3.017, paired failures prove validation order where response messages differ; use source review if their status, code and message are identical. H3.15 includes a visible historical date, correct `via`, the unchanged ecosystem filter and stale-date recovery.
