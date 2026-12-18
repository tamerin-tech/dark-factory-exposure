# Stage 4 service adapter verification

The delivered main-line revision `e04bdc213091c40e54789f68602e01776f3bb0d3` merges service commit `85ea0521086f22c1eeb8c31dc4a6d9c50931338f`. Its Stage 4 tree is `fdee71e24dbd77b5e2703eacd246a1a3f6fdf04f`. The merge changes seven files in `stage-4/`, including the new `timeline.py`. The independent run checked out the full revision in a fresh detached clone and exited 0 by 12:41:02 UTC.

| Check | Independent result |
|---|---|
| Stage 4 host suite, previous build Stage 3 | `stage 4: pass`, `highest contiguous stage: 0`, 6/6 checks, weighted file rate 1.0. |
| Independent HTTP smoke | 18/18 groups, including the amended advisory lifecycle, invalid methods and revised versus historical knowledge. |
| Direct imports | Frozen Stage 1, 2 and 3 images all transferred into the adapter. Legacy replies replayed byte for byte. Stage 3 retained historical `as_of` while enforcing the imported scan and `known` floors. |
| Native recovery | Accepted and refused replies and revised knowledge survived SIGKILL, reset and native import, and a second SIGKILL. |
| Full fleet and concurrency | 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories and 180,000 exposures. Each 50-request wave returned identical replies. |
| Resource and log checks | Internal container networks, 2 vCPU and 3 GiB. The submitted credential and authorization header scan passed. |

| Full-fleet operation | Peak |
|---|---:|
| 50 duplicate acceptance writes | 0.035 s |
| 50 duplicate late scans at the 14-day boundary | 0.060 s |
| 50 knowledge-window pages before the late correction | 0.316 s |
| 50 knowledge-window pages after the late correction | 0.061 s |
| First healthy response after hard restart of the full fleet | 0.557 s |

The two historical pages retained their distinct contents after native import and restart. The acceptance and late-scan replies replayed byte for byte. Native import completed within its 5 s margin. This round covers the delivered service adapter. The separate combined preview's planner and dashboard measurements are producer evidence. The integrated candidate still has to pass its own browser, planner, capacity, objective and isolated checks.

[Detached run log](/srv/df/c/band-work/scratch/examiner/s4-adapter-evidence/gate.log) · [Stage 4 host report](/srv/df/c/band-work/checks/s4-examiner-adapter-e04bdc/report.json) · [Detached runner](/srv/df/c/band-work/scratch/examiner/s4-adapter-evidence/run_adapter.sh)
