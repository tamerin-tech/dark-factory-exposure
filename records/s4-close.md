# Exposure Stage 4 close

**STAGE CLOSED rev `10f1a8492486778c7f8d2df1b935a9bafb9fbeff`**

Examiner accepted the exact fresh clone on 2026-12-16 at 17:37:27 UTC. Its repository tree is `e0875652d6d6c51db1b154dd0cfb46f7b1ce3c86` and its frozen Stage 4 product tree is `5a96d97d194e593aec1fc67645291f0d4e73e215`. The product matches tested Builder `1f95c18e667ea3108033b7b01fbe3131f01bb16b` and main. [Independent gate](../verification/s4/gate-10f1a84.md)

Stage 4 opened at 14:44:37 UTC. The corrected product merged at 16:36:35 UTC, using 111m58s of the 120-minute product timebox and about seven minutes of the sole ten-minute fix window. The correction handoff completed at 16:37:12 UTC. Exact independent checks ran from 16:37:48 to 17:35:45 UTC, taking 57m57s including heavy-lock queue time. The verdict arrived 172m50s after opening. The frozen product went through the full gate after the product cutoff.

The first Stage 4 product commit `ded96a74abdd90249ef7e1360421249c0c9d4180` added only 18 paths under `stage-4/`. Its tree matched accepted Stage 3 `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578`. The Stage 1 tree `1bfbb3022ba3e064c0194577992456619ea36ae2`, Stage 2 tree `6142dddad9c87cc4e94116d840ffdd4947880e54`, Stage 3 tree and protected root files were verified unchanged.

## Named checks and verification

- **Host and isolated suites.** Builder and Examiner host checks and Examiner's repository-mode isolated run passed suites 1 through 4 at 8/8, 12/12, 6/6 and 6/6, each weighted 1.0 against the 0.5 gate. The isolated checker printed:

  ```text
    stage 1: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-1.log)
    stage 2: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-2.log)
    stage 3: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-3.log)
    stage 4: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-4.log)
  highest contiguous stage: 4
  claimed stage: 4 on the shipped checks
  ```

  The host runs printed the four `stage N: pass` lines and `highest contiguous stage: 4`. Examiner's reports are `/srv/df/b/band-work/checks/s4-examiner-10f1a84-host/report.json` and `/srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/report.json`.

- **Offline.** The exact candidate check exited 1 with the two expected lines:

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

