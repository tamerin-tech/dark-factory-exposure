# Stage 4 V4.1 correction gate

Exact revision `10f1a8492486778c7f8d2df1b935a9bafb9fbeff`, repository tree `e0875652d6d6c51db1b154dd0cfb46f7b1ce3c86`, Stage 4 product tree `5a96d97d194e593aec1fc67645291f0d4e73e215`. The gate ran from the fresh detached clone at `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84`. The Builder revision `1f95c18e667ea3108033b7b01fbe3131f01bb16b` has the same product tree. The correction merged at 16:36:35 UTC, within the single fix window ending at 16:39:34.758 UTC.

**ACCEPTED.** The exact correction passed every weighted suite at 1.0, both V4.1 ring modes, the full contract and capacity gates, and all 24 fresh simulator audits. Every candidate loss was below its paired starting loss. The final product tree remains frozen.

The three closed products remain Stage 1 `1bfbb3022ba3e064c0194577992456619ea36ae2`, Stage 2 `6142dddad9c87cc4e94116d840ffdd4947880e54` and Stage 3 `2d0e637a1d1bf30c6632df44cb21e65f6d1ad578`. The protected root files match the earlier accepted revision. The [opening audit](ledger-audit.md) covers 49 specification and 14 house obligations. The independently authored suite at `b15cef80494f91f6cd9b1e01dce18c088a6ad1a3` predates Stage 4 implementation inspection.

## V4.1 and ordered plan evidence

[V4.1](gate-907fee1.md) blocked the earlier revision after 0.520047 s and 0.530748 s plan responses exceeded the 0.5 s house margin. The correction shares prepared exposure rows and compiled inputs for identical layouts. The independent recheck used the same 300 deployments, 30-package ring and 50 mixed requests. It verified a legal plan with 9,000 upgrades in 30 shared groups, exact duplicate replies, prescribed conflicts, and exact replay after SIGKILL.

| Policy | Independent mixed-key peak | Limit |
| --- | ---: | ---: |
| Candidate | 0.346398 s | 0.500 s |
| Starting policy | 0.492214 s | 0.500 s |

Both selected commands exited 0. Logs are `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84-ring-candidate.log` and `s4-t2-10f1a84-ring-baseline.log` in the same directory. Specialist's component comparison matched pinned ordered upgrades in both policies at 29, 31, 32 and 33 slots. The 31-slot candidate median fell from 237.997 ms to 138.430 ms while the 9,000-upgrade digest stayed the same. Evidence is `/srv/df/b/band-work/scratch/specialist/v41-grouped.log`.

Builder's correction reproduced V4.1 on the rejected tree at 0.515754 s, passed the same wave on the corrected tree at 0.345678 s, and measured 0.1644 s in the separate maximum baseline ring. The corrected producer 180-day candidate run recorded a 0.2888 s plan peak and 0.4540 s scan peak. Earlier producer failures were 0.6155 s on a dense plan, 0.5689 s on range amendments, a connection failure in a 90,000-acceptance history run, and no HTTP status on day 59 of an Interrupted smoke run. The same Interrupted seed passed its retry at 0.0484 s. The [original gate record](gate-907fee1.md) retains the earlier details and corrected preflight evidence.

## Named checks and cold documented build

The host and final-stage repository-mode isolated runs both exited 0. Each suite had one weighted file. The counts below apply to both modes. The named checker printed no additional product requirement.

| Suite | Passes | Weighted file pass |
| --- | ---: | ---: |
| 1 | 8/8 | 1.0 |
| 2 | 12/12 | 1.0 |
| 3 | 6/6 | 1.0 |
| 4 | 6/6 | 1.0 |

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-1.log)
  stage 2: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-2.log)
  stage 3: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-3.log)
  stage 4: pass  (log: /srv/df/b/band-work/checks/s4-examiner-10f1a84-isolated/stage-4.log)
