# Stage 4 independent gate

Candidate `907fee18c0c21a1fa688d6d2c8b1483c6308e67f`, repository tree `3c6171ea9a0d69298dd06c9aa695850542538dbb`, product tree `66b4e05693498ee19b152c2e909f0053a719abc5`. Tier 1 used a detached clone at `/srv/df/b/band-work/scratch/examiner/s4-t1-907fee1`. The close gate used the separate fresh clone at `/srv/df/b/band-work/scratch/examiner/s4-t2-907fee1`.

**BLOCKED, V4.1.** The exact candidate twice exceeded the ordinary request margin in the independent 50-request dependency-plan wave. Builder owns the fix window.

## V4.1, O1.209 and H4.3

> Per-request timeout | 1 s (10 s for `POST /_test/reset` and `POST /_test/import`)

The house requirement uses half the written limit. The independent client allows 0.5 s for `POST /plans`. The test loads 300 deployments, 3,000 releases, 600 advisories and 180,000 open exposures. Each deployment has a legal simultaneous 30-package dependency ring. At day 179 the caller releases 50 plan requests together, mixing same-key byte-for-byte retries, same-key body conflicts and different keys. The permitted winning budgets are 31, 32 or 33 slots. Each can legally install the 30 shared groups, covering 9,000 individual upgrades.

The initial full check recorded a peak of **0.520047 s** in the ring request wave. The focused unchanged-revision repeat recorded **0.530748 s**. Both checks exited 1 on the response margin. These measurements describe end-to-end HTTP time from the verifier. The 1,000-slot producer results below cover a different capacity fixture.

From `/srv/df/b/starfield-buildathon-2026` under `/srv/df/b/band-work/locks/heavy.lock` with Python bytecode writes disabled:

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s4/run_gate.py \
  --tier 2 --legacy 3 \
  --stage1-directory /srv/df/b/band-work/scratch/examiner/s4-t2-907fee1/stage-1 \
  --stage2-directory /srv/df/b/band-work/scratch/examiner/s4-t2-907fee1/stage-2 \
  --stage3-directory /srv/df/b/band-work/scratch/examiner/s4-t2-907fee1/stage-3 \
  --stage4-directory /srv/df/b/band-work/scratch/examiner/s4-t2-907fee1/stage-4 \
  --select s3.Contract.test_11_capacity_history_and_concurrent_bundle_replays
```

The initial and repeat logs are `s4-t2-907fee1-contracts.log` and `s4-t2-907fee1-ring-recheck.log` in `/srv/df/b/band-work/scratch/examiner/`. The paired workload run was interrupted after blocking this revision, releasing the heavy lock for the fix window. Fresh paired scores and the remaining independent 1,000-slot, archive and post-acceptance checks belong to the next exact gate.

## H4.1, H4.8 and H4.9

The Stage 4 product tree equals Builder's tested tree at `e30dab29a52b414740d7eea86bff11c2556c62db`. The prior product trees are Stage 1 `1bfbb3022ba3e064c0194577992456619ea36ae2`, Stage 2 `6142dddad9c87cc4e94116d840ffdd4947880e54` and Stage 3 `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578`. The protected root files match the accepted Stage 3 revision. All tracked Stage 4 files are regular files. The Dockerfile builds using the Stage 4 folder as its context, and the base image and Zstandard dependency are pinned.

The [opening ledger audit](ledger-audit.md) covered 49 specification and 14 house rows. The specification-only suite was committed at `b15cef80494f91f6cd9b1e01dce18c088a6ad1a3` before Stage 4 implementation inspection. Supplemental verifier fixtures run against the same frozen product builds.

The named host command passed all four suites with highest contiguous stage 4. The isolated gate used the authorized final-stage repository mode. It built Stage 4 and used the corresponding accepted donor for each transfer. Each suite has one weighted file.

| Suite | Host | Isolated | Weighted file pass |
| --- | ---: | ---: | ---: |
| 1 | 8/8 | 8/8 | 1.0 |
| 2 | 12/12 | 12/12 | 1.0 |
| 3 | 6/6 | 6/6 | 1.0 |
| 4 | 6/6 | 6/6 | 1.0 |

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s4-examiner-907fee1-isolated/stage-1.log)
  stage 2: pass  (log: /srv/df/b/band-work/checks/s4-examiner-907fee1-isolated/stage-2.log)
  stage 3: pass  (log: /srv/df/b/band-work/checks/s4-examiner-907fee1-isolated/stage-3.log)
  stage 4: pass  (log: /srv/df/b/band-work/checks/s4-examiner-907fee1-isolated/stage-4.log)
highest contiguous stage: 4
claimed stage: 4 on the shipped checks
```

Both modes exited 0. The isolated `report.json` is beside the stage logs. The host report is `/srv/df/b/band-work/checks/s4-examiner-t1-907fee1-host/report.json`. The checker printed no new product obligation. The candidate offline check exited 1 with the expected output:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Cold Docker and sample

