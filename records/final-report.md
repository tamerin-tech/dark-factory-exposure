# Exposure factory final report

All four standalone Exposure services passed independent fresh-clone acceptance. Each product folder contains its Docker build, run instructions, selectable starting policy and committed tests. Stages 2–4 include a sample fleet and an operations dashboard. The four accepted product trees are the trees shipped on main. [Stage 1 run instructions](../stage-1/RUN.md) · [Stage 2](../stage-2/RUN.md) · [Stage 3](../stage-3/RUN.md) · [Stage 4](../stage-4/RUN.md)

## Accepted stages and scores

The scores are improvements over the starting policy on independent fresh quarters, on the judge's quarter-score scale. Each stage passed every applicable named isolated suite at weighted file pass rate 1.0. The 54 simulator runs passed audit. The judges compute the overall result from the held checks and quarters.

| Stage | Accepted revision | Default mean | Maximum profile scores | Gate audits | Record |
| --- | --- | ---: | --- | ---: | --- |
| 1 | `a5e4ca913962bc4280c0654771961c9c9392f069` | 49.55 | 57.4 | 6/6 | [Stage 1](s1-close.md) |
| 2 | `17fa2f08b5089e226b5961047dfc7fdc216b20a7` | 58.2 | 72.1 | 6/6 | [Stage 2](s2-close.md) |
| 3 | `7686d92bf0261dcccfa266fbee9c7492216afcf3` | 71.13 | 60.8 Standard, 80.3 Shared, 74.3 Staggered | 18/18 | [Stage 3](s3-close.md) |
| 4 | `10f1a8492486778c7f8d2df1b935a9bafb9fbeff` | 64.525 | 59.3 Standard, 79.6 Shared, 77.9 Staggered, 74.4 Interrupted | 24/24 | [Stage 4](s4-close.md) |

Stage 4 reduced total loss from 8,644,924,156 to 2,447,604,075 across the 12 fresh pairs, a 71.7% reduction. All 12 pairs improved. The eight default scores were 53.6 and 56.7 Standard, 73.0 and 71.8 Shared, 69.3 and 67.9 Staggered, and 72.2 and 51.7 Interrupted. [Exact gate and raw losses](../verification/s4/gate-10f1a84.md#paired-simulator-results)

## Findings and fixes

- **Stages 1 and 2.** Producer timing findings led to batched publication and compressed native archives. The accepted gates met the timing margins. [Stage 1 timing](s1-close.md#ledger-findings-and-carry-forward) · [Stage 2 timing](s2-close.md#ledger-findings-and-carry-forward)
- **V3.1.** Direct Stage 1 imports could incorrectly refuse reads before the import day. The correction reconstructed the earlier history from ordered mutations and preserved Stage 2's specified history floor. The exact recheck verified both paths, restart and cached responses. [Blocked verdict](../verification/s3/verdict-v3.1.md) · [Corrected gate](../verification/s3/gate-7686d92.md)
- **V4.1.** Two independent 50-request dependency-ring runs peaked at 520.047 and 530.748 ms against the 500 ms margin. The correction shared prepared exposure rows and compiled planner inputs across identical layouts, preserving ordered upgrades. It merged in the single fix window. The independent recheck peaked at 346.398 ms for the candidate and 492.214 ms for the starting policy. The frozen correction passed the full gate after the product cutoff. [Blocked gate](../verification/s4/gate-907fee1.md) · [Corrected gate](../verification/s4/gate-10f1a84.md)

All four stages closed with no carry-forward product gaps. The ledgers account for the stage specifications, continued requirements and house obligations. [Stage 1 ledger](s1-ledger.md) · [Stage 2](s2-ledger.md) · [Stage 3](s3-ledger.md) · [Stage 4](s4-ledger.md)

## Disposable fault comparisons

The independent suites caught both seeded faults in each of Stages 1–3. The supplied suite caught one of two in Stage 3 and neither in Stages 1 and 2. The comparisons ran in disposable copies of the accepted product. [Stage 1](../verification/s1/gate-a5e4ca9.md#post-acceptance-fault-comparison) · [Stage 2](../verification/s2/gate-17fa2f0.md#post-acceptance-fault-comparison) · [Stage 3](../verification/s3/gate-7686d92.md#post-acceptance-fault-comparison)

The Stage 4 comparison finished in 65.494 seconds. The supplied suite caught the shortened scan window. The independent suite caught both that fault and the acceptance end-day boundary fault. [Stage 4 comparison](../verification/s4/gate-10f1a84.md#post-acceptance-fault-comparison)

## Final repository check

The exact Stage 4 gate returned the expected offline result. Final-main verification uses a separate fresh clone after this report is merged. The expected exit is 1 with these two lines while the room export is pending.

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

The final-main transcript and exit status are in `/srv/df/b/band-work/scratch/examiner/exposure-final-main-offline.log` and `exposure-final-main-offline.status` in the same directory. The check identifies the final main commit and confirms all four accepted product trees.
