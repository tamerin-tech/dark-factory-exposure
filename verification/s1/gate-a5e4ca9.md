# Stage 1 exact-revision gate

**ACCEPTED** on 2026-12-16 at 11:51:35 UTC. Main revision `a5e4ca913962bc4280c0654771961c9c9392f069`, Stage 1 tree `1bfbb3022ba3e064c0194577992456619ea36ae2`.

A separate fresh clone at `/srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9` was detached at the full revision and clean after testing. [Tier 1 evidence](tier-1-a5e4ca9.md) covers the same revision. The pre-implementation HTTP suite commit `6328d20ceec3712b6224063967d1d205b8e12d67` is an ancestor and contains no Stage 1 product tree. The maximum-density verification fixture was added in `07e0d0d8d38fa3ce10937059299d3a1bd38d6ca4`.

## Named checkers

From `/srv/df/b/starfield-buildathon-2026` under the heavy lock, with bytecode writes disabled:

```sh
.venv/bin/python -m harness run --track exposure --mode isolated \
  --build /srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9/stage-1 \
  --implementation-stage 1 --stages 1 --out /srv/df/b/band-work/checks/s1-examiner-t2-a5e4ca9 \
  --health-timeout 30
.venv/bin/python -m harness check /srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9 --track exposure
```

The isolated run exited 0. Its report identifies the exact revision and mode. Eight checks passed out of eight in one weighted file, for a pass rate of **1.0** against the required **0.5**. The report lists zero failures, errors, skips, leaks and fabrications. Exact result lines:

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s1-examiner-t2-a5e4ca9/stage-1.log)
highest contiguous stage: 1
report: /srv/df/b/band-work/checks/s1-examiner-t2-a5e4ca9/report.json
```

The offline check exited 1 with the two expected lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

The isolated pytest log contains the same read-only cache warning as Tier 1. Neither named checker printed an additional product obligation.

## Independent HTTP and quality evidence

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s1/container_gate.py \
  --tier 2 --stage-directory /srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9/stage-1 \
  --probe-python python --simulator-directory /srv/df/b/starfield-buildathon-2026/challenges/exposure/test \
  --seed 1222236959201975838 --seed 7369827331548243900 --maximum-seed 3295144589634228760
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s1/documented_gate.py \
  /srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9/stage-1 \
  --tools /srv/df/b/band-work/scratch/examiner/s1-quality-tools/bin --deadline 1797423413
```

Both commands exited 0. The candidate passed all 13 applicable checks. The baseline-specific check ran with the starting policy selected, where it and all nine baseline contract checks passed. The exact candidate battery took 18.669 seconds. It covered malformed and invalid inputs at each body depth, precedence, caller separation and concealment, paging, version and day boundaries, independent risk and loss arithmetic, lifecycle, cross-instance transfer and replay of effective and refused responses. There was no earlier service format to migrate at Stage 1.

At capacity the candidate held 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 packages per deployment, 180 days of plan state and 180,000 open exposures. A 1,000-slot plan filled all slots with distinct deployment/package pairs. Fifty in-flight requests then raced for the same day's plan using repeated bodies, conflicting bodies under one key, and distinct keys. The one accepted logical plan and all remembered responses remained consistent after export, reset, import and a hard restart on the same disk.

| Timing or configuration | Observed | Handoff limit |
| --- | ---: | ---: |
| Isolated runtime | 2 vCPU, 3 GiB, internal network, zero IPv4 default routes | 2 vCPU, 3 GiB, no runtime outbound access |
| Initial health, slowest of candidate, receiver, baseline | 0.662260 s | 30 s |
| Maximum-density hard restart to health | 0.724764 s | 30 s |
| Slowest ordinary HTTP request, 1,000-slot plan | 0.270972 s | 0.5 s |
| Largest observed exposure export | 0.056995 s | 0.5 s |
| Slowest reset | 0.082919 s | 5 s |
| Slowest import | 0.281709 s | 5 s |

The full Docker build with a pinned base and `--pull --no-cache` took 2.169 seconds. The documented build and start line was also run verbatim from the clean clone, selecting a newly created Docker container BuildKit builder with an empty cache. The documented port answered health in 0.447772 seconds. The documented test command passed 14/14. Ruff 0.15.7 confirmed that all seven files were formatted and lint passed. Mypy 1.19.1 reported no issues in seven files. Its default check noted that it skips the bodies of untyped functions.

