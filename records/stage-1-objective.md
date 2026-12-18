# Stage 1 objective record

Stage 1 opened at 07:41:28 UTC on 2026-12-18. The objective pin was at 08:21:28 UTC, 40 minutes into the 60-minute timebox. The selected Specialist revision is `f16b898a9b1a42b6c072025e5eb8f726cf66132f`.

The default policy selects upgrades on net package risk, estimates waiting costs from actual maintenance windows and advisory due dates, and uses spare slots for newer releases outside all known advisory ranges after covering the available closing work. The documented switch preserves the §14 baseline. The ledger records the reading of §1 rules 3 and 4 that permits the spare-slot policy.

## Screen results

Each row gives total loss within that round's paired sample. The samples include the default and largest workloads. Promotion required legal, timely answers, no run below the baseline, a strict majority of wins over the incumbent and lower total loss. Served checks were run separately to compare the simulator screen with HTTP answers.

| Round | Pairs | §14 loss | Incumbent loss | Lowest qualifying loss | Wins | Change |
|---|---:|---:|---:|---:|---:|---|
| 1 | 3 | 339,374,102 | 339,374,102 | 188,359,112 | 3 | Net same-day risk |
| 2 | 9 | 1,219,437,067 | 573,892,198 | 540,191,000 | 9 | Newest target on equal projected risk |
| 3 | 12 | 1,439,797,445 | 675,540,822 | 656,221,256 | 10 | Blended deadline weight |
| 4 | 12 | 1,492,400,721 | 677,891,266 | 665,386,122 | 12 | Feasible exchanges across three days |
| 5 | 18 | 2,410,411,113 | 1,042,958,170 | 1,038,896,064 | 16 | One-week exchange cycles |
| 6 | 18 | 2,387,692,869 | 979,030,083 | 966,099,499 | 15 | Date-specific waiting loss |
| 7 | 18 | 2,345,611,178 | 1,008,085,123 | — | — | Incumbent retained |
| 8 | 16 | 2,275,570,588 | 903,058,240 | 901,933,897 | 9 | Fourteen improving exchanges |
| 9 | 18 | 2,261,442,025 | 952,699,900 | 949,262,780 | 15 | Preventive upgrades in spare slots |
| 10 | 12 | 1,650,359,526 | 641,747,462 | — | — | Incumbent retained |
| 11 | 12 | 1,658,124,656 | 674,481,416 | — | — | Incumbent retained |
| 12 | 12 | 1,682,264,073 | 695,085,765 | — | — | Incumbent retained |

Round 12 loss by cause was 448.023M outside maintenance windows, 204.399M at eligible slots or targets, 40.483M without a released fix and 2.182M opened by upgrades. Forecasts and ranking changes were screened on new pairs. Early window estimates shifted loss into already eligible work, leading to feasible exchanges. A broad forecast of future advisory flags lost at the target or selection level. Narrowing it to risk-equal targets had no measured effect. The reduced arrival premium won six of twelve in its retest and failed the strict-majority rule.

## Pin verification

The Specialist ran 18 additional paired quarters. Total §14 loss was 2,474,720,705. Optimized loss was 1,014,894,601, with an improvement in every pair. Mean `held.quarter_score` was 54.02 at default size and 61.33 at largest size. The seven component tests and 40 randomized subtests passed. The final policy matched the served answers and audit on the 90-day HTTP check, with loss 29,140,641 and a 0.070 s peak plan on that check.

The Specialist measured a 0.391 s peak HTTP plan at 180,000 open exposures and 0.131 s at 9,000 installed package entries using Builder adapter revision `c56073f5ee1a9de9ad191a6ea54482137b4795f1`. Builder's controlled adapter comparison used the earlier round-one planner at both revisions and returned byte-identical bodies. Single-plan time fell from 0.607 s to 0.355 s and the maximum over two 50-request groups fell from 0.639 s to 0.367 s.

Evidence includes `s1-round2.log` through `s1-round12.log`, `s1-pin-verification.log`, `s1-final-code-parity.log`, `s1-http-r9-prevent.log` and `s1-final-capacity.log` under `/srv/df/c/band-work/scratch/specialist/`, and `s1-preview-shared-01.log` under `/srv/df/c/band-work/scratch/builder/`. The independent score and verdict belong to the exact integrated revision named for acceptance.
