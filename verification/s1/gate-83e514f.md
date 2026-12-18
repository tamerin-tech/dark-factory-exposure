# Stage 1 candidate verification

Candidate `83e514fd5173852a58880ae561ee2f47feac4285`, repository tree `b40859d1921be4b13bf5ab9a5f2b47945b5a5afc`, service tree `c24a705181879127c734bb65a1bf25f97e51982f`. The delivery and close handoff both named this revision. The pin `f16b898a9b1a42b6c072025e5eb8f726cf66132f` is an ancestor. The source review found only Python standard-library or local service imports, no symlinks or Git submodules, an image digest pin, and no changes to protected root paths.

**Verdict ACCEPTED.** The full gate started at 08:31 UTC and completed at 08:42:34 UTC. The 180-day pair had begun before the 08:41:28 new-work cutoff. Its results arrived during the close window.

Tier 1 and tier 2 used separate detached clones at `/srv/df/c/band-work/scratch/examiner/s1-tier1-83e514f` and `/srv/df/c/band-work/scratch/examiner/s1-tier2-83e514f`. Each suite used its clone's committed verification code. Heavy work ran detached under `/srv/df/c/band-work/locks/heavy.lock`.

## Supplied checkers

- Tier 1 host checker. `stage 1: pass` and `highest contiguous stage: 1`. All 8 tests in the reported file passed. [report.json](/srv/df/c/band-work/checks/s1-examiner-1/report.json)
- Tier 2 isolated checker. `stage 1: pass` and `highest contiguous stage: 1`. The only reported file passed 8/8, so the weighted file pass rate is 1.0, above the required 0.5. [report.json](/srv/df/c/band-work/checks/s1-examiner-2/report.json)
- Tier 2 offline checker exited 1, with exactly the prescribed missing-room output.

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

  [Tier 2 log](/srv/df/c/band-work/scratch/examiner/s1-tier2-83e514f.log)

## Independent tests and measurements

- Tier 1 passed 7/7 independent contract groups, isolated readiness, the literal §14 behavior through HTTP, and the container log check. Longest ordinary request was 0.059 s. The reset/import peak was 0.013 s. [Tier 1 log](/srv/df/c/band-work/scratch/examiner/s1-tier1-83e514f.log)
- Tier 2 passed 12/12 independent groups, including 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 installed packages per deployment, 180 service days and 180,000 open exposures. The 50-way identical, two-body and distinct-key races passed with exactly one effect, expected replays or conflicts, and no internal error. The capacity group took 90.251 s.
- At tier 2, ordinary request peak was 0.297 s against 0.5 s. Reset/import peaked at 1.665 s against 5 s. Initial isolated readiness took 0.683 s against 30 s. An immediate SIGKILL exited 137, same-container readiness after restart took 0.438 s, and all success/refusal response bodies and statuses replayed. Export into a second isolated container passed the same historical probes.
- Isolation used separate internal Docker networks with the services' only network attachments on those bridges. Requests used the supplied `PORT` on resource-limited containers with 2 vCPU and 3 GiB. Team and role isolation passed. A scan of service logs after writes, refusals and rotation found neither authorization headers nor submitted credential values.
- A no-cache Docker build passed, followed by the literal documented build/start commands, a successful health probe, the sample-data load and 14/14 documented unit tests.

## Objective

Three separate seeds were drawn after the 08:21:28 UTC pin. The pinned policy and selectable §14 baseline each ran the same quarter per pair under 2 vCPU, 3 GiB and isolated networking. The supplied `world_1` and its final audit ran in place. The score is `held.quarter_score(optimized_loss, baseline_loss)`.

| Workload | Seed | Baseline loss | Optimized loss | Score | Baseline wall / peak request | Optimized wall / peak request |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Default, 90 days | 2146977482 | 78,744,624 | 33,266,933 | 57.8 | 61.02 s / 0.0582 s | 60.70 s / 0.0590 s |
| Default, 90 days | 96149445 | 56,159,204 | 33,044,987 | 41.2 | 59.40 s / 0.0584 s | 60.00 s / 0.0596 s |
| Largest, 180 days | 1886754076 | 198,727,889 | 75,267,505 | 62.1 | 126.91 s / 0.1229 s | 127.56 s / 0.0931 s |

