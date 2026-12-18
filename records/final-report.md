# Exposure final report

All four stages were accepted independently on fresh clones and are frozen on `main` in `/srv/df/c/band-work/result`. Each stage ships its own source, Dockerfile, test command and selectable starting policy. Stages 2–4 include the documented one-command Docker sample. [Stage 1 run guide](../stage-1/RUN.md) · [Stage 2 run guide](../stage-2/RUN.md) · [Stage 3 run guide](../stage-3/RUN.md) · [Stage 4 run guide](../stage-4/RUN.md)

| Stage | Delivered scope | Accepted commit | Frozen service tree | Gate exit UTC / elapsed from opening |
|---|---|---|---|---|
| 1 | Exposure API, durable state and patch planning | `83e514fd5173852a58880ae561ee2f47feac4285` | `c24a705181879127c734bb65a1bf25f97e51982f` | 08:42:34 / 61m 06s |
| 2 | Ecosystems, grouped slots, yanks, freezes and dashboard | `afb5aeb78fd4c9375cf5d796fb3f0e89c4e23036` | `d30d525d8cb2ec07390e1123067038b71590800e` | 09:55:54 / 71m 19s |
| 3 | Simultaneous dependency requirements, ancestry and historical reads | `4a9025a06de47c5f092b572c43da5015414e7576` | `3346d37b788bc49563777c4fd57fb7e9533e443b` | 12:07:17 / 129m 26s |
| 4 | Advisory revisions, late scans, historical knowledge and accepted risk | `73f2de2a76a1f020d90a6bb0a92ce119e64ebbd9` | `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899` | 14:46:16 / 157m 22s |

The gates completed within their applicable windows on December 18, 2026. Each carried earlier API and durability obligations forward. Stage 4 directly imported all three earlier formats and preserved completed response bytes. The independent acceptance records map 80 Stage 1, 64 Stage 2, 28 Stage 3 and 33 Stage 4 specification clauses plus 15 house rows per stage. [Stage 1 gate](../verification/s1/gate-83e514f.md) · [Stage 2 gate](../verification/s2/gate-afb5aeb.md) · [Stage 3 gate](../verification/s3/gate-4a9025a.md) · [Stage 4 gate](../verification/s4/gate-73f2de2.md)

## Independent scores

Each score uses the exact selectable starting policy on the same fresh quarter. The starting policy scores 0.0 by construction. All 27 paired audits passed and optimized loss improved on every pair.

| Stage | Profile | Default scores | Default mean | Largest score |
|---|---|---:|---:|---:|
| 1 | Default configuration | 57.8, 41.2 | 49.50 | 62.1 |
| 2 | Default configuration | 67.6, 66.5 | 67.05 | 63.4 |
| 3 | Standard | 67.5, 53.7 | 60.60 | 74.2 |
| 3 | Shared | 67.5, 83.7 | 75.60 | 80.8 |
| 3 | Staggered | 81.2, 76.7 | 78.95 | 81.1 |
| 4 | Standard | 52.9, 67.0 | 59.95 | 68.8 |
| 4 | Shared | 78.8, 74.5 | 76.65 | 77.4 |
| 4 | Staggered | 68.9, 65.9 | 67.40 | 75.9 |
| 4 | Interrupted | 69.1, 67.7 | 68.40 | 80.5 |

Stage 3 averaged 71.72 on defaults and 78.70 on largest. Stage 4 averaged 68.10 on defaults and 75.65 on largest. The Stage 4 objective pin used 11 preregistered rounds, 132 paired case sets and 636 screened quarters. The independent gate used fresh inputs drawn after the pin. The close records give the seeds, paired losses and observed timings. [Stage 1 close](stage-1-close.md) · [Stage 2 close](stage-2-close.md) · [Stage 3 close](stage-3-close.md) · [Stage 4 close](stage-4-close.md) · [Stage 4 objective](stage-4-objective.md)

## Supplied checks and fault comparisons

Every isolated suite reported a weighted file pass rate of **1.0**. Stage 1 passed 8/8. Stage 2 passed 8/8 and 12/12. Stage 3 passed 8/8, 12/12 and 6/6. Stage 4 passed 8/8, 12/12, 6/6 and 6/6. The exact lines and previous-build partition for each run are in the close records.

| Stage | Independently detected | Detected by supplied suites | Supplied detection |
|---|---:|---:|---|
| 1 | 4/4 | 0/4 | All shipped checks still passed on the four disposable fault copies. |
| 2 | 4/4 | 1/4 | Two Stage 2 tests detected the heron version-order change. |
| 3 | 4/4 | 1/4 | Two Stage 3 tests detected truncated dependency ancestry. |
| 4 | 4/4 | 2/4 | One Stage 4 test each detected the shortened late-scan allowance and shifted knowledge boundary. |

