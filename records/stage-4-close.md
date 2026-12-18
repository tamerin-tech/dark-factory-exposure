# Stage 4 close

**ACCEPTED** `73f2de2a76a1f020d90a6bb0a92ce119e64ebbd9`.

| Item | Git object |
|---|---|
| Accepted repository tree | `bf60b490270e16db176dae21c16dd1b485672c2b` |
| Delivered Stage 4 tree | `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899` |
| Frozen Stage 1 tree | `c24a705181879127c734bb65a1bf25f97e51982f` |
| Frozen Stage 2 tree | `d30d525d8cb2ec07390e1123067038b71590800e` |
| Frozen Stage 3 tree | `3346d37b788bc49563777c4fd57fb7e9533e443b` |
| Policy pin | `becd3471c787b863a7bd564808194b134ee4d8ab` |
| Exact V4.1 correction | `5c67f2e96d1918a86ddfe798dd96969362b21ef9` |
| Examiner verification merge | `18edd708f1b03fc75a6baecf77a46038431db710` |

Opened at 12:08:54 UTC on December 18, 2026. The two-thirds cutoff was 13:48:54 and Specialist declared the pin at 13:49:07. The exact gate handoff completed at 13:59:15. The new-work cutoff was 14:38:54. The running gate exited 0 at 14:46:16, 157 minutes and 22 seconds after opening. Examiner's verdict arrived at 14:47:19, before the 14:48:54 fix-window end.

## Checks

| Run | Exact result lines | Pass counts and weighted file rates |
|---|---|---|
| Builder host suites 1–4 | `stage 1: pass`, `stage 2: pass`, `stage 3: pass`, `stage 4: pass`, `highest contiguous stage: 4` | 8/8, 12/12, 6/6 and 6/6. All 1.0. |
| Isolated suites 1 and 4, previous Stage 3 | `stage 1: pass`, `stage 4: pass`, `highest contiguous stage: 1` | 8/8 and 6/6. Both 1.0. |
| Isolated suite 2, previous Stage 1 | `stage 2: pass`, `highest contiguous stage: 0` | 12/12. Rate 1.0. |
| Isolated suite 3, previous Stage 2 | `stage 3: pass`, `highest contiguous stage: 0` | 6/6. Rate 1.0. |
| Offline | Prescribed missing `room.json` line and `1 problem(s)` | Expected exit 1. |