highest contiguous stage: 4
claimed stage: 4 on the shipped checks
```

The host output has the same stage pass lines and highest contiguous stage 4 in its own `s4-examiner-10f1a84-host` directory. Both `report.json` artifacts are there with their respective mode logs. The offline check exited 1 with the expected output:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

The literal `RUN.md` commands used a clean standalone Stage 4 folder and fresh BuildKit cache. The documented service reached health in 0.493347 s and loaded the sample in 0.447836 s. The browser matched the three exposure rows to the public API, and the sample provided observable advisory revision and accepted-risk evidence. The access files had mode 0600. The verifier checked that the sample and service logs did not expose the access value. All 60 documented unit tests passed. Ruff formatting and lint, default mypy and Node's JavaScript syntax check passed. The working directory, image base and dependency pins matched the documented distribution.

## Independent HTTP, temporal state and browser

All 17 applicable Stage 4 cases and 34 inherited cases passed. The same run passed the selectable starting policy's Stage 4 contracts and its three predecessor baseline regressions. The network probe found zero IPv4 default routes. Each disposable service ran with 2 vCPU and 3 GiB. The candidate's first health took 0.689778 s.

The 180-day workload exercised 54,000 scans, 300 deployments, 100 packages, 3,000 releases, 600 advisories, up to 180,000 open exposures and groups of 50 in-flight requests. Late scans changed the reconstructed history, while the accepted-prefix view preserved the previous answer. Those checks passed again after native transfer. The independent 90,000-acceptance fixture included 45,000 overlapping intervals. Each of 50 concurrent distinct historical summaries matched independently calculated risk and overdue counts, including expiry and overlap. The same wave passed after native import and hard restart.

| Independent temporal battery measure | Peak | House limit |
| --- | ---: | ---: |
| Scan | 0.402255 s | 0.5 s |
| Export | 0.336850 s | 0.5 s |
| Distinct histories before import | 0.113886 s | 0.5 s |
| Distinct histories after import and SIGKILL | 0.104570 s | 0.5 s |
| Reset | 1.121933 s | 5 s |
| Import | 2.779234 s | 5 s |
| Hard recovery after acceptance archive import | 1.593896 s | 30 s |

The three genuine predecessor archives retained exact earlier successes and refusals. The composed transfer kept Stage 2's day-7 `as_of` floor alongside Stage 3's day-12 scan and `known` floors. The pre-storage donor at `fb3ee1730254954f7eeacf7e71ad49780ce91f5e` retained all recorded plan replies through import, native transfer and SIGKILL. A terminal withdrawal preserved pre-withdrawal history after a late scan and hard restart. A new amendment and acceptance were refused for the withdrawn advisory.

The browser check passed keyboard use at 1280 × 800, 768 × 900 and 360 × 800, plus desktop pointer use. It exercised unopened, loading, populated, filtered, empty, refreshed, access-error, recovery, superseded-response and exact-integer states. The screenshot review showed visible loading and focus, readable text and badges, and no horizontal overflow. The browser check took 19.141 s. Screenshots are at `/srv/df/b/band-work/checks/s4-examiner-10f1a84-browser`.

## Paired simulator results

All 24 HTTP runs passed the Stage 4 simulator audit, including its accepted-prefix reads. The candidate had lower loss in every pair. Each profile used two default seeds and one maximum seed from the private post-pin schedule, which was checked against all 48 development seeds. The defaults ran for 90 days with 200 deployments. The maximum runs had 180 days, 300 deployments, 20 teams, 100 packages and 600 advisories. Their release counts were 1,485 for standard, 1,394 for shared, 1,351 for staggered and 1,438 for interrupted.

| Profile | Size | Seed | Starting loss | Candidate loss | Score | Wall s, starting / candidate | Peak request s, starting / candidate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| standard | default | 392113940 | 142,324,099 | 66,010,680 | 53.6 | 43.076 / 40.291 | 0.042176 / 0.189645 |
| standard | default | 599002820 | 174,438,206 | 75,616,631 | 56.7 | 43.167 / 42.213 | 0.049628 / 0.076483 |
| standard | maximum | 708074896 | 1,135,555,133 | 462,599,937 | 59.3 | 178.955 / 148.388 | 0.262250 / 0.203471 |
| shared | default | 262188951 | 253,915,040 | 68,475,897 | 73.0 | 49.086 / 45.982 | 0.085507 / 0.072712 |
| shared | default | 923890883 | 302,863,037 | 85,548,949 | 71.8 | 53.022 / 48.311 | 0.101661 / 0.078758 |
| shared | maximum | 863101164 | 1,495,157,439 | 305,686,826 | 79.6 | 153.885 / 128.591 | 0.179149 / 0.174353 |
| staggered | default | 721483541 | 280,054,637 | 86,007,571 | 69.3 | 50.432 / 47.552 | 0.098359 / 0.074882 |
| staggered | default | 456012072 | 332,222,730 | 106,520,900 | 67.9 | 50.592 / 46.641 | 0.066162 / 0.070395 |
| staggered | maximum | 998237096 | 1,626,562,614 | 358,864,314 | 77.9 | 177.046 / 140.127 | 0.384929 / 0.155735 |
| interrupted | default | 414976471 | 321,391,362 | 89,459,103 | 72.2 | 47.537 / 44.391 | 0.084339 / 0.070428 |
| interrupted | default | 235884315 | 356,913,674 | 172,513,415 | 51.7 | 52.133 / 50.422 | 0.071632 / 0.090780 |
| interrupted | maximum | 830423688 | 2,223,526,185 | 570,299,852 | 74.4 | 193.833 / 145.487 | 0.352246 / 0.249863 |

The eight default scores averaged 64.525. The longest ordinary simulator response was 0.384929 s in the staggered maximum starting-policy run. The slowest reset was 1.063612 s. Total simulator wall time was 2,022.983 s including generation and audits. Logs preserve the individual play and audit times.

Scaling the slowest default run by days and deployments projects a maximum run at three times that default wall time. The measured maximum adds the actual cost of the larger history audits and requests.

| Profile | Projected maximum s | Slowest measured maximum s | All six runs s | Mean default score |
| --- | ---: | ---: | ---: | ---: |
| standard | 129.500 | 178.955 | 496.091 | 55.15 |
| shared | 159.066 | 153.885 | 478.877 | 72.40 |
| staggered | 151.776 | 177.046 | 512.389 | 68.60 |
| interrupted | 156.400 | 193.833 | 533.803 | 61.95 |

## Full capacity in both policies

I rebuilt the exact product from the detached clone and ran the shared Stage 4 capacity and dependency-ring fixtures against that image. Each 180-day run exercised 54,000 scans, 3,000 releases, a 180,000-exposure fleet and waves of 50 concurrent requests. The 1,000-slot plans returned 6,478 upgrades, including 22 shared groups. Same-key replays, conflicting requests, historical state, amendments, hard recovery and exact cached responses passed. Each separate 30-package ring left its exposures open at 29 slots and returned 9,000 upgrades in 30 shared slots at 31.

| Measure | Candidate | Starting policy |
| --- | ---: | ---: |
| 1,000-slot plan peak | 0.2836 s | 0.2927 s |
| Conflicting plan request peak | 0.1257 s | 0.1267 s |
| Scan peak | 0.2931 s | 0.2464 s |
| 50 range amendments peak | 0.1618 s | 0.1634 s |
| 50 native imports peak | 2.5813 s | 2.6804 s |
| Hard recovery | 2.3034 s | 2.5011 s |
| 180-day wall time | 211.71 s | 212.51 s |

The independent reproduction used the named Builder fixtures on a separately built image whose source was the inspected detached clone. Both capacity and ring commands exited 0. The logs are `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84-capacity-candidate.log` and `s4-t2-10f1a84-capacity-baseline.log` in the same directory.

The separate full plan archive held all 180 plan days in 1,906,102 bytes. Sampled cached replies survived hard restart and native transfer byte for byte. The fixture verified exposure close and reopen operations, historical answers and the range-amendment wave after the storage exercise. Its 50 range amendments peaked at 0.1613 s and its plan archive export took 0.0615 s. The command exited 0 after 57.65 s, recorded in `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84-plan-archive.log`.

## Obligation coverage

| IDs | Evidence |
| --- | --- |
| O4.1, H4.1, H4.8–9 | Verified pure-copy ancestry, exact and frozen trees, protected files, independent suite chronology, inherited results, named weighted reports and candidate offline output. |
| O4.101–109, O4.201–204 | Authorization, path/body/key precedence, amendment and withdrawal records, earlier effective exploitation dates, terminal withdrawal recovery and exact replies. |
| O4.301–309, O4.401–405, O4.501–504 | Reconstructed exposure openings and fix-by dates, same-day event ties, late and stale scan boundaries, accepted-prefix reads, sustained maximum data and exact historical results. |
| O4.601–609, O4.701–702, O4.901, H4.4 | Acceptance scope, overlap, expiry and zero risk, both policies with grouped dependency legality, deterministic ordered plans, and the interrupted profile's observed scan behavior after failures. |
| O4.801–805, O2.601–603, O3.501–506, O1.1201–1207 | All three genuine predecessor formats, composed import floors, native transfer, plan archive written before storage changes, and byte-exact success and refusal replay after SIGKILL. |
| O1.209, H4.2–3, H4.5–6 | Repeated V4.1 evidence and corrected mixed-key timing, both 1,000-slot capacity modes, 90,000 acceptances, cold Docker, resource margins, quality and separate sample/browser checks. |
| H4.7, H4.10–12 | Pinned rounds and stability evidence, 24 exact fresh workloads and audit outcomes, raw loss and latency tables, exact revision and recorded predecessor comparisons. |
| H4.13–14 | Separate final-main check and Lead report follow Stage 4 closure records. |

The timed exact-revision checks ran from 16:37:48 to 17:35:45 UTC, a wall time of 57 minutes 57 seconds including time queued on the heavy lock. Completion was 171 minutes 8 seconds after Stage 4 opened. Product work ended within its 120-minute cutoff.

All independent commands ran from `/srv/df/b/starfield-buildathon-2026` under `/srv/df/b/band-work/locks/heavy.lock` with bytecode writes disabled. The named acceptance command used `--repo /srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84 --stage 4 --mode isolated`. The independent runner used the four product folders in that clone and the recorded seeds. Its `contracts` and `workloads` phases ran separately. The 180-day capacity runs used Builder's `stage4_capacity.py` and `stage3_ring.py` against the clone-built image, and the plan archive used `stage4_plan_archive.py --policy candidate --days 5`. The exact check logs, status files and timing markers use the prefix `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84-`.

## Post-acceptance fault comparison

Both mutations ran in throwaway copies of the accepted product. The comparison finished in 65.494 s within the 120 s budget and exited 0.

| Seeded change | IDs | Supplied isolated suites | Independent check |
| --- | --- | --- | --- |
| Allow only 13 days of late scans | O4.401–402 | Suite 4 caught one failure. Suites 1–3 passed. | Caught by the 14-day scan and accepted-prefix fixture. |
| Exclude the acceptance end day from exposure records | O4.606–608 | All four suites passed. | Caught by the explicit final-day acceptance and overdue assertions. |

The product and frozen predecessors retain their accepted trees. The raw comparison is `/srv/df/b/band-work/scratch/examiner/s4-t2-10f1a84-faults.log`.