Each mutation ran in its own disposable copy after its stage's acceptance. Stage 4's comparison ran from 14:47:28 to 14:49:54 UTC. The 16 comparisons left all accepted service trees frozen. [Stage 1 faults](../verification/s1/gate-83e514f.md#post-acceptance-faults) · [Stage 2 faults](../verification/s2/gate-afb5aeb.md#post-acceptance-faults) · [Stage 3 faults](../verification/s3/gate-4a9025a.md#post-acceptance-faults) · [Stage 4 faults](../verification/s4/gate-73f2de2.md#post-acceptance-fault-comparison)

## Findings and decisions that changed the work

Times below are UTC on December 18. A time marked as a commit or merge is the recorded implementation or decision time.

| Stage, obligation and time | Seats | Finding, decision and result |
|---|---|---|
| 1 · O1.006–007, O1.064 · 07:47:19 decision merge | Lead, Specialist, Examiner | §1 rules 3 and 4 permit a legal preventive upgrade after the plan covers every closable pair. The selectable §14 order stayed literal. [Ledger interpretation](stage-1-ledger.md) |
| 1 · O1.015, O1.017, H1.06 · 07:51:53 and 08:15:23 commits | Builder, Specialist, Examiner | The full-volume waves initially exceeded 0.5 s. Builder bounded writer work, retained durable snapshots and reduced projection and serialization. The controlled 50-request peak fell from 0.639 s to 0.367 s with identical plan bytes. Examiner passed the exact candidate's full-load fixture and recovery. [Close](stage-1-close.md) |
| 1 · H1.07 · 08:24:24 fix and 08:45:06 tool baseline record | Builder, Specialist, Examiner, Lead | Formatting and mypy findings led to the policy-preserving descendant `c7aca9b833863a3eeade94d12c05b1e3b938696a`. It matched 90 served plan days. Examiner's exploratory Ruff 0.17.8 rules produced four additional lint findings. Ruff 0.15.7 and mypy 1.19.1 passed and became the comparison versions for the later stages. [Gate quality results](../verification/s1/gate-83e514f.md#quality) |
| 2 · H2.06, O1.017, O2.037 · 09:21:51 and 09:38:46 commits | Builder, Specialist, Examiner | The grouped 9,000-upgrade workload initially missed the timing margin with identical digests. Builder lowered projection cost and removed duplicate response serialization. The controlled pinned comparison peaked at 0.346 s starting and 0.345 s optimized. The clean advisory creation repeat and independent full-capacity gate passed. [Close](stage-2-close.md) |
| 2 · H2.02, H2.15 · 09:48:44 verification commit | Examiner | The sample browser check could read rows from the previous filter. Examiner waited for the new rendered filter and passed the rerun on the same service. [Dashboard evidence](../verification/s2/gate-afb5aeb.md#dashboard-evidence) |
| 3 · H3.06, O1.017 · 10:09:15–10:21:11 commits | Builder, Specialist, Examiner | Dense close scans and 50-request dependency plans missed the margin. Builder reduced scan and snapshot work. Specialist reused exact dependency walks and pruned branches without a legal repair. The exact independent gate peaked at 0.374 s on the dense plans. [Close](stage-3-close.md) |
| 3 · H3.06 · pre-pin profiling and legacy rechecks | Specialist, Builder, Examiner | The shared-largest simulator timing outlier traced to garbage collection. The separate full HTTP run reproduced loss and digest at a 0.126 s peak. The frozen Stage 2 transfer source had a 0.556 s initial-plan observation. The target import and replay passed and the subsequent transfers cleared the timing gate. [Timing evidence](stage-3-close.md#obligations-findings-and-carry-forward) |
| 3 · H3.07 · 10:32:40 preview evidence and 11:19:56 fix | Builder, Specialist, Examiner | Integrated mypy identified two untyped planner caches. Specialist added the two annotations in `e71f43c0fef8776f109ee400ed20183c1568dc96`. Builder verified compile parity and Examiner reran the pinned checker on the accepted clone. [Close](stage-3-close.md) |
| 4 · V4.1, H4.06 · 12:50:33 initial verdict, 13:03:17 and 13:16:47 repeat reports, 13:39:48 clearance | Examiner, Builder, Specialist | The independent plain plan took 0.505 s. Subsequent rechecks hit the margin on dense starting plans and distinct late scans. Specialist's owed-mask rank cache was committed at 12:27:52. Builder's exact projection reuse landed at 13:03:06 and bulk late-scan period updates at 13:24:14. The independent corrected integration cleared V4.1. On the final tree the dense peak was 0.274 s and 50 distinct late scans peaked at 0.276 s. [Initial finding](../verification/s4/integration-716a52.md) · [Projection](../verification/s4/projection-fa871f.md) · [Clearance](../verification/s4/correction-5c67f2.md) |
| 4 · H4.02, H4.06, H4.15 · 12:52:59 onward, recorded at 13:05:30 | Examiner | The sample needed a readiness wait, timing and recovery needed fresh containers, and the baseline fixture needed distinct mutation keys after transfer. The corrected runner passed these checks on the exact candidate. [Integration verification](../verification/s4/integration-716a52.md) |

All product findings cleared on their corresponding acceptance gates. The measured limitations of the supplied suites are recorded in the fault comparisons.

## Final repository and Offline evidence

The accepted product trees and the original `README.md`, `FACTORY.md`, `LICENSE` and `mandates/` match their recorded tree or blob IDs. After the Stage 4 fault comparison, Examiner's fresh-main check at `07b1ad2a19b2a54d8e93c2f81192ad0d9175a42a` printed the prescribed missing-`room.json` line and `1 problem(s)`. The final fresh-clone check accompanies this report. [Examiner fresh-main log](/srv/df/c/band-work/scratch/examiner/s4-final-main-07b1ad2.log) · [Final Offline output](/srv/df/c/band-work/scratch/lead/exposure-final-offline-01.log)

The runtime had no private-task tools or version-matched Band CLI. Lead used the available room handoff tools and maintained coordination state in scratch.