- The independent battery passed 10 continuing Stage 1 groups, 11 Stage 2 and 3 groups, three Stage 4 groups and four exact starting-policy groups. The three direct migrations kept completed replay bytes. Stage 4 retained both earlier history and the distinct Stage 3 scan and knowledge floors. Native snapshot import and hard recovery preserved both knowledge views and successful and refused replies.
- At 180,000 exposures and 50 concurrent requests, both policies returned zero upgrades at 29 slots and 9,000 at 30. Starting and optimized peaks were 0.272 s and 0.274 s at 29 slots and 0.245 s and 0.247 s at 30. Fifty distinct late scans after import and hard restart peaked at 0.268 s and 0.276 s. Earlier-knowledge pages peaked at 0.249 s. Full-fleet starting-policy snapshot import took 1.573 s. Restart readiness peaked at 0.483 s.
- The clean build, literal start and literal sample passed. Docker ran 61 test cases with six Chromium skips. The host passed all 61. Ruff 0.15.7 format and lint and mypy 1.19.1 passed. Independent browser checks verified accepted risk, both date controls, recovery from invalid dates, superseded responses and earlier dashboard behavior across three widths and dark mode. Credential-safe log scans passed.
- See [Examiner's exact gate](../verification/s4/gate-73f2de2.md), [paired run log](/srv/df/c/band-work/scratch/examiner/s4-exact-73f2de2.log), [Builder host report](/srv/df/c/band-work/checks/s4-builder-07/report.json), [isolated suites 1 and 4](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-1-4/report.json), [isolated suite 2](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-2/report.json) and [isolated suite 3](/srv/df/c/band-work/checks/s4-examiner-exact-73f2de2-3/report.json).

## Fresh paired scores

| Workload | Seed | Starting loss | Optimized loss | Starting score | Optimized score | Peaks, starting / optimized (s) |
|---|---:|---:|---:|---:|---:|---:|
| Standard default | 1323097354 | 272,734,672 | 128,569,736 | 0.0 | 52.9 | 0.0645 / 0.1226 |
| Standard default | 1678771409 | 165,708,543 | 54,608,295 | 0.0 | 67.0 | 0.0843 / 0.0749 |
| Standard largest | 422309510 | 1,170,231,880 | 364,794,415 | 0.0 | 68.8 | 0.2754 / 0.1387 |
| Shared default | 422229466 | 300,050,330 | 63,700,782 | 0.0 | 78.8 | 0.1044 / 0.1428 |
| Shared default | 1270050000 | 501,307,413 | 127,976,354 | 0.0 | 74.5 | 0.0882 / 0.0766 |
| Shared largest | 492646228 | 1,273,146,891 | 288,174,766 | 0.0 | 77.4 | 0.2765 / 0.1032 |
| Staggered default | 1262053925 | 278,380,777 | 86,536,528 | 0.0 | 68.9 | 0.0832 / 0.0752 |
| Staggered default | 1417264443 | 293,768,079 | 100,289,103 | 0.0 | 65.9 | 0.0870 / 0.0710 |
| Staggered largest | 111902050 | 1,490,230,366 | 359,331,479 | 0.0 | 75.9 | 0.2272 / 0.1588 |
| Interrupted default | 216851503 | 364,789,469 | 112,774,280 | 0.0 | 69.1 | 0.0653 / 0.1250 |
| Interrupted default | 1890797737 | 324,513,156 | 104,968,202 | 0.0 | 67.7 | 0.0630 / 0.0750 |
| Interrupted largest | 1696363508 | 1,807,790,299 | 353,212,194 | 0.0 | 80.5 | 0.1258 / 0.1721 |

The eight default scores averaged 68.10 and the largest scores averaged 75.65. Every optimized loss was lower than its paired starting loss. All 12 audits passed, with 0.2765 s the worst objective request. The interrupted largest used shared bundle sizing.

## Obligations, findings and carry-forward

- The audited ledger covers 33 current clauses, 15 house rows and continuing Stage 1–3 obligations. The accepted Stage 4 service tree is frozen. [Obligation ledger](stage-4-ledger.md)
- V4.1 under H4.06 initially blocked a plain-package plan at 0.505 s. Repeats also reproduced starting-policy dense plan and distinct late-scan timeouts. Builder reused matching snapshot inputs under `157db54f6346eed63f368e7b3618bc0320c9c30e` and batched late-scan period updates under `301106c4c5e61c7fc96dd046c0615aa22c67382f`. Specialist restored rank reuse with the owed-exposure mask in `52ce1740421964e9f9c4ccb270c9c2f81e5447ef`. Examiner independently cleared the corrected integration and both paths passed again on the pin. [Initial finding](../verification/s4/integration-716a52.md) · [Projection recheck](../verification/s4/projection-fa871f.md) · [Correction](../verification/s4/correction-5c67f2.md)
- The independent runner now waits for readiness before the sample, uses separate disposable containers for capacity and recovery, and uses distinct mutation keys after transfer. These verification changes preserved the accepted service tree.
- The pin followed 11 preregistered rounds. Its newer support tie-break cut the final screen's total loss by 45,353,725 versus the previous incumbent. The final independent scores above used fresh post-pin seeds. [Objective record](stage-4-objective.md)
- There are no open Stage 4 product findings at close. The four Stage 4 post-acceptance fault comparisons are a separate disposable-copy run. Stages 1–3 detected 4/4 independently and 0/4, 1/4 and 1/4 in the supplied suites. The final report records the Stage 4 comparison and the fresh-main Offline check.

## Post-acceptance fault comparison

Examiner ran four disposable-copy comparisons from 14:47:28 to 14:49:54 UTC. The independent checks caught 4/4. The supplied suites caught 2/4, with one Stage 4 test detecting each of the shortened late-scan allowance and the shifted knowledge cutoff. The accepted service tree stayed frozen. Results and the fresh-main Offline check are recorded at `07b1ad2a19b2a54d8e93c2f81192ad0d9175a42a`. [Fault comparison](../verification/s4/gate-73f2de2.md#post-acceptance-fault-comparison)