The literal build and start commands used a fresh BuildKit builder. Health took 0.444135 s from container start, and the documented Docker sample command ran in 0.426255 s. The sample dashboard displayed three exposures. The verifier observed a recorded acceptance and an amended advisory through HTTP and compared live and latest-known exposure reads. The access files had mode 0600, and the sample output and service logs passed the credential check.

The documented test command passed 58/58. Ruff passed formatting and lint for all 14 Python files. Mypy reported no issues under its default rules, and Node passed the JavaScript syntax check. See `/srv/df/b/band-work/scratch/examiner/s4-t2-907fee1-documented.log` and screenshots at `/srv/df/b/band-work/checks/s4-examiner-907fee1-sample`.

## Independent contract, browser and migration evidence

The corrected Tier 1 run passed 14 current contract cases, 13 Stage 1 cases, eight Stage 2 cases and 12 Stage 3 cases. It also passed the desktop keyboard smoke. The first run revealed two verifier defects. The composed-floor donor needed a release matching its scan version, and the continued Stage 1 precedence test needed a scan more than 14 days behind to exercise `stale_time` in Stage 4. Verifier commit `d0bb222031ac93b71b9fa00331d1e4d33b4963c6` fixes those cases. The independent rerun used the same Stage 4 product tree and exited 0.

The full native temporal workload completed 54,000 scan requests over 180 days at 300 deployments, 100 packages, 3,000 releases, 600 advisories, 180,000 peak open exposures and 50 requests in flight. It compared reconstructed and known exposure counts as each successive late scan wave changed an earlier date. Those counts also passed after native export and import. Maximum scan, export and import times in that battery were 0.374320, 0.319587 and 2.584205 s. The full native runner also contains the initial composed-floor fixture failure. The corrected composed-floor case passed in the rerun.

Transfers used genuine Stage 1–3 donors. The composed transfer checked Stage 2's day-7 `as_of` floor and Stage 3's distinct day-12 floor for `known` reads and late scans. The separate pre-storage donor `fb3ee1730254954f7eeacf7e71ad49780ce91f5e` wrote three accepted plans and an already-planned refusal. All four exact wire replies survived direct import, another native round trip and SIGKILL. The terminal withdrawal fixture retained pre-withdrawal history after a subsequent late scan and hard recovery while refusing a new amendment and acceptance.

The independent acceptance workload wrote 90,000 records, including 45,000 overlapping records for the same deployment and advisory pairs. Against 180,000 open exposures, 50 simultaneous distinct historical summary requests matched independently computed open, overdue, exploited and risk fields. Their peak was 0.125897 s before import and 0.107379 s after native import and SIGKILL. The retained archive also passed exact exposure-level maximum-until checks and expiry-day risk checks. Hard recovery took 1.324587 s. The selected workload command exited 0 after 253.333 s.

The dashboard passed desktop, tablet and mobile keyboard checks at 1280 × 800, 768 × 900 and 360 × 800 and desktop pointer checks. The suite exercised the unopened, loading, populated, filtered, empty, refreshed, access error and recovery states, a superseded response and exact large integers. Screenshot review showed visible focus outlines and loading text, legible state colors and no horizontal overflow. The full browser check ran in 19.751 s. Screenshots are at `/srv/df/b/band-work/checks/s4-examiner-907fee1-browser`.

## Preflight evidence

The first dense 1,000-slot candidate plan measured 0.6155 s at Builder revision `4e8ef5fb45e6d2381e2cc9388d34c30d4c420a99`. Optimization `fb1e6b09dea51d18b6798e24eb597b48152d098d` kept the exact pinned ordered upgrades in six capacity cases and 4,000 generated comparisons. Its short dense HTTP probe peaked at 0.4312 s and the maximum dependency-ring probe at 0.4429 s. The 180-plan archive test at `2eb2b58` retained exact response bytes and exposed a 0.5689 s range-amendment wave. Both timing paths are covered in the final product tree.

On Builder's final matching product tree, the 180-day candidate plan peaked at 0.4954 s and its complete repeat at 0.4082 s. Baseline plans peaked at 0.4415 s. Across those runs the largest range-amendment time was 0.1939 s, import was 2.7761 s and hard restart was 2.5843 s. The original 90,000-acceptance history run had a connection failure. The acceptance-index retest peaked at 0.1156 s for 50 distinct histories before import and 0.1002 s afterward. Final matching-tree producer evidence records a 0.1166 s distinct-summary peak. The first Interrupted smoke run received no HTTP status for a release on day 59. The same seed passed on retry with a 0.0484 s peak.

The named producer logs and status files are under `/srv/df/b/band-work/scratch/builder/` and `/srv/df/b/band-work/scratch/specialist/`. The fresh-clone gate uses new seeds and records separate request timing.
