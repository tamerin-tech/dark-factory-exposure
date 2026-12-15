# Stage 2

Current spec is stage-1.md (14,284 bytes, SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5`) and stage-2.md (10,527 bytes, SHA-256 `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8`).

Stage 2 opened 2026-12-15 17:02:14 UTC. Ledger due 2026-12-15 17:12:14 UTC, candidate pin target 2026-12-15 17:57:14 UTC, timebox ends 2026-12-15 18:17:14 UTC.

## Stage 2 work split

Start from main `213522f684f4d0baed4a84788e7654df4edae9e2`. Lead's mechanical copy `41fb8e8053b933352d5e67a4db5578bafdd1e1f3` made stage-2/ byte-for-byte identical to accepted stage-1/ tree `676859d3252ae1615c4a9c60800eaa926fb2048f` before any extension. In each seat's own worktree, merge this baseline under /srv/df/a/band-work/locks/merge.lock with git merge --no-ff --no-edit 213522f684f4d0baed4a84788e7654df4edae9e2. Work only in the Stage 2 paths assigned below.

| Item | Owner | Writable paths | Obligations and proof |
| --- | --- | --- | --- |
| W2.1 | Builder | stage-2/ except planner.py and versions.py | Continue the Stage 1 contract where unchanged. Implement ecosystem-aware requests, records and exposure filter, yanks, freezes, Stage 1 import and exact pre-export replay, plans integration, same-origin dashboard, Dockerfile and RUN.md. Demonstrate API, migration, dashboard and concurrency smoke plus host suites 1 and 2. |
| W2.2 | Specialist | stage-2/versions.py and stage-2/planner.py | Implement all ecosystem grammars and comparison, canonical equality and grouped-slot plan selection, including freeze and yank inputs. Prove numeric and literal boundary ordering and exhaustive small-case plan rules. If testing an optional planner candidate, register the comparison before running it. |
| W2.3 | Examiner | verification/s2/ | Audit the obligation ledger, freeze independent version, plan, API, migration and browser checks, then gate the exact integrated revision. Record a Stage 1 export to Stage 2 import, the weighted isolated suite 1 and 2 results, supplied simulator audits and Offline output. |
| W2.4 | Lead | records/ | Record inherited dispositions, new obligation ownership and evidence, coordinate disjoint integration and resolve verdicts. The Stage 2 baseline copy is already integrated. |

## Interfaces

- versions.version_key(ecosystem, text) returns a hashable order key. Compare keys only inside the same ecosystem. Keys compare equal exactly when the spec says the versions are the same, including text aliases. It raises ValueError for invalid ecosystem, type, grammar or length. The service retains the supplied text independently of the key.
- planner.select_upgrades(*, day, slots, deployments, releases, exposures) returns JSON-compatible rows containing deployment_id, ecosystem, package and version. Deployments map IDs to windows and a Boolean frozen for the plan day. Releases map (ecosystem, package) tuples to released display spellings eligible for a new plan, excluding yanked releases. The exposures iterable contains open rows with deployment_id, advisory_id, ecosystem, package, literal current version, advisory ranges in JSON shape, and integer weight for the plan day. The planner uses versions.version_key, does no I/O, preserves inputs, and always emits the chosen release spelling.
- Builder calls this pure planner inside its plan transaction. Yanks and freezes retain Stage 1 request order and retry behavior wherever applicable. Stage 1 import preserves cached response bodies exactly and migrates later live representations to plain. Builder owns dashboard assets and implementation. The browser page uses the existing API on the same origin and covers the required test IDs and authentication states. All assets are served locally.

## Integration and timing

Specialist supplies the version and planner commit for Builder to merge into its worktree under the merge lock. Lead integrates the disjoint contributions and pins main for a fresh clone once producer checks pass. Frozen verification can merge on readiness. Stage 1's delivered tree remains fixed. Carry-forward from Stage 1 consists of inherited behavior, exact snapshot transfer from the accepted Stage 1 service, and the unreported held-score evidence about O1.129. There is no open Stage 1 finding.

Stage 2 timebox is 75 minutes from part 1. Ledger due +10 minutes, candidate pin target +55 minutes, fix window 10 minutes, and reply time 15 minutes from the final part. Use half the written response and readiness limits as engineering targets. Examiner's fault-seeding budget is four targeted faults or ten minutes, whichever comes first.

From /srv/df/a/starfield-buildathon-2026, the Stage 2 host harness arguments are --build /srv/df/a/band-work/wt/builder/stage-2 --implementation-stage 2 --previous-build /srv/df/a/band-work/result/stage-1 --stages 1 2. The pinned isolated gate runs suites 1 and 2 together with --mode isolated and the fresh clone's stage-2 and stage-1 paths. Main merges use the prescribed /srv/df/a/band-work/locks/merge.lock (120 seconds). Detached heavy work uses /srv/df/a/band-work/locks/heavy.lock with exit 75, a 1,800-second wait, unique log and status paths under /srv/df/a/band-work/scratch/ for the running seat, and new outputs under /srv/df/a/band-work/checks. The complete lock commands and retry rule follow in the task. Keep task materials read-only during Python runs.


## Obligation allocation

- W2.1 owns O2.3–O2.13, O2.16, O2.18–O2.19 and O2.57–O2.87.
- W2.2 owns O2.14–O2.15, O2.17, O2.20–O2.56 and the optional O2.88–O2.90 comparison.
- W2.3 owns O2.91–O2.94 and provides independent proof for the other rows.
- W2.4 owns O2.1–O2.2 and O2.95–O2.96.