The pinned base image is specified by digest. The delivered source has standard-library imports and local modules. The Stage 1 directory contains regular tracked files, with no submodules or symlinks. Its Docker build context contained only the standalone folder, and runtime persistence uses its declared `/data` storage. `README.md`, `FACTORY.md`, `LICENSE` and `mandates/` match starting main. Request logging is disabled in the HTTP handler, and no credentials were detected in the tested container logs. Planner source uses request state and count-bounded loops without a wall clock. The documented unit test for invalid-proposal fallback passed.

Logs and exit statuses are at `/srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9-{isolated,offline,full,docs}.{log,status}`.

## Paired workloads against the starting policy

One Stage 1 profile. Seeds were selected after Lead's pin and differ from the published development rounds and Builder runs. The supplied simulator ran from its task-material directory through HTTP against clean policy instances. Every `World.play` completed and every `world_1.audit` passed.

| Profile and size | Seed | Starting loss | Candidate loss | Score | Starting wall / candidate wall | Starting peak HTTP / candidate peak HTTP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stage 1 default, 90 days, 200 deployments | 1222236959201975838 | 63,297,629 | 29,214,264 | 53.8 | 17.072819 / 16.353385 s | 0.020192 / 0.028819 s |
| Stage 1 default, 90 days, 200 deployments | 7369827331548243900 | 59,456,891 | 32,507,090 | 45.3 | 18.045784 / 17.133123 s | 0.017746 / 0.026152 s |
| Stage 1 maximum, 180 days, 300 deployments | 3295144589634228760 | 294,818,223 | 125,492,831 | 57.4 | 39.259096 / 37.120137 s | 0.021782 / 0.039989 s |

The two default quarters averaged 49.55 score points. All three candidate losses were below their paired starting losses. The complete simulator battery took 145.212 seconds including generation and audit. Scaling the slowest default total by days and deployment count gives a roughly 54.1 s maximum-size allowance for one run. The measured maximum run was 39.259096 s and its slowest ordinary request was 0.039989 s.

## Obligation coverage

| IDs | Evidence or next owner |
| --- | --- |
| O1.1–10, O1.301–314, O1.401–413 | Contract, validation battery and clean Git ancestry. |
| O1.201–212 | Literal documented cold build, isolated Docker limits, full-density race and hard recovery. |
| O1.501–514, O1.601–603, O1.701–708, O1.801–812 | Caller matrix, token rotation, release, advisory and inventory contracts, with independent simulator audit. |
| O1.901–912, O1.1001–1007, O1.1101–1106 | Exposure lifecycle, risk, paging, exact small loss recomputation, plan legality and default/maximum simulator audits. |
| O1.1201–1207, O1.1301–1305 | Retry, early path refusal replay, cross-instance transfer, invalid import atomicity, full-density conflict race and hard recovery. |
| O1.1401–1405, H1.5, H1.8, H1.14 | Starting-policy fixture, candidate fallback unit test, `records/s1-rounds.md` selection and stop record, post-pin paired losses and timings. |
| H1.1–4, H1.6 | Cold documented build, source and root file checks, formatter, lint, type and unit tests, isolated runtime and timing. H1.2 and the predecessor-copy portion of H1.3 apply from Stage 2. |
| H1.7, H1.9–11 | Pre-implementation suite ancestry, host and isolated evidence, signed-off ledger audit, prescribed locks, offline output and recorded fault comparison. |
| H1.12–13 | Lead owns the Stage 1 close record and the final four-stage report respectively. |

## Post-acceptance fault comparison

The exact Stage 1 directory was copied to two disposable directories and checked under the heavy lock after the acceptance decision. The command exited 0 and took **20.153 of 120 seconds**.

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s1/faults.py \
  --stage-directory /srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9/stage-1 \
  --scratch /srv/df/b/band-work/scratch/examiner --checks /srv/df/b/band-work/checks \
  --task-root /srv/df/b/starfield-buildathon-2026 --label a5e4ca9
```

| Seeded fault | Ledger IDs | Supplied isolated checker | Independent HTTP battery |
| --- | --- | --- | --- |
| Treat the due day itself as overdue in exposure reads | O1.907 | 8/8 passed, missed fault | Caught in `Contract.test_02_exposure_lifecycle_and_risk_recomputation` |
| Include the cursor record itself at the start of the next page | O1.908, O1.910 | 8/8 passed, missed fault | Caught in `Contract.test_06_paging_filter_and_order` |

The log and status are at `/srv/df/b/band-work/scratch/examiner/s1-t2-a5e4ca9-faults.{log,status}`. No Stage 1 product defects or carry-forward gaps were identified at the exact-revision gate.
