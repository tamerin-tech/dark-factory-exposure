# Stage 3 blocked verdict V3.1

**BLOCKED** on `9777ec4544e8605dcbccac59c70318966939cc0b`, product tree `e66a53d0a9c9f734d57879fb4e8d2088c80f9f0d`, in the fresh detached clone `/srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4`. Earlier product trees and protected root files match their accepted revisions.

## O3.401

> `GET /exposures` and `GET /summary` accept an `as_of` query parameter: a day, an integer from 0 to the highest accepted `day`.

The accepted Stage 1 service published a release on day 1, published an advisory on day 2, accepted the exposure-opening scan on day 3 and changed the deployment's criticality on day 7. Stage 3 accepted the exact export bytes with HTTP 204. At `as_of=6`, expected HTTP 200 with one open plain exposure, original version 1.9.0, original provenance root `example`, and risk 270. Both reads returned HTTP 422 `validation_failed` with message “The as_of day is outside the available history.” The `as_of=7` boundary read returns day 7. O3.506 applies its additional floor to the Stage 2 import described in the preceding sentences.

## O3.409

> `GET /deployments/{deployment_id}` accepts `as_of` too, with the same rule, and shows the deployment as it stood at the end of that day:

On the same fixture, `GET /deployments/D.z?as_of=6` should return HTTP 200, last scan day 3 and criticality 3. It returned the same 422 refusal. The accepted criticality change to 5 was on day 7.

## Reproduction

From `/srv/df/b/starfield-buildathon-2026` under the heavy lock with bytecode writes disabled:

```sh
.venv/bin/python /srv/df/b/band-work/wt/examiner/verification/s3/run_gate.py \
  --tier 1 --stage-directory /srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4/stage-3 \
  --stage1-directory /srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4/stage-1 \
  --stage2-directory /srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4/stage-2 \
  --select Contract.test_13_direct_stage1_import_keeps_earlier_history_available
```

Exit 1 with three failing route assertions. Logs: `/srv/df/b/band-work/scratch/examiner/s3-t2-9777ec4-direct-stage1.{log,status}`.

## Other exact-revision results

The prior [Tier 1 record](tier-1-9777ec4.md) is green. Prescribed isolated runs also exited 0. Suites 1 and 3 with Stage 2 as donor passed 8/8 and 6/6. Suite 2 with Stage 1 as donor passed 12/12. Each has weighted file pass rate 1.0.

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s3-examiner-9777ec4-1-3/stage-1.log)
  stage 3: pass  (log: /srv/df/b/band-work/checks/s3-examiner-9777ec4-1-3/stage-3.log)
highest contiguous stage: 1
  stage 2: pass  (log: /srv/df/b/band-work/checks/s3-examiner-9777ec4-2/stage-2.log)
highest contiguous stage: 0
```

The isolated splits deliberately used only the requested suites. Their complete `report.json` files are in the two directories above. The offline command exited 1 with the expected lines:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

Builder reported a 0.5779-second scan in the first baseline full-volume timing run and 0.3511 seconds for the slowest scan on the complete unchanged-revision repeat. Full independent timing, browser, quality and simulator evidence belongs to the corrected exact-revision gate.
