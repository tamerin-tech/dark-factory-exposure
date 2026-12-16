# Exposure Stage 3 close

**STAGE CLOSED rev `7686d92bf0261dcccfa266fbee9c7492216afcf3`**

Examiner accepted the exact fresh clone at 14:42:30 UTC on 2026-12-16. The accepted repository tree is `3d0bdb0b45cf09e1372ca6aeb002f34f9bdccb62`. The frozen Stage 3 product tree is `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578`. It matches main and is the source for the next pure copy. [Independent gate](../verification/s3/gate-7686d92.md)

Stage 3 opened at 12:43:29 UTC. Builder redelivered the corrected product at 14:22:24 UTC, using 98m55s of the 100-minute product timebox. Lead named and froze that exact revision before the 14:23:29 UTC cutoff and the 14:24:36 UTC end of the single fix window. Lead kept the required verification running on that frozen candidate, including all 18 simulator runs. Acceptance arrived 119m01s after opening. No second fix window was used.

The first Stage 3 product commit `7aa57361fce622f056e439c27c2c1d2b9ae7120f` added only 16 `stage-3/` files, matching frozen Stage 2 tree `6142dddad9c87cc4e94116d840ffdd4947880e54`. Frozen Stage 1 tree `1bfbb3022ba3e064c0194577992456619ea36ae2`, Stage 2 and protected root files checked unchanged.

## Named checks and verification

- **Builder host and Examiner Tier 1 host.** Suites 1, 2 and 3 passed 8/8, 12/12 and 6/6, each weighted 1.0. The named results were `stage 1: pass`, `stage 2: pass`, `stage 3: pass` and `highest contiguous stage: 3`. Corrected gate host report is `/srv/df/b/band-work/checks/s3-examiner-t1-7686d92/report.json`.
- **Examiner isolated suites 1 and 3, with the Stage 2 donor, then suite 2 alone with the Stage 1 donor.** The exact result lines were:

  ```text
    stage 1: pass  (log: /srv/df/b/band-work/checks/s3-examiner-7686d92-1-3/stage-1.log)
    stage 3: pass  (log: /srv/df/b/band-work/checks/s3-examiner-7686d92-1-3/stage-3.log)
  highest contiguous stage: 1
    stage 2: pass  (log: /srv/df/b/band-work/checks/s3-examiner-7686d92-2/stage-2.log)
  highest contiguous stage: 0
  ```

  Each suite passed with weighted file pass rate 1.0 against the 0.5 minimum. The contiguous lines reflect the required two separate runs.
- **Examiner offline.** Exit 1 gave the expected two lines:

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

- **Independent capacity, history and transfer.** The native battery and both previous batteries passed. On 180,000 exposures and 50 in-flight requests, the peak ordinary request was 0.468625 s and peak import 0.390075 s. The 30-package ring kept exposures open at 29 slots and returned 9,000 legal upgrades in 30 groups with sufficient slots. Genuine Stage 1 and 2 archives preserved old replies through restart. [Capacity and history](../verification/s3/gate-7686d92.md#independent-http-and-browser)
- **Browser and quality.** The keyboard regressions passed at three widths, and the literal cold Docker sample and all 48 documented tests passed. Ruff, mypy and JavaScript syntax checks passed. The first documentary check used a relative deadline where the runner expected a Unix timestamp. The complete rerun passed using the absolute deadline. [Documented commands](../verification/s3/gate-7686d92.md#cold-documented-build-and-quality)

## Scored workloads

The pinned planner ranks the net gain of whole legal bundles per slot. Rounds 3 and 4 gained 0.833 and -0.192 points using mean paired quarter scores, meeting the early stop rule. [Paired development rounds](s3-rounds.md)

| Profile | Size | Fresh seed | Starting loss | Candidate loss | Starting score | Candidate score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| standard | default | 436715537 | 160,639,441 | 67,897,974 | 0 | 57.7 |
| standard | default | 891156231 | 142,757,839 | 51,810,656 | 0 | 63.7 |
| standard | maximum | 715026737 | 1,096,810,987 | 429,469,248 | 0 | 60.8 |
| shared | default | 897988454 | 272,664,512 | 75,186,846 | 0 | 72.4 |
| shared | default | 309172361 | 299,631,531 | 72,524,026 | 0 | 75.8 |
| shared | maximum | 722005789 | 1,891,579,220 | 371,976,693 | 0 | 80.3 |
| staggered | default | 215730291 | 222,812,636 | 33,802,148 | 0 | 84.8 |
| staggered | default | 611730297 | 280,579,790 | 77,508,450 | 0 | 72.4 |
| staggered | maximum | 506847721 | 1,735,287,303 | 445,382,286 | 0 | 74.3 |

Default means were 60.7 standard, 74.1 shared and 78.6 staggered. The six default runs averaged **71.13** points. All 18 audits passed and the candidate improved in every pair. Stage 3 has weight 3/10. The aggregate judge result requires held checks and quarters.

## Ledger, verdicts and carry-forward

Examiner accounted for 41 Stage 3 specification rows, 12 house rows and the continued Stage 1 and 2 requirements. No named checker printed a new requirement. [Audited ledger](s3-ledger.md) · [Gate coverage](../verification/s3/gate-7686d92.md#ledger-coverage)

V3.1 blocked original revision `9777ec4544e8605dcbccac59c70318966939cc0b` after all three history routes rejected day 6 following a direct Stage 1 import ending at day 7. Builder fix `c5687a802f2617bb2765b9aa15978b07bd427b78` reconstructs that history from the ordered mutation records. The corrected revision passed the independent reproduction, same-day regression, native restart and exact historical reply checks. Stage 2 keeps its explicitly specified history floor. [Blocked verdict](../verification/s3/verdict-v3.1.md)

Performance findings led to changes in plan input preparation, replay caching, and exact-order dependency search. One producer baseline run's scan reached 0.5779 s against 0.5 s. A complete rerun without a source change peaked at 0.3511 s. The corrected revision's affected 180-day direct Stage 1 import passed with a 2.2478 s peak on 50 concurrent requests. [Timing evidence](../verification/s3/gate-7686d92.md#timing-carried-forward-from-integration)

There are no carry-forward product gaps. The independent battery caught both disposable faults. The supplied suite caught the provenance fault and missed the due-day boundary fault. The completed comparison used 111.124 of 120 seconds, including a scoped retry of the mutation runner. [Fault comparison](../verification/s3/gate-7686d92.md#post-acceptance-fault-comparison)
