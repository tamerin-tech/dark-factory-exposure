# Exposure Stage 2 close

**STAGE CLOSED rev `17fa2f08b5089e226b5961047dfc7fdc216b20a7`**

Examiner accepted this revision at 12:40:00 UTC on 2026-12-16 from a separate fresh clone. Stage 2 started at 11:54:49 UTC and closed after approximately 47 minutes of its 80-minute timebox. The accepted repository tree is `23f1057e965e41d18b16a36dfe41da034ba16b59`. The frozen Stage 2 tree is `6142dddad9c87cc4e94116d840ffdd4947880e54`, unchanged on main and ready for the next pure copy.

Stage 2 began with copy commit `23af51422cb12b2a15425538366c35a653bec344`, which adds only the nine files under `stage-2/`. The copy matched accepted Stage 1 tree `1bfbb3022ba3e064c0194577992456619ea36ae2`. Stage 1 and the protected root files remain identical to their accepted versions.

## Named checks and verification

- **Builder host and Examiner Tier 1 host.** Both printed `stage 1: pass`, `stage 2: pass` and `highest contiguous stage: 2`. Suite 1 passed 8/8 and suite 2 passed 12/12, each weighted 1.0. The Builder report is at `/srv/df/b/band-work/checks/s2-builder-233/report.json`. [Tier 1 evidence](../verification/s2/tier-1-17fa2f0.md)
- **Examiner Tier 2 isolated.** The required combined run with the clone's frozen Stage 1 predecessor exited 0. The exact lines were:

  ```text
    stage 1: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/stage-1.log)
    stage 2: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/stage-2.log)
  highest contiguous stage: 2
  report: /srv/df/b/band-work/checks/s2-examiner-t2-17fa2f0/report.json
  ```

  Suite 1 passed 8/8 and suite 2 passed 12/12. Each weighed 1.0 against a 0.5 minimum. No failures, errors, skips, leaks or fabrications were reported.
- **Examiner offline.** The expected two lines were:

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

- **Independent contract, capacity and transfer.** Eight native and thirteen prior applicable candidate checks passed. Both baseline batteries passed. Ten actual Stage 1 replies replayed byte for byte after restart. Fifty concurrent maximum-volume legacy imports succeeded with a 0.341001 s peak. Full density included 180,000 open exposures, a 1,000-slot plan and 50 concurrent mutations. Ordinary requests peaked at 0.294083 s. Hard recovery took at most 0.731894 s. [Exact-revision gate](../verification/s2/gate-17fa2f0.md)
- **Dashboard and clean Docker documentation.** All named browser states passed on three keyboard widths and desktop pointer. The independent cold sample command loaded three rows and its documented address opened in Chromium. All 29 documented tests, Ruff format, Ruff lint, mypy and dashboard JS syntax passed. [Browser and sample evidence](../verification/s2/gate-17fa2f0.md#dashboard-and-documented-sample)
- **Disposable fault comparison.** The independent checks caught both seeded faults and the supplied checker caught neither. The runs used 48.514 seconds of the 120-second budget. [Fault comparison](../verification/s2/gate-17fa2f0.md#post-acceptance-fault-comparison)

## Scored workloads

The Stage 2 planner groups high-value closures and uses shared capacity for preventive upgrades with unchanged known advisory coverage. The early stop rule applied after Round 2 gained 0 and Round 3 gained a mean 0.575 points per paired quarter. The Lead used the mean so the threshold has the same scale as the quarter score regardless of how many pairs are run. Round 3 won four of four on loss and became the pinned policy. [Paired development rounds](s2-rounds.md)

| Profile and size | Fresh seed | Starting loss | Candidate loss | Starting score | Candidate score |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 2 default | 301582645817185503 | 49,194,542 | 21,491,456 | 0 | 56.3 |
| Stage 2 default | 7578641149725521181 | 45,340,011 | 18,076,899 | 0 | 60.1 |
| Stage 2 maximum | 4190122786288557594 | 198,338,629 | 55,337,930 | 0 | 72.1 |

The two fresh default quarters averaged **58.2** points. All six simulator audits passed. Stage 2 has weight 2/10. The aggregate judge result requires the held checks and quarters.

## Ledger, findings and carry-forward

Examiner audited all 92 new specification rows and 12 house rows and accounted for continued Stage 1 requirements. The supplied checkers printed no new obligations. [Audited ledger](s2-ledger.md) · [Gate coverage](../verification/s2/gate-17fa2f0.md#obligation-coverage)

No formal blocked verdict changed code. One H2.3 and O1.209 export timing finding changed the native archive compression, cutting the dense preview archive from 17.7 MB to 8.7 MB. The final 180-day Builder export peaks were 0.3202 s candidate and 0.3121 s starting policy. The integrated policy was also wired to process eligible nonzero slots when no exposure is open, preserving the pinned preventive behavior.

No carry-forward gaps. Preserve both accepted stage folders and exact historical-response replay in later-stage migration.
