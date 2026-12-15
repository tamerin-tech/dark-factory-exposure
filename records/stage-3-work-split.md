# Stage 3

- stage-1.md (14,284 bytes), SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5`
- stage-2.md (10,527 bytes), SHA-256 `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8`
- stage-3.md (5,327 bytes), SHA-256 `228908b55ac0d330fd1d553bf01548bc2d7ddd82104d1092a37f863c3cf9119b`

Stage 3 opened 2026-12-15 17:31:35 UTC. Ledger due 2026-12-15 17:43:35 UTC, candidate pin target 2026-12-15 18:36:35 UTC, timebox ends 2026-12-15 19:01:35 UTC.

## Stage 3 work split

Start from main `c602ec2104f074be97647cf585b14eb7e27223b6`. Lead's mechanical copy `c5a2f09e60ca01ce6e6bd295f77a95b2868ecc80` made stage-3/ identical to the accepted Stage 2 service tree `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff` before extensions. In each seat's own worktree, merge this baseline using the prescribed merge lock and git merge --no-ff --no-edit c602ec2104f074be97647cf585b14eb7e27223b6.

| Item | Owner | Writable paths | Obligations and proof |
| --- | --- | --- | --- |
| W3.1 | Builder | stage-3/ except planner.py and dependencies.py | Continue the Stage 1 and 2 service where unchanged. Add release requirement validation and records, live and historical via fields, end-of-day deployment and exposure views and summaries, the Stage 2 import floor and exact prior response replay. Integrate the pure graph and planner interfaces. Retain the same-origin dashboard and provide a complete Dockerfile and RUN.md. Prove live and historical reads, migration and host suites 1, 2 and 3. |
| W3.2 | Specialist | stage-3/planner.py and stage-3/dependencies.py | Implement canonical installed-package dependency edges, top-level via attribution and dependency-safe coordinated upgrades under grouped slots. Preserve the runnable starting policy and adapt the previous weighted winner. Prove simultaneous plans and subset fill against a small exhaustive oracle, with cycles, missing packages, incoming constraints and installed yanked versions. |
| W3.3 | Examiner | verification/s3/ | Audit new and inherited ledger rows, freeze independent dependency, temporal, migration and inherited workflow checks, then gate the pinned exact revision. Verify an earlier-service export and scoped historical semantics, and record the weighted isolated results, both supplied simulator profiles and exact Offline output. |
| W3.4 | Lead | records/ | Record inherited dispositions and new obligations, coordinate disjoint merges, arbitrate any verdicts, pin the acceptance revision and record closure. The Stage 3 baseline copy is already integrated. |

## Interfaces

- Package keys are (ecosystem, package) tuples. Package maps store literal installed version strings. versions.version_key from Stage 2 supplies canonical, hashable version keys.
- release_requirements maps (ecosystem, package, canonical version_key) to the JSON requirements list. Each item has package and range containing introduced and fixed. Supply entries for all known releases, including yanked releases that may be installed. A missing or empty list means no requirements.
- dependencies.via_by_package(packages, release_requirements) returns a mapping from every installed package key to the sorted unique names of reachable top-level sources. Follow declared edges among installed nodes whether their version ranges hold. Use the same pure function for live and historical via output.
- planner.select_upgrades(*, day, slots, deployments, releases, exposures, release_requirements) returns JSON-compatible upgrade rows with deployment_id, ecosystem, package and version. Other Stage 2 inputs retain their meanings. Each deployments value now also includes packages, the complete installed package map for that deployment. The planner receives only eligible nonyanked target spellings in releases, and receives the installed versions and their dependency metadata through deployments and release_requirements.
- The planner evaluates each deployment's planned upgrade set as simultaneous. Check every outgoing requirement of an upgraded package and every requirement on an upgraded package in the resulting deployment. For undersubscription, test whether a legal set for one deployment can be added within the remaining slot budget, including reuse of an existing shared slot. An untouched package with an unrelated broken requirement is outside this rule. No stage is allowed to change what is installed until a scan.
- Builder keeps historical release metadata, deployment settings, exposure episodes, advisory flags, and installed versions coherent at the requested end-of-day snapshot. Stage 2 import sets the as_of floor to the exported highest accepted day. Preserve responses completed by earlier stages exactly. The dashboard still uses the same-origin Stage 2 API behavior.

## Integration and checks

Specialist publishes its commit for Builder to integrate locally. Lead can merge frozen verification on readiness and integrates Planner and Builder deliveries under the main merge lock. Lead pins the candidate after producer checks. Stage 1 and 2 service trees stay fixed. Carry forward their inherited capabilities and exact migration/replay evidence. Neither prior harness emitted a held score. There are no open findings.

Stage 3 runs for 90 minutes from part 1. Ledger due +12 minutes, candidate pin target +65 minutes, fix window 10 minutes, and reply time 15 minutes from the final part. Use half the written response and readiness limits as engineering targets. Examiner's local fault budget is four faults or twelve minutes.

Host iteration at /srv/df/a/starfield-buildathon-2026 uses --build /srv/df/a/band-work/wt/builder/stage-3 --implementation-stage 3 --previous-build /srv/df/a/band-work/result/stage-2 --stages 1 2 3. Isolated acceptance uses fresh-clone stage-3 and stage-2 with --stages 1 3, and a second run with stage-3 and stage-1 with --stages 2. Use unique /srv/df/a/band-work/checks folders and unique detached log and status pairs in each seat's scratch. The exact lock commands and retry rule are in the complete task below. Keep task materials read-only during Python runs.


## Obligation allocation

- W3.1 owns O3.3–O3.8, O3.14 and O3.19–O3.30.
- W3.2 owns O3.9–O3.13, O3.15–O3.18 and the optional O3.31–O3.35 starting-policy comparison.
- W3.3 owns O3.36–O3.39 and supplies independent proof for the service and planner.
- W3.4 owns O3.1–O3.2 and O3.40–O3.41.