- **Independent HTTP and transfers.** All 17 Stage 4 cases and 34 inherited cases passed, as did the starting-policy regressions. The 180-day battery verified 54,000 scans, 180,000 exposures, late-scan reconstruction and accepted-prefix history. Fifty simultaneous histories with 90,000 acceptances peaked at 0.113886 s before import and 0.104570 s after import and hard restart. All three genuine predecessor imports and a Stage 4 archive from before the plan storage change preserved exact prior responses. The 180-plan archive also preserved exact replies through native transfer and hard restart. [HTTP and transfer evidence](../verification/s4/gate-10f1a84.md#independent-http-temporal-state-and-browser)
- **Capacity and plan timing.** The independent 180-day template measured 0.2836 s candidate and 0.2927 s baseline for the 1,000-slot plan. The mixed-key ring peaked at 0.346398 s and 0.492214 s respectively, against 0.500 s. Both policies produced 9,000 legal upgrades in 30 shared groups at 31 slots and committed exact idempotent replies. The maximum independent temporal battery reset, import and hard recovery peaked at 1.121933 s, 2.779234 s and 1.593896 s. [Capacity evidence](../verification/s4/gate-10f1a84.md#full-capacity-in-both-policies)
- **Cold documented build, sample and browser.** Literal Docker commands, all 60 documented tests, Ruff, mypy and Node syntax passed. The sample made the severity revision and accepted risk visible. Keyboard at three viewport widths and desktop pointer covered loading, filtering, refresh, errors and recovery. [Documentation checks](../verification/s4/gate-10f1a84.md#named-checks-and-cold-documented-build) · [Browser checks](../verification/s4/gate-10f1a84.md#independent-http-temporal-state-and-browser)

## Scored workloads

The pinned Round 1 policy adapts Stage 3 whole-bundle risk relief to Stage 4 accepted risk and observed scan state. Rounds 2 and 3 gained 0.238 and −0.094 mean paired points against Round 1, meeting the two-round stop rule. The V4.1 correction preserved the exact ordered output in the ring emulation in both policy modes. [Paired development rounds](s4-rounds.md)

| Profile | Size | Fresh seed | Starting loss | Candidate loss | Starting score | Candidate score |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Standard | default | 392113940 | 142,324,099 | 66,010,680 | 0 | 53.6 |
| Standard | default | 599002820 | 174,438,206 | 75,616,631 | 0 | 56.7 |
| Standard | maximum | 708074896 | 1,135,555,133 | 462,599,937 | 0 | 59.3 |
| Shared | default | 262188951 | 253,915,040 | 68,475,897 | 0 | 73.0 |
| Shared | default | 923890883 | 302,863,037 | 85,548,949 | 0 | 71.8 |
| Shared | maximum | 863101164 | 1,495,157,439 | 305,686,826 | 0 | 79.6 |
| Staggered | default | 721483541 | 280,054,637 | 86,007,571 | 0 | 69.3 |
| Staggered | default | 456012072 | 332,222,730 | 106,520,900 | 0 | 67.9 |
| Staggered | maximum | 998237096 | 1,626,562,614 | 358,864,314 | 0 | 77.9 |
| Interrupted | default | 414976471 | 321,391,362 | 89,459,103 | 0 | 72.2 |
| Interrupted | default | 235884315 | 356,913,674 | 172,513,415 | 0 | 51.7 |
| Interrupted | maximum | 830423688 | 2,223,526,185 | 570,299,852 | 0 | 74.4 |

Default means were 55.15 Standard, 72.40 Shared, 68.60 Staggered and 61.95 Interrupted. The eight defaults averaged **64.525**. All 24 simulator audits passed. The candidate won all 12 pairs and reduced their total loss from 8,644,924,156 to 2,447,604,075, a 71.7% reduction. Stage 4 has weight 4/10. The overall judge score requires held checks and quarters. [Simulator evidence and latencies](../verification/s4/gate-10f1a84.md#paired-simulator-results)

## Ledger, verdict and carry-forward

Examiner accounted for 49 new specification and 14 house rows and the continuing Stage 1–3 obligations. The named checker printed no new product requirement. [Ledger](s4-ledger.md) · [Gate coverage](../verification/s4/gate-10f1a84.md#obligation-coverage)

V4.1 blocked `907fee18c0c21a1fa688d6d2c8b1483c6308e67f` for O1.209 and H4.3 after two independent 50-request dependency-ring waves peaked at 0.520047 s and 0.530748 s. Builder's view at `93f717447fbc41584ddc28ac1dcd28e4ef0e7447` shares exposure rows for identical layouts. Specialist's change at `d130a19f5138961ce375d1eaec69d128709b4932` reuses their compiled planner inputs and retains the ordered upgrades. The corrected exact revision passed the original test in both modes. The earlier temporal read, range-amendment and dense plan timing findings passed on the final product. The producer's first Interrupted smoke received no HTTP status on day 59, and the same seed passed on unchanged-product replay. [Blocked gate](../verification/s4/gate-907fee1.md) · [Corrected gate](../verification/s4/gate-10f1a84.md#v41-and-ordered-plan-evidence)

There are no carry-forward product gaps. The independent suite caught both disposable faults and the supplied suite caught the shortened scan window. The comparison used 65.494 of 120 seconds. [Fault comparison](../verification/s4/gate-10f1a84.md#post-acceptance-fault-comparison)
