# Stage 2 exact-revision gate

**ACCEPTED** on 2026-12-16 at 12:40:00 UTC. Main revision `17fa2f08b5089e226b5961047dfc7fdc216b20a7`, Stage 2 tree `6142dddad9c87cc4e94116d840ffdd4947880e54`.

A separate fresh clone at `/srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0` was detached at this full revision. Both the pure-copy commit and the current clone's Stage 1 directory resolve to the accepted tree `1bfbb3022ba3e064c0194577992456619ea36ae2`. The copy commit only adds Stage 2 paths. Stage 1 and the protected root files match accepted Stage 1. The checkout was clean after all runs. [Tier 1 evidence](tier-1-17fa2f0.md) covers the same revision.

The specification-only Stage 2 suite commit `369a4ebff5a4b5a77277f51a272a56ba37b3a1e8` is an ancestor. The main Tier 2 battery used the suite at `b66b458560f48e36bbc2eb7fa52c071a97fbe79a`, with supplemental maximum-volume migration and repeat browser runs recorded separately below.

## Named checkers

From `/srv/df/b/starfield-buildathon-2026`, under the heavy lock, with bytecode writes disabled:

```sh
.venv/bin/python -m harness run --track exposure --mode isolated \
  --build /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 --implementation-stage 2 \
  --previous-build /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1 \
  --stages 1 2 --out /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0 --health-timeout 30
.venv/bin/python -m harness check /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0 --track exposure
```

The isolated run exited 0 in 7.519 seconds. The report identifies this revision and isolated mode. Suite 1 passed 8/8 and suite 2 passed 12/12, each in one weighted file. Each weighted file pass rate was **1.0**, exceeding the required **0.5**. Both have zero failures, errors, skips, leaks or fabrications. Exact result lines:

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/stage-1.log)
  stage 2: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/stage-2.log)
highest contiguous stage: 2
report: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/report.json
```

The offline check exited 1 with the two expected lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

The named suite logs warn about the read-only Pytest cache. The runs printed no additional product obligations.

## Independent HTTP and state checks

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/run_gate.py \
  --tier 2 --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1 \
  --screenshots /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0-screenshots \
  --simulator-directory /srv/df/b/starfield-buildathon-2026/challenges/exposure/test \
  --seed 301582645817185503 --seed 7578641149725521181 --maximum-seed 4190122786288557594
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/run_gate.py \
  --tier 2 --volume-transfer-only --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/run_gate.py \
  --tier 2 --legacy-baseline-only --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1
```

The native HTTP battery passed all eight applicable candidate checks in 17.042 seconds. The frozen Stage 1 regression battery passed all 13 applicable candidate checks in 17.366 seconds, using the documented plain-field projection for old assertions. The Stage 2 starting policy passed its nine-case suite in 1.874 seconds and all 14 frozen Stage 1 tests, including the original starting-policy fixture, in 2.525 seconds. Byte-exact migration of ten historical replies on Stage 2 was checked after hard restart, covering accepted and refused responses, role rotation and a previously keyed early path refusal.

At capacity, the Stage 2 native battery held 20 teams, 300 deployments, 100 ecosystem/package identities, 3,000 releases, 600 advisories, 30 packages per deployment, 180 plan days and 180,000 open exposures. Both 50-way races returned one logical effect with exact repeats and 409 conflicts. After a yank and a freeze the 1,000-slot plan contained all 8,671 legal upgrades, consuming 327 slots. Hard restart preserved replies and fleet state.

The supplemental Stage 1 donor populated those same capacity dimensions, with all packages in plain. All 50 simultaneous imports of its 1,872,001-byte archive returned 204. The 73,044-byte historical plan replayed byte-for-byte before and after hard restart, and fresh reads carried `ecosystem: plain`. The check took 15.283 seconds.

| Timing or configuration | Observed | Handoff limit |
| --- | ---: | ---: |
| Isolated runtime | 2 vCPU, 3 GiB, internal Docker network, zero IPv4 default routes | 2 vCPU, 3 GiB, runtime outbound access disabled |
| Slowest observed first health | 0.713536 s | 30 s |
| Slowest hard restart to health | 0.731894 s | 30 s |
| Slowest ordinary request across HTTP batteries | 0.294083 s | 0.5 s |
| Slowest Stage 2 native 1,000-slot plan | 0.286374 s | 0.5 s |
| Slowest reset | 0.088241 s | 5 s |
| Slowest import, 50 concurrent Stage 1 archives | 0.341001 s | 5 s |

## Dashboard and documented sample

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/documented_gate.py \
  /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --tools /srv/df/b/band-work/scratch/examiner/s1-quality-tools/bin \
  --scratch /srv/df/b/band-work/scratch/examiner \
  --screenshots /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0-screenshots --deadline 1797426889
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/run_gate.py \
  --tier 2 --browser-only --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1 \
  --screenshots /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0-reviewed-screens
