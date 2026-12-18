# Stage 4 baseline and dashboard integration verification

Revision `716a5253ae32be10c435f881fa33c96e04b2e82b`, Stage 4 tree `b30dd01acbd696a5f1758533c804630c1a63a590`. The service, starting policy and dashboard were exercised from an independent fresh detached clone. The integration merge modifies seven files, all under `stage-4/`.

## V4.1 — H4.06

**BLOCKED.** “Margin on written time limits: half.” The Stage 1 contract allows 1 s for ordinary requests, so each timing probe requires 0.500 s. The first integrated run measured a `POST /plans` response at 0.505 s in the carried plain maximum-volume fixture. The carried grouped capacity fixture and the first dense joint-capacity run also timed out at the margin. These fixtures use 300 deployments, 3,000 releases, 600 advisories, 180,000 exposures and waves of 50 simultaneous requests.

To reproduce with the exact capped service, run `verification/s4/verify.py full STAGE4_IMAGE STAGE1_IMAGE STAGE2_IMAGE STAGE3_IMAGE`. The plain fixture can be run alone against the optimized container with `verification/s1/contract.py SERVICE_URL --group capacity`. The adapter's earlier capacity test covered late scans and knowledge views. The planner failures here involve higher-slot and dense dependency workloads. [Initial integrated log](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/gate-02.log)

## Independent checks

| Check | Result |
|---|---|
| Stage 4 host suite, previous build Stage 3 | `stage 4: pass`, `highest contiguous stage: 0`, 6/6 checks, weighted file rate 1.0. |
| Carried HTTP and Stage 4 contract | Ten ordinary Stage 1 groups, 11 Stage 2 and Stage 3 groups, and three Stage 4 groups passed. |
| Starting policy | Four groups passed. This includes accepted-risk omission and restoration after expiry, legal bundled repair, grouping and insufficient capacity. |
| Direct imports | Stage 1, 2 and 3 all passed byte-exact replay, prior history and applicable import floors. |
| Build, unit and quality | Literal Docker build/start passed. Docker reported 56 unit cases with six Chromium skips. Ruff 0.15.7 format/lint and mypy 1.19.1 passed. |
| Dashboard and sample | Both carried dashboard groups and the new knowledge group passed keyboard checks at 390×844, 768×1024 and 1440×900, including desktop dark mode with reduced motion. The literal sample showed accepted risk and revised knowledge. |

The first sample attempt ran before readiness had been confirmed and exited 1. The runner now checks `/health` before the identical documented sample invocation. The next invocation and credential-safe log scan passed. Screenshots showed visible focus and loading, labelled history controls, readable dark-mode contrast and no horizontal overflow. [Host report](/srv/df/c/band-work/checks/s4-examiner-integrated-716a52/report.json) · [Dark loading state](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/screens/knowledge-dashboard/1440-known-loading-dark.png) · [Mobile historical view](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/screens/knowledge-dashboard/390-accepted-history.png)

## Same-revision recheck

The maximum-volume fixtures and native recovery now run in separate disposable containers. The original suite's native-recovery setup returned 409 after the preceding grouped timeout. A fresh container passed native recovery, including both restarts, and the focused browser rerun confirmed the validation message and preserved the earlier view for `known < as_of`. The carried plain fixture passed. The carried grouped plans with 9,000 upgrades peaked at 0.363 s, with the later freeze-and-yank wave at 0.348 s.

| 50-request wave | Starting policy | Optimized policy |
|---|---:|---:|
| Joint 29-slot plan with no upgrades | 0.409 s | 0.398 s |
| Joint 30-slot plan with 9,000 simultaneous upgrades | 0.368 s | 0.375 s |
| 50 distinct late scans affecting 600 exposures each | Timed out at 0.500 s | 0.426 s |

The optimized full-fleet run passed revised knowledge, history, import and recovery. The new baseline amendment recheck initially reused a feed key carried over in the optimized snapshot and correctly returned 409. The fixture now uses distinct explicit keys for the subsequent mutations. [Isolated recheck](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/recheck.log)

Two further runs on the same image exceeded the margin. The first timed out in the starting-policy 29-slot plan wave. The second ran the revised-history fixture separately, passed the amended advisory, duplicate acceptance, duplicate late scan, historical knowledge pages and native round trip, then timed out on `/deployments/D2/scans` in the 50-deployment late-scan wave. The distinct scans were dated exactly 14 days behind the high water. Each changed a bounded interval affecting 600 exposures. The repeated timing misses leave V4.1 open. [Starting-policy plan recheck](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/recheck-baseline.log) · [Starting-policy revised-history recheck](/srv/df/c/band-work/scratch/examiner/s4-integration-evidence/recheck-baseline-history.log)
