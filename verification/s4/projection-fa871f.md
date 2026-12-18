# Stage 4 service projection recheck

Independently tested main-line revision `fa871f5aa7d2d225f37e2af69bd1f6e98909c3b3`, Stage 4 tree `3e38839d9cb1dbb52beecac0abe76f3dc2c8bf18`. The merge contains Builder commit `157db54f6346eed63f368e7b3618bc0320c9c30e` and changes `stage-4/store.py` and `stage-4/test_core.py`. The service was built from a fresh detached clone at the delivered revision.

**V4.1 remains BLOCKED under H4.06.** “Margin on written time limits: half.” The projection revision passes the plan capacity checks that previously exceeded 0.500 s. The starting-policy container still exceeded the margin in the distinct late-scan wave after native import and restart.

| Workload | Peak |
|---|---:|
| Carried plain maximum-volume ordinary requests | 0.3638 s |
| Carried grouped 9,000-upgrade plan with 50 concurrent callers | 0.374 s |
| Carried grouped plan after freeze and yank | 0.350 s |
| Starting policy, 29 slots, zero upgrades | 0.438 s |
| Starting policy, 30 slots, 9,000 upgrades | 0.395 s |
| Optimized, 29 slots, zero upgrades | 0.298 s |
| Optimized, 30 slots, 9,000 upgrades | 0.277 s |
| Starting policy, 50 distinct late scans | `/deployments/D2/scans` timed out at 0.500 s |
| Optimized, 50 distinct late scans | 0.430 s |

The failed wave dates each scan 14 days before the highest accepted day. Each scan corrects a bounded interval for 600 exposures. The starting-policy fixture passed duplicate acceptance and late-scan waves, the earlier and revised history pages, byte-exact replay and hard-restart recovery before reaching the missed margin. Its concurrent known-page peak was 0.309 s. The optimized fixture completed the same checks and all 50 distinct scans.

The Stage 4 host run with the frozen Stage 3 previous build printed `stage 4: pass` and `highest contiguous stage: 0`, with 6/6 checks and weighted file rate 1.0. All three new API groups passed. The starting-policy probe with a covered deployment and a peer with matching installed packages passed. Native recovery in its separate container passed both restarts and exact replay. Plain and grouped native reset or import peaked at 1.7115 s and 2.6147 s. Internal networking and credential-safe log checks passed throughout.

Reproduce through `verification/s4/verify.py full STAGE4_IMAGE STAGE1_IMAGE STAGE2_IMAGE STAGE3_IMAGE` with the exact Stage 4 image. [Independent check log](/srv/df/c/band-work/scratch/examiner/s4-projection-evidence/gate.log) · [Stage 4 host report](/srv/df/c/band-work/checks/s4-examiner-projection-fa871f/report.json) · [Locked runner](/srv/df/c/band-work/scratch/examiner/s4-projection-evidence/run_projection.sh)
