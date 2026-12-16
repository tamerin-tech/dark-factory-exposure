# Exposure Stage 3 obligation ledger

Source `/srv/df/b/starfield-buildathon-2026/challenges/exposure/spec/stage-3.md` (5,327 bytes, SHA-256 `228908b55ac0d330fd1d553bf01548bc2d7ddd82104d1092a37f863c3cf9119b`). The [Stage 1 ledger](s1-ledger.md) and [Stage 2 ledger](s2-ledger.md) continue subject to the changes below. Stage 3 opened at 12:43:29 UTC on 2026-12-16 without carried gaps.

The 100-minute timebox ends at 14:23:29 UTC. Pin at 13:50:09 UTC or if two successive rounds each improve by less than 2 mean paired quarter-score points. The ledger is due by 12:51:29 UTC and the independent audit by 12:58:29 UTC. Reply within 15 minutes. Allow one 10-minute fix window. Timings are within 30 s for health, 0.5 s for ordinary requests and 5 s for reset/import. Each round uses two fresh pairs per profile and size. After pin, Examiner selects two new default-size pairs per profile and audits maximum scale. Post-acceptance fault seeding has two minutes in disposable copies.

## Work split and integration

| Work item | Owner | Files and interface |
| --- | --- | --- |
| W3.1 (#12) | Builder | Merge the pure copy of accepted `stage-2/` into `stage-3/` before other branches. Verify tree `6142dddad9c87cc4e94116d840ffdd4947880e54` for both. |
| W3.2 (#13) | Builder | `stage-3/core.py`, `server.py`, `storage.py`, `validation.py`, `versions.py`, Dockerfile, RUN.md, API and version tests. Own O3.1, O3.101–299, O3.401–599, H3.2–3, and continued API. |
| W3.3 (#14) | Specialist | `stage-3/policy.py`, `dependency_plan.py` if needed, `tests/test_policy.py`. Own O3.301–399, O3.601–699, H3.4 and H3.7. Core sends freeze-eligible deployments and all releases including installed yanked releases. The release carries a requires list and internal yanked flag. The planner keeps window and target eligibility checks, canonical comparison, simultaneous constraints and released spellings. |
| W3.4 (#15) | Specialist | `stage-3/sample.py`, `tests/test_dashboard.py`. Own H3.5–6. Keep dashboard contract and Docker sample command, add representative dependency fixture and verify via through the API. |
| W3.5 (#16) | Examiner | `verification/s3/`. Own H3.8–10. Independent dependency, history, legacy, browser and timing tests before product inspection, then exact-revision gate. |
| W3.6 (#11) | Lead | `records/`. Own H3.11–12. Ledger, timeline, paired-round decisions, verdict rulings and exact-revision close. |

The pure copy merges first. W3.2, W3.3 and W3.4 work on disjoint files after the copy. Builder integrates the pinned planner and then the sample change, verifies against all permitted host suites, and merges main. Examiner and Lead merge verification and records independently.

## Continued obligations

All earlier rows remain unchanged except the amendments below. Stage 2's [exact close](s2-close.md) froze tree `6142dddad9c87cc4e94116d840ffdd4947880e54`. Both preceding trees remain frozen, and previous verification suites run against the Stage 3 candidate with the specified donors.

| Earlier IDs | State in Stage 3 |
| --- | --- |
| O1.3 and O2.301–303, O2.406 and O2.506 | Amended by O3.301 and O3.303. The existing slot, window, freeze, yank and newer-release rules remain. Also check constraint edges incident to any upgraded package against the simultaneous post-plan configuration. |
| O1.4 and O2.304 | Rule 4 superseded by O3.302. Check every possible legal set on one deployment when the plan uses fewer than the available slots. |
| O1.402–404 and O1.406 | Continue validation and precedence with the new release object fields and history query handling. O3.401–402 defines the history check after limit and after. |
| O1.601–603, O2.104 and O2.107 | Amended by O3.101–107. Release accepts optional requires and always includes requires in current release responses. |
| O1.805–808 | Existing current deployment and mutation checks continue. O3.409–412 add a read of the deployment record from the end of an earlier day. |
| O1.901–912 and O2.109–110 | Amended by O3.201–204, O3.401–406 and O3.408. Return via in exposure records, add time-scoped reads and keep applicable paging and filters. |
| O1.1005 and O1.1007 | The meaning of a closure stays. The simulator applies all upgrades on a deployment simultaneously by O3.303. |
| O1.1101–1105 | Present risk and summary continue. O3.406 extends all summary values to a requested earlier day. |
| O1.1203 and O1.1301–1305, O2.601–603 | Add native history and dependencies to round trip, accept Stage 2 state with dependencies empty, preserve ecosystems and exact historical wire replies, and honor the imported history floor by O3.501–506. Continue accepted Stage 1 compatibility. |
| O1.1401–1404 and O2.801–804 | Amended by O3.601–606. Preserve ranking and predecessor eligibility, add legal single-step revisits and smallest legal bundles. |
| H1.1–14, H2.1–12 | Continue standalone packaging, baseline, sample, previous suites, browser states, fresh objective evidence, exact-revision acceptance and immutable prior floors. H3.1–12 map Stage 3 evidence. |

## Release requirements and top-level packages

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O3.1 | The stage-1 and stage-2 requirements continue to apply, with the changes below. | Builder | Run all previous applicable suites using the specified previous builds and verify replacements. |
| O3.101 | A release may carry `"requires"`: a list of up to 10 requirements, each naming another package of the same ecosystem and a range of its versions: | Builder | Exercise 0, 1, 10 and 11 requirements, wrong nested fields and same package name in two ecosystems. |
| O3.102 | A release without `requires` requires nothing. | Builder | Publish with no field, and verify empty dependency and record behavior. |
| O3.103 | Ranges are as in §3, in the ecosystem's order ("Versions"). | Builder | Check inclusive/open ends, wrong grammar, equal canonical bounds and numeric order. |
| O3.104 | A requirement names a package other than the release's own, at most once per release. | Builder | Reject self and duplicate requirements even with different ranges. |
| O3.105 | The package it names need not have a release yet. | Builder | Publish before the dependency's first release and verify later discovery. |
| O3.106 | The release record always shows `requires`, `[]` when there is none. | Builder | Assert the response shape on absent, explicit empty and nonempty input. |
| O3.107 | A package **requires** another on a deployment when the release of the version the deployment runs lists it. | Builder | Change the scanned version and compare graph edges; use an equal alternate spelling. |
| O3.108 | The requirement **holds** when the deployment runs the required package at a version inside the requirement's range. | Builder | Build cases for missing requirement, inside and outside bounds, and same name in another ecosystem. |
| O3.201 | A package a deployment runs is **top-level** when no other package the deployment runs requires it. | Builder | Check roots from installed releases, including an edge whose version requirement currently fails. |
| O3.202 | Every exposure gains `via`: the top-level packages from which the exposure's package can be reached by following requirements between packages the deployment runs, including the package itself when it is top-level. | Builder | Verify transitive graph, direct root, multiple roots, missing package and independent ecosystems. |
| O3.203 | Each is named by its package name, in package order, without repeats; the list is empty when no top-level package reaches it. | Builder | Assert exact sorted unique root names for overlapping paths, a pure cycle and a cycle reachable from a root. |
| O3.204 | `"version": "1.4.0", "via": ["api", "worker"]` | Builder | Verify exposed package shape and names in a fixture matching the given example. |

## Simultaneous plans

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O3.301 | After a deployment's upgrades in a plan are carried out together, every requirement of an upgraded package holds, and so does every requirement on an upgraded package. | Specialist | Audit the final version assignment for all incoming and outgoing dependency edges of every upgraded package. Check missing dependencies, cycles, unrelated preexisting errors, yanked installed versions and cross-ecosystem names. |
| O3.302 | A plan's upgrades take fewer than `slots` slots only when no set of upgrades of one deployment, which rule 3 allows to be added to the plan together, would close an open exposure. | Specialist | Compare undersized responses to an independent bundle search for small complete fixtures. Include previously occupied shared slots, alternate versions and adequate/insufficient budget. |
| O3.303 | A deployment's upgrades on one day are carried out at the same time. | Specialist | Apply all upgrades together in a fixture where no legal sequential first move exists. |
| O3.304 | When the deployment has a window and three slots are available, moving both clients to `2.0.0` and `libz` to `1.1.0` together closes the exposure, so rule 4 requires a plan that takes fewer than three slots to close it. | Specialist | Validate the example closure with three plain slots and both clients touched. |
| O3.305 | Moving to the also released `libz 2.0.0` would break the worker's requirement. With two slots no set fits, and the exposure may stay open. | Specialist | Assert the planner rejects the conflicting newest release and allows the exposure to stay open with two slots. |


## Reading the past and transfer

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O3.401 | `GET /exposures` and `GET /summary` accept an `as_of` query parameter: a day, an integer from 0 to the highest accepted `day`. | Builder | Test zero, an event day, a gap, the highest accepted day, and current response parity. |
| O3.402 | Anything else is `422 validation_failed`, checked after `limit` and `after`. | Builder | Test negative, oversize, decimal and malformed values, and invalid limit/after in combination. |
| O3.403 | With `as_of`, the response shows the fleet as it stood at the end of that day, after every request whose `day` was at most `as_of`, and nothing later: | Builder | Apply several same-day changes and a later change. Verify end-of-day ordering and immutable historical state. |
| O3.404 | The exposures are those open at the end of that day, with the `version` and `via` they had then. | Builder | Open, change and close an exposure over distinct days; inspect prior versions, graph roots and cycles. |
| O3.405 | `exploited` is whether the advisory's `exploited_day` is at most `as_of`, and `overdue` whether `as_of` is greater than `fix_by`. | Builder | Test exactly before, on and after exploitation and fix-by dates, including both flags together. |
| O3.406 | The summary's `day` is `as_of`, and its counts and `risk` are worked out from those exposures with weights on that day (§11). | Builder | Recompute summary exactly after historical criticality changes and before/after flags and overdue. |
| O3.408 | Every other query parameter of `GET /exposures` applies as without `as_of`. | Builder | Combine with team visibility, deployment, ecosystem, paging, compound cursor and exact has_more. |
| O3.409 | `GET /deployments/{deployment_id}` accepts `as_of` too, with the same rule, and shows the deployment as it stood at the end of that day: | Builder | Compare own-team and ops historical reads using the same date boundaries, and verify denied other-team lookup. |
| O3.410 | the criticality and windows it had then, | Builder | Change one or both attributes several times and read before, on and after. |
| O3.411 | what its latest scan up to that day reported, | Builder | Test scans at the same day and later days, including an empty replacement. |
| O3.412 | and that scan's `day` as `last_scan_day` (`null` when there was none). | Builder | Read before the first scan and after each accepted scan with unchanged and changed inventory. |
| O3.501 | `POST /_test/import` also accepts a document exported by the stage-2 service. | Builder | Export from the accepted Stage 2 service and import the actual archive into Stage 3. |
| O3.502 | Its releases require nothing, | Builder | Confirm old releases have empty requirements through canonical read and later dependency planning. |
| O3.503 | every package keeps its ecosystem, | Builder | Import multiple same-name packages across ecosystems and verify exact namespace and spellings. |
| O3.504 | and the quarter continues from where the export left it. | Builder | Resume accepted events, planning, inventory and day at the imported position, retaining freeze and yank effects. |
| O3.505 | A response completed before the export is repeated exactly as it was. | Builder | Verify old status and raw response bytes after import and hard recovery, including a refused request. |
| O3.506 | After such an import, `as_of` must also be at least the highest `day` the document records; earlier is `422 validation_failed`. | Builder | Test day one below the imported floor, exactly at the floor and later accepted days on all history endpoints. Check that native Stage 3 export/restart preserves the floor. |

## Starting policy

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O3.601 | The policy of §14 applies, with one change: an upgrade is added only when rule 3 allows it to be added to the plan; the version it moves to is the oldest that closes the exposure and that rule 3 allows. | Specialist | Compare the selectable baseline against an independent reference, maintaining prior rank and grouped-slot constraints while rejecting illegal single upgrades. |
| O3.602 | An exposure that no such version closes is passed over. | Specialist | Check that an unfixable early exposure does not suppress later legal fixes. |
| O3.603 | When a walk adds an upgrade, walk the list again. | Specialist | Start with a blocked high-ranked exposure, patch an enabling package later in the walk, then take the first exposure on the next walk. |
| O3.604 | When a walk adds nothing, take the first exposure on the list that a set of upgrades of its deployment, which rule 3 allows to be added to the plan together, would close; | Specialist | Construct competing exposures and three-way legal bundles, including cases where a prior chosen group makes a bundle affordable. |
| O3.605 | add such a set with the fewest upgrades and walk again. | Specialist | Provide two legal choices of differing cardinality and compare the baseline to the smallest possible bundle, then observe continued walks. |
| O3.606 | Stop when there is none. | Specialist | Check exhaustion after all singles and bundles, and cases where dependency cycles or budget prevent any legal addition. |

## Factory requirements

| ID | Requirement | Owner | Proving check |
| --- | --- | --- | --- |
| H3.1 | First merge a pure copy of the accepted Stage 2 product into Stage 3. Freeze earlier products and keep protected root files. | Builder | Inspect copy commit additions and exact trees at opening and close. |
| H3.2 | Ship a standalone Docker stage with pinned base/dependencies. RUN.md documents start, all tests, baseline and one Docker-only sample command. | Builder | Run commands from a cold fresh clone using the Stage 3 folder only. Inspect the code map. |
| H3.3 | Commit colocated tests and meet formatter, lint, type, resource, timing and no-credential-logging mandates inherited from Stage 2. | Builder | Check all limits at full scale, simultaneous requests, history/transfer and hard recovery. Test the clean documented commands and isolated runtime. |
| H3.4 | Ship a selectable exact starting policy and a validated deterministic candidate with baseline fallback. | Specialist | Test both modes against small complete enumerations and injected invalid output; verify the stated capacity and timing bounds. |
| H3.5 | Preserve the Stage 2 dashboard states, check exact contents and usable keyboard, focus, loading, refresh and errors at representative widths. | Specialist | Run a Stage 2 browser regression on the Stage 3 packaged service. |
| H3.6 | Ship one Docker-only sample command with representative data and page access instructions. | Specialist | Load the documented sample into a clean instance, inspect dependency provenance via API and check example dashboard states. |
| H3.7 | Register and compare paired rounds for each profile and size until pin or the mean-score stop rule, adapting the prior winner first. | Specialist | Check the registered candidate, prior winner and starting policy on the same fresh seeds, with legality and latency evidence. |
| H3.8 | Commit independent Stage 3 verification before inspection and cover prior behaviors, dependency cases, temporal state, browser, migration and disposable faults. | Examiner | Verify pre-implementation chronology, contract/race/recovery results, and the post-acceptance two-minute fault comparison. |
| H3.9 | Gate the exact revision from a fresh clone, with weighted file pass rates at least 0.5 in every required isolated suite and exact expected offline output. | Examiner | Run suites 1 and 3 with the Stage 2 donor and suite 2 with the Stage 1 donor. Preserve named result lines and reports. |
| H3.10 | Run two fresh default quarter pairs and maximum scale for every profile after pin. | Examiner | Report baseline and candidate raw losses and scores, audits, timings, and wall-time projections. |
| H3.11 | Commit the continued obligation ledger and note every checker requirement and finding by ID. | Lead | Reconcile independent audit against the current and continued specs. |
| H3.12 | Commit and post the exact revision, delivered tree, results, scores, coverage, verdicts, carry-forward and elapsed time before Stage 4. | Lead | Verify acceptance and recorded evidence on main, and close the stage task. |

No checker-derived requirement or verdict was available at opening.


## Examiner audit amendments

Examiner checked all 41 specification rows and 12 house rows in [verification/s3/ledger-audit.md](../verification/s3/ledger-audit.md), committed at `a9ce684636c173f932af2a3d26b409e0e00d522d`. The pre-implementation independent suite is `a881d59538eddfe40e5c452657c08fba7b5962bf`.

- H3.1 and O3.1 verify the copy commit's 16 additions, frozen Stage 1 and Stage 2 trees, and protected root files again at the gate.
- O3.101–108 exercise absent, empty, 10 and 11 requirements, nested malformed values, original wire spelling, canonical equality and dependency references before their first release. Retain body validation before remembered keys in O1.406 and O1.1203.
- O3.201–204 and O3.404 prove roots over declared installed edges, including unsatisfied requirements and yanked installed sources. Test rooted and rootless cycles, multiple paths, and a historical provenance change without reopening the exposure.
- O3.301–305 and O3.601–606 exercise both directions of final-edge constraints, unrelated preexisting violations, a complete small exhaustive reference, paid-slot reuse and a 30-member cycle requiring a simultaneous bundle. The baseline checks the first ranked feasible exposure and fewest upgrades.
- O3.401–406 and O3.408–412 cover exact large dates, end-of-day order, gap days, paging and current caller authorization. Verify precedence between limit, after and as_of using the response where distinguishable and implementation review.
- O3.501–506 use actual Stage 2 export bytes and check its history floor below, at and above on all history routes. Verify it survives a native Stage 3 round trip and restart. Direct Stage 1 import remains covered by O2.601–603 through prior byte-exact replies, imported day and continued operation.
- H3.2–6 preserve the Stage 2 browser contract at representative keyboard widths, including loading and screenshot checks. Validate the Stage 3 sample via its documented Docker command and the provenance returned by the API.
- H3.7–10 cover `standard`, `shared` and `staggered`, including each profile's largest configuration. Use two fresh default pairs and a maximum pair per profile at the gate, and report raw losses, score, audits, timings and scale projections.


## Gate finding V3.1

Examiner blocked `9777ec4544e8605dcbccac59c70318966939cc0b` at 14:14:36 UTC. O3.401 permits a date from 0 to the highest accepted day and O3.409 applies that rule to deployment reads. O3.506 explicitly adds a lower bound for a Stage 2 archive. The accepted Stage 1 archive also carries the earlier mutation and response history.

The independent case imports a Stage 1 archive ending at day 7, then requests day 6 through all three historical routes. The candidate returned 422 on all three. The expected day-6 summary has risk 270, the exposure is open in plain, and the deployment shows its original criticality and day-3 scan. See the Examiner run `/srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4-direct-stage1.log`, exit 1. The named-checker requirements were unchanged at Tier 1.

Builder has one fix window through 14:24:36 UTC to restore direct Stage 1 historical reads, keep the Stage 2 floor and preserve historical response bytes. The Examiner rechecks the exact corrected revision. V3.1 is unresolved on the original candidate.

Builder redelivered `7686d92bf0261dcccfa266fbee9c7492216afcf3` at 14:22:24 UTC, before the original cutoff and inside the single fix window. The product tree `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578` contains fix `c5687a802f2617bb2765b9aa15978b07bd427b78`. It reconstructs direct Stage 1 history from accepted mutations, keeps the Stage 2 floor and preserves earlier response bytes. Builder's 180-day direct Stage 1 transfer passed 50 concurrent imports with a 2.2478 s peak, including 54,000 scans and hard recovery. The independent V3.1 recheck passed on the exact corrected revision. Its full gate runs against the frozen product, even after the new-work cutoff.
