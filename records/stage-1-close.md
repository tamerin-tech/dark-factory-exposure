# Stage 1 close

**ACCEPTED** `83e514fd5173852a58880ae561ee2f47feac4285`.

| Item | Git object |
|---|---|
| Accepted repository tree | `b40859d1921be4b13bf5ab9a5f2b47945b5a5afc` |
| Delivered `stage-1/` tree | `c24a705181879127c734bb65a1bf25f97e51982f` |
| Policy pin | `f16b898a9b1a42b6c072025e5eb8f726cf66132f` |
| Policy-preserving quality fix | `c7aca9b833863a3eeade94d12c05b1e3b938696a` |
| Examiner's committed gate | `e768c80a8fa073d5ad6558d24aadd202ee5f7932` |

Opened 07:41:28 UTC, pinned 08:21:28 UTC and accepted after the existing largest run completed at 08:42:34 UTC on December 18, 2026. The gate used 61 minutes and 6 seconds from opening. The new-work cutoff was 08:41:28 UTC. The running gate completed inside the 10-minute close window. Close recorded 2026-12-18 08:43:37 UTC.

## Checks

- The supplied host and isolated checkers both printed `stage 1: pass` and `highest contiguous stage: 1`. Each passed 8/8. The isolated weighted file pass rate was 1.0 against 0.5 required. Reports are at `/srv/df/c/band-work/checks/s1-examiner-1/report.json` and `/srv/df/c/band-work/checks/s1-examiner-2/report.json`.
- Offline returned exactly the prescribed `room.json is missing` instruction and `1 problem(s)`. The tier-2 log is `/srv/df/c/band-work/scratch/examiner/s1-tier2-83e514f.log`.
- The independent suite passed 12/12 groups. The documented command passed 14/14 unit tests after a clean build. Under 2 vCPU, 3 GiB and isolated networking, the gate observed 0.297 s ordinary request peak, 1.665 s reset/import peak, 0.683 s readiness and 0.438 s same-container recovery after SIGKILL.
- The exercised Ruff 0.11.13 rules and mypy 1.16.1 checks passed in the clean clone. Producer checks with Ruff 0.15.7 and mypy 1.19.1 also passed. Ruff 0.17.8's expanded defaults found three `BLE001` and one `I001`; its format and core checks passed. These tool versions and counts establish the quality comparison for later stages.

## Fresh paired scores

| Configuration | Seed | §14 loss | Default policy loss | Baseline score | Default policy score |
|---|---:|---:|---:|---:|---:|
| Default, 90 days | 2146977482 | 78,744,624 | 33,266,933 | 0.0 | 57.8 |
| Default, 90 days | 96149445 | 56,159,204 | 33,044,987 | 0.0 | 41.2 |
| Largest, 180 days | 1886754076 | 198,727,889 | 75,267,505 | 0.0 | 62.1 |

The mean fresh default score was 49.5. Largest paired wall times were 126.91 s baseline and 127.56 s optimized. Peak request times were 0.1229 s and 0.0931 s. All simulator audits passed.

## Obligations and decisions

- The gate maps all 80 spec obligations and 15 house rows. H1.02 applies from Stage 2. H1.05's paired scoring is verified and Examiner's four post-acceptance fault runs remain a Stage 1 verification follow-up. See `records/stage-1-ledger.md` and `verification/s1/gate-83e514f.md`.
- O1.017 and H1.06 timing findings changed the Builder's adapter and write handling. With the same planner and dense input, a 50-request group went from 0.639 s to 0.367 s maximum, with byte-identical answers. The exact integrated delivery passed the full-load producer check and isolated gate.
- H1.07 formatting and type findings led to the quality-only descendant listed above. It passed the integrated quality checks and matched all 90 pinned HTTP plan answers in the parity sample.
- The clarification on §1 rules 3 and 4 allowed legal preventive upgrades after covering the closable pairs. The literal §14 baseline remains selectable. The round and pin evidence is in `records/stage-1-objective.md`.
- Carry forward the Stage 1 service tree unchanged, the Stage 1 API and state-transfer oracle where the next spec continues them, the quality baseline and the post-acceptance fault report. There are no open Stage 1 product findings. The version-matched Band executable and private task tools were missing in this runtime. Room handoffs used the injected tools and Lead kept private state in scratch.