```

The browser checked named test IDs and literal content using keyboard at 1280 × 800, 768 × 900, and 360 × 800, and pointer at 1280 × 800. Each passed unopened, held-loading, populated, filtered, empty, refreshed, missing/unknown/wrong-role credentials, recovery, delayed superseded response, and exact large integer cases. The initial browser run took 18.632 seconds, and the separate all-viewports review with the select popup closed and additional scrolled mobile screenshots took 19.047 seconds. Browser requests stayed on the service origin. Screenshot review verified visible loading text and focus outlines, readable text and state badges, aligned cards and rows, and no viewport overflow. Large integers wrap within their fields on narrow screens.

The literal documented build and start commands ran with a newly created Docker container BuildKit builder and empty application cache, selecting the documented name, port and empty volume. The base image is pinned by digest and the Zstandard dependency is pinned to 0.25.0. All tracked Stage 2 files are regular files. The standalone folder supplied the build context.

The documented service reached health in 0.438896 seconds. The documented sample command took 0.579257 seconds. The printed address opened in Chromium and the protected credential file had mode 0600 inside and outside the container. The dashboard showed three rows across three ecosystems, covering open, overdue and exploited. The crane filter showed the empty state. The sample and server logs contained no access credential.

The documented unit test command passed 29/29. Ruff 0.15.7 confirmed 11 files formatted and lint passed. Mypy 1.19.1 reported no issues in 11 source files. Its default check noted that it skips bodies of untyped functions. Node 22.20.0 passed `node --check dashboard.js`. Formatter, lint and type error counts remained zero.

## Paired workloads against the starting policy

One Stage 2 profile, with three fresh seeds chosen after pin and absent from the development and Builder tables. The supplied World ran from the task-material simulator directory, through HTTP with a 0.5-second ordinary limit and a 5-second reset margin. All six play and audit runs passed. The starting-policy switch and candidate used the same service tree.

| Profile and size | Seed | Starting loss | Candidate loss | Score | Starting wall / candidate wall | Starting peak HTTP / candidate peak HTTP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stage 2 default, 90 days, 200 deployments | 301582645817185503 | 49,194,542 | 21,491,456 | 56.3 | 18.468338 / 20.547149 s | 0.033257 / 0.036009 s |
| Stage 2 default, 90 days, 200 deployments | 7578641149725521181 | 45,340,011 | 18,076,899 | 60.1 | 19.666615 / 22.568983 s | 0.023220 / 0.022857 s |
| Stage 2 maximum, 180 days, 300 deployments | 4190122786288557594 | 198,338,629 | 55,337,930 | 72.1 | 49.647259 / 53.684188 s | 0.046368 / 0.029474 s |

The two default quarters averaged 58.2 points. Every measured candidate loss improved on starting loss. The largest pair exercised 600 advisories, 1,250 releases, 55 yanks and 44 freezes. Applying days and deployment scaling to the slowest default run projects 67.707 seconds for one maximum run, against 53.684188 seconds measured. The complete paired suite took 184.844 seconds.

## Obligation coverage

| IDs | Evidence or next owner |
| --- | --- |
| O2.1 and continued O1 IDs | Named suite 1, prior independent battery, unchanged Stage 1 source, pure-copy ancestry, maximum real migration and historical byte checks. |
| O2.101–241 where present | Namespace, version ladders, exact spelling, equivalent identities, invalid nested versions and ecosystem filters. |
| O2.301–305 and O2.801–804 | Independent grouped-capacity enumeration, starting-policy grouped reuse, simulator plan checks, unyanked release spelling and candidate fallback tests. |
| O2.401–506 where present | Yank and freeze role matrix, inclusive intervals, same-day eligibility, error precedence, 50-way races and durable reply checks. |
| O2.601–603 | Real Stage 1 raw bytes, cross-instance transfer, refusal and success replays, Stage 2 capacity import and hard recovery. |
| O2.701–717, H2.5–6 | Same-origin browser contract, exact text, state screenshot review and literal cold sample. |
| H2.1–4 | Frozen folder and initial pure copy, pinned standalone Docker delivery, documented tests, full timing and capacity, policy switch and invalid-output fallback. |
| H2.7, H2.10 | Registered paired rounds and mean-gain stop decision in `records/s2-rounds.md`, fresh default and maximum work in this record. |
| H2.8–9, H2.11 | Independent suite ancestry, both named modes and weighted reports, expected offline output, continued ledger and fault comparison. |
| H2.12 | Lead owns the exact-revision Stage 2 close record. |

Gate logs and statuses are at `/srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0-{isolated,offline,full,docs,volume-transfer,browser-review,legacy-baseline}.{log,status}`.

## Post-acceptance fault comparison

After the acceptance decision, the two mutations ran in disposable copies under the heavy lock. The comparison exited 0 and took **48.514 of 120 seconds**.

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s2/faults.py \
  --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0/stage-1 \
  --task-root /srv/df/b/starfield-buildathon-2026 --scratch /srv/df/b/band-work/scratch/examiner \
  --checks /srv/df/b/band-work/checks --label 17fa2f0
```

| Seeded fault | Ledger ID | Supplied isolated checks | Independent result |
| --- | --- | --- | --- |
| Echo the equivalent request spelling when yanking a release | O2.402 | Suite 1 8/8 and suite 2 12/12, missed fault | Caught in `Contract.test_04_grouped_slots_yanks_and_inclusive_freezes` |
| Show overdue ahead of exploited when both flags hold | O2.716 | Suite 1 8/8 and suite 2 12/12, missed fault | Caught by the desktop keyboard dashboard state check |

The comparison log and status are at `/srv/df/b/band-work/scratch/examiner/s2-t2-17fa2f0-faults.{log,status}`. The exact-revision gate identified no Stage 2 product defects or carry-forward gaps.