Default mean score is 49.5. A simple 90-to-180-day projection is 119–122 s per run before increasing the other generator dimensions. Actual largest workloads took 126.91 and 127.56 s across 11,081 and 10,426 timed calls respectively. Every paired optimized loss was below baseline. [Tier 2 log](/srv/df/c/band-work/scratch/examiner/s1-tier2-83e514f.log)

## Quality

The Stage 1 quality baseline is Ruff 0.15.7 and mypy 1.19.1, the tool versions confirmed by Lead. Independently rerunning in the exact tier-2 clone gave `7 files already formatted` and `All checks passed!` for `ruff format --check .` and `ruff check .`, and `Success: no issues found in 7 source files` for `mypy --check-untyped-defs .`. The exploratory rerun with Ruff 0.11.13 and mypy 1.16.1 also passed those commands.

The first tier-2 wrapper exited nonzero on its lint step with Ruff 0.17.8. That version's defaults reported three `BLE001` findings and one `I001` finding. Its format check passed, as did its `E4,E7,E9,F` check and the separate mypy 2.5.0 check. Stage 1 establishes the quality baseline. The executable versions and the complete expanded lint result are recorded so later stages can use the same rule set. [Tier 2 log](/srv/df/c/band-work/scratch/examiner/s1-tier2-83e514f.log)

## Obligation evidence

| Rows | Evidence |
|---|---|
| O1.001–O1.005, O1.008, O1.009 | Package audit, HTTP lifecycle, startup/auth matrix, exact large integers, concurrent and retry tests. |
| O1.006–O1.007, O1.023, O1.062–O1.067 | Plan oracle including out-of-window and in-window days, disjoint ranges, numeric versions and read-before/after. Capacity races, baseline fixture and simulator audits. |
| O1.010–O1.020, O1.027 | Documented clean and isolated runs, half-margin times, full-volume load, hard restart and durable replay. |
| O1.021–O1.026, O1.028–O1.038 | Shape and per-field validation, malformed route matrix, precedence, reset atomicity, cross-team scope, large exact days, role/rotation checks. |
| O1.039–O1.051 | Lifecycle, validation and plan fixtures, duplicate transitions and scanner-after-plan simulation. |
| O1.052–O1.061, O1.068–O1.069 | Exposure opening and reopening, due-date thresholds, risk recomputation, pagination and team filtering. |
| O1.070, O1.079–O1.080 | Literal §14 fixture and paired auditable simulator runs. |
| O1.071–O1.078 | Key-length boundary on each mutation, caller-scoped replay and rotation, same-container crash and cross-instance transfer, invalid import. |
| H1.01–H1.04 | Standalone stage tree, packaged tests and code map, documented startup, selectable §14 baseline. H1.02 applies from Stage 2. |
| H1.05–H1.09 | Paired scores, post-acceptance fault report, timing, clean build and quality, credential log scan. |
| H1.10–H1.12 | Isolated 1.0 file pass rate, prescribed offline output, path and provenance review. |
| H1.13–H1.15 | Lead's pin and round evidence, exact revision and fresh clone, validity guard and fallback in `planner.py`, component tests and HTTP parity evidence. |

Stage 1 has no prior data version or UI. Its transfer check covers independent current-version instances. No runtime timing check used a larger CPU or memory allowance than the spec.

## Post-acceptance faults

The same accepted service tree was copied into four disposable locations after the verdict. Each copy got one mutation and was removed after both checks. The accepted source tree was unmodified.

| Seeded fault | Independent assertion | Supplied isolated suite |
|---|---|---|
| Count an exposure overdue on its fix-by day | Summary showed 2 overdue where 0 were due to be counted. | 8/8 passed |
| Shorten the idempotency key maximum to 199 characters | The valid 200-character release key returned 422 instead of 201. | 8/8 passed |
| Reject a zero-slot plan | The valid zero-slot plan returned 422 instead of 201. | 8/8 passed |
| Include the current cursor row in the next page | The old cursor occupied the first slot and shifted the expected page. | 8/8 passed |

The independent battery caught 4/4. The supplied isolated suite caught 0/4. The fault comparison exited 0. [Fault log](/srv/df/c/band-work/scratch/examiner/s1-fault-83e514f.log)
