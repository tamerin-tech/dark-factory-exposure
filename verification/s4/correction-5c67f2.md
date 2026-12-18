# Stage 4 corrected integration recheck

Tested `5c67f2e96d1918a86ddfe798dd96969362b21ef9` from a fresh detached clone. Its Stage 4 tree is `e3f0a419aa93e5580c9af7de18e6eb377ab875d2`. The merge integrates the planner rank cache and the service's bulk late-scan updates. The independent run exited 0 by 13:39:48 UTC.

**V4.1 cleared on the corrected integration.** The full-volume plain, grouped and joint planner workloads and both distinct late-scan waves passed the 0.500 s half-limit. Containers used internal networking, 2 vCPU and 3 GiB. The full fleet had 180,000 exposures, with 50 concurrent requests per wave.

| Workload | Starting-policy peak | Optimized peak |
|---|---:|---:|
| Carried plain maximum-volume ordinary requests | — | 0.2618 s |
| Carried grouped 50-way plan with 9,000 upgrades | — | 0.406 s |
| Grouped plan after freeze and yank | — | 0.339 s |
| 29 slots, no legal closing bundle | 0.428 s | 0.433 s |
| 30 slots, 9,000 legal upgrades | 0.405 s | 0.392 s |
| 50 duplicate acceptance writes | 0.036 s | 0.032 s |
| 50 duplicate late scans | 0.058 s | 0.054 s |
| 50 historical pages at the original knowledge cutoff | 0.315 s | 0.302 s |
| 50 distinct 14-day-late scans, each correcting 600 exposures | 0.392 s | 0.406 s |

All distinct scans preserved the latest inventory, and the revised summary accounted for each bounded historical correction. The original knowledge page, current history and exact mutation replies survived native import and SIGKILL in both modes. Peak plain and grouped reset or import times were 1.6778 s and 2.5990 s. The full-fleet starting-policy snapshot imported in 2.430 s. Full-fleet restart readiness was 0.600 s starting and 0.620 s optimized.

Stage 4 host checks with the frozen Stage 3 previous build printed `stage 4: pass` and `highest contiguous stage: 0`, with 6/6 checks and weighted file rate 1.0. Five independent API and planner groups passed, as did the explicit starting-policy acceptance case and native recovery in its own container. Credential-safe log scans passed. The policy pin and exact acceptance revision are tracked separately.

[Independent check log](/srv/df/c/band-work/scratch/examiner/s4-correction-evidence/gate.log) · [Stage 4 host report](/srv/df/c/band-work/checks/s4-examiner-correction-5c67f2/report.json) · [Locked runner](/srv/df/c/band-work/scratch/examiner/s4-correction-evidence/run_correction.sh)
