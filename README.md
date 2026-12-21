# Exposure by No Humans Were Harmed: one dispatch, four seats, four stages

**Track `exposure` · Starfield x BAND Dark Factory, December 2026 · Team No Humans Were Harmed (Ron Tamerin)**
[Video](https://youtu.be/fp4QJruL4vU) · [Presentation](deck/presentation.pdf) · [The factory: FACTORY.md](FACTORY.md) · [Mandates](mandates) · [Every message: room.json](room.json) · [Check it yourself](#check-it-yourself)

Exposure tells a company which of its running software is open to a published security problem, what is overdue, and which upgrades to make today with its few maintenance slots.

- **Built by four AI seats** in one Band room (Lead, Builder, Specialist, Examiner; all Codex on `gpt-6.2-sol`): 4 of 4 stages in **7 h 14 min** for **$138.83** of model use at the kit's prices.
- **One human message.** Nobody wrote, approved or committed anything between the dispatch (07:40:17 UTC, 18 Dec 2026) and the final report (14:54:22 UTC). A permission ask was set to be denied after five seconds.
- **A seat whose job is to say no.** The Examiner writes its checks from the spec before it opens the code, gates every stage on a fresh clone and cannot edit product code. After each acceptance it seeded four faults: its checks caught 16 of 16, the kit's shipped checks 4 of 16.
- **Findings changed the code before every close.** The band's final report lists ten findings and decisions that changed work. The room also shows two requests far over the spec's 1 s limit (4.2 s at stage 1, no answer in 15 s at stage 3), found by the producers' own full-volume checks and fixed before delivery.
- **Estimated Exposure score 50 / 60 / 68 / 64** of 100 for stages 1 to 4 (0 is the spec's starting policy) on 37 simulator quarters, and 56 / 68 / 73 / 67 on 36 others. The operator measured both on the closed stage folders. The judges' quarters are unseen.
- **Two defects we know of**, found by our own audits of the closed stage folders, are under [Known limits](#known-limits). The code is as the band delivered it.

![The stage-4 dashboard with the band's sample fleet, filtered to one ecosystem](evidence/screens/dashboard-desktop-16-wren-scrolled-to-summary.png)

| Stage | Accepted commit | Opening handoff to close (timebox) | Shipped checks, isolated mode, fresh clone | Estimated score, 37 quarters: mean (range) | 36 other quarters: mean (range) |
|---|---|---|---|---|---|
| [1](stage-1) | `83e514f` | 62 min (60) | 8/8 | 50.0 (45.1 to 55.8) | 56.1 (52.2 to 58.4) |
| [2](stage-2) | `afb5aeb` | 73 min (80) | 8/8, 12/12 | 60.3 (55.4 to 63.8) | 67.8 (62.6 to 76.4) |
| [3](stage-3) | `4a9025a` | 131 min (120) | 8/8, 12/12, 6/6 | 67.7 (51.5 to 78.9) | 73.2 (58.3 to 80.1) |
| [4](stage-4) | `73f2de2` | 159 min (150) | 8/8, 12/12, 6/6, 6/6 | 63.6 (44.4 to 78.4) | 67.3 (53.4 to 77.0) |

Every close candidate was accepted at its first full gate. Stages 1, 3 and 4 closed 2, 11 and 9 minutes past their timeboxes, because the gate on a fresh clone was still running. All score sets are in one table in [FACTORY.md](FACTORY.md#every-score-in-one-table).

## The evidence, by judging criterion

| Criterion | What we claim | Where to check it in under a minute |
|---|---|---|
| Factory: generic | The four mandates name no part of this task. They say who owns what, how work is handed over and what blocks a revision | Read [mandates/examiner.md](mandates/examiner.md) (41 lines); [how to point them at another problem](FACTORY.md#point-it-at-another-problem) |
| Factory: effective | 4 of 4 stages. A ledger of 80, 64, 28 and 33 spec clauses plus 15 task requirements per stage, each with a proving check. 16 of 16 seeded faults caught, against 4 of 16 by the shipped checks | [records/final-report.md](records/final-report.md); the fault table in [FACTORY.md](FACTORY.md#seeded-faults) |
| Factory: reusable, costs measured | Setup scripts, Band settings, time per stage, tokens and spend, what each design choice cost, what failed | [FACTORY.md](FACTORY.md) sections 2, 4 and 6; [evidence/setup/](evidence/setup) |
| Exposure score | Played by the operator with the kit's simulator and scorer over HTTP against the unmodified stage folders. The starting policy is the service's own documented switch | [Every score in one table](FACTORY.md#every-score-in-one-table); [evidence/measure/results-run-c.md](evidence/measure/results-run-c.md) |
| Teamwork: collaboration | Product commits from two seats (37 and 30), checks from a third (33), records from a fourth (19). Every pair of seats mentions each other both ways | `git shortlog -sn --no-merges`; [where to look in room.json](FACTORY.md#where-to-look-in-roomjson) |
| Teamwork: autonomy | One message from a person, the first. No seat mentions the person. Each later spec was first opened 5 to 11 seconds after the stage before it closed | [Check it yourself](#check-it-yourself); [evidence/settings.md](evidence/settings.md) |
| App | A dashboard with every state the stage-2 spec names, plus loading, failed-refresh and history views, on phone and desktop, light and dark. One command loads a sample fleet | [See the dashboard with data](#see-the-dashboard-with-data); [evidence/screens/](evidence/screens) |

## What went wrong, and how the factory caught it

- **10:16:28 UTC, stage 3.** The Builder ran the Specialist's first dependency planner on a full-volume fixture (300 deployments, 180,000 open exposures, 50 requests in flight). It had passed its unit tests; it gave no answer within 15 s, and the spec allows 1 s (message `dc888ab1`). Three minutes earlier the Specialist's own check had shown plans of 0.60 s and it had begun the rework (`624630e5`).
- **Six minutes later** the Builder reran the wave with the Specialist's reworked planner (commit `bbc23ca`, which reuses exact dependency walks): 0.46 s, every reply in the wave byte-identical (`b9407c21`). At the gate the accepted tree took 0.37 s.
- **07:52:19, stage 1.** The Builder's own load check measured a summary read at 4.247 s (`8b9cb517`). Three commits later the slowest request of that check was 0.338 s (`14aef7ca`). The eight shipped stage-1 checks use small fixtures and no load.
- **One block was about our own rule, not the spec.** At stage 4 the Examiner blocked two main-line deliveries (12:50:33 and 13:16:47, `77f63d8d`, `e87ad330`) because requests went over 0.5 s, the half of the spec's 1 s that the dispatch allows. The first measured value was 0.505 s. Changes by both producers cleared it 49 minutes after the first block; the same checks then peaked at 0.43 s.
- **What the factory did not catch.** An audit made outside the band built an input the band never built: a requirement chain that cannot be satisfied, with three alternative versions per package. The same search then needs 1.5 to 2 s for 10 packages.

## Check it yourself

`R` is a clone of this repository. Kit commands run from the kickoff kit's folder.

| Claim | Command | Expected |
|---|---|---|
| One human message | `python3 -c "import json;m=json.load(open('R/room.json',encoding='utf-8'))['messages'];print(sum(x['messageType']=='text' and x['senderType']=='User' for x in m))"` | `1` |
| Two seats wrote the product code | `git -C R log --no-merges --format=%an -- stage-1 stage-2 stage-3 stage-4 \| sort \| uniq -c` | `37 Builder`, `30 Specialist` and nobody else |
| A third seat wrote the checks, a fourth the records | the same with `-- verification`, then `-- records` | `33 Examiner`; `19 Lead` |
| The stage folders are the trees the Examiner accepted | `git -C R rev-parse HEAD:stage-1 HEAD:stage-2 HEAD:stage-3 HEAD:stage-4` | the four "Frozen service tree" ids in [records/final-report.md](records/final-report.md), starting `c24a705`, `d30d525`, `3346d37`, `4cb7b4c` |
| The room file is the console download | `sha256sum R/room.json` | `9771cdc207bd909f1b4b6fd65bbdf1ce07a4cee5918270bfcfb70056db69cab1` |
| The offline gates pass | `python -m harness check R --track exposure` | a line that begins `ok — gates 1, 2 and the mandate part of gate 4 pass.` |
| Each folder claims its stage | `python -m harness run --track exposure --repo R --all --mode isolated` | `stage-N/: claims stage N on the shipped checks`, four times |
| No later spec was opened early | search `room.json` for `spec/stage-2.md`, `spec/stage-3.md`, `spec/stage-4.md` | first tool calls `efbc23c2` (08:43:54), `23f9e24b` (09:57:14), `5e6d964c` (12:08:33); the stages before closed at 08:43:43, 09:57:09, 12:08:27 |
| The score can be repeated | [evidence/measure/README.md](evidence/measure/README.md), one quarter | the `loss` of the same stage, profile and seed in `evidence/measure/raw/run-c-fresh.jsonl` |

## See the dashboard with data

The dispatch asks for one sample-data command from stage 2 on. The band designed and wrote it.

```sh
cd stage-4
# 1. build and start: the first command in RUN.md (needs only Docker)
# 2. load the sample fleet; it prints the page address and a demo ops token
docker exec exposure-stage4 python sample_data.py
```

The sample has 60 deployments and 240 open exposures on day 14. The page shows a note before any data, the token hidden with a show control, five figures each with a one-line explanation, the time of the last read, "Showing 50 of 240", days left or overdue beside each fix-by day, the top-level package that brings a vulnerable one in, and accepted risk. Two history boxes read an earlier day as it was known then or as it is known now. A failed refresh keeps the rows, marks them out of date and offers Retry. Start the container with `-e EXPOSURE_POLICY=baseline` to see the spec's starting policy instead of the planner.

| Phone | A past day | Wrong token |
|---|---|---|
| ![Phone layout](evidence/screens/dashboard-phone-3-fleet.png) | ![Day 2 as known on day 2](evidence/screens/dashboard-desktop-5-history-day2-known2.png) | ![Access error](evidence/screens/dashboard-desktop-2-wrong-token.png) |

## Three runs, one factory

Runs A and B were made while we developed the factory. Only run C is submitted. Same model, harness and machine each time; the mandates and the dispatch changed.

| | Run A (branch `run-a`) | Run B (branch `run-b`) | **Run C (this branch)** |
|---|---|---|---|
| Mandates, date | v8, 15 Dec | v9, 16 Dec | v10, 18 Dec |
| Delivery time | 2 h 50 min | 6 h 26 min | 7 h 14 min |
| Model spend | $46.86 | $101.79 | $138.83 |
| Planner experiments per stage | stage 1 only | 3, 3, 4, 3 rounds | 12, 19, 10, 11 rounds |
| Estimated score, the same 37 quarters | 39.9 / 52.0 / 17.5 / 17.7 | 46.4 / 58.5 / 67.7 / 62.6 | 50.0 / 60.3 / 67.7 / 63.6 |
| Seeded faults caught: band's checks, shipped checks | 16 of 16, 7 of 16 | 8 of 8, 2 of 8 | 16 of 16, 4 of 16 |
| Sample data for the dashboard | none | two steps | one command |

A to B: 3 h 36 min and $55 more moved stages 3 and 4 from 17.5 and 17.7 to 67.7 and 62.6. B to C: 48 min and $37 more bought 3.6 and 1.8 points at stages 1 and 2, nothing at stage 3, one point at stage 4, and the dashboard described above. These are observed runs with several changes at once, not controlled experiments. What changed in the mandates is in [FACTORY.md](FACTORY.md#three-runs-and-what-each-change-bought).

## Known limits

Found by three spec audits made outside the band and by the operator's review of the page. Not fixed: the code is as the band delivered it. The two defects can be reproduced from `evidence/audit/`.

- **Version order, stages 2 to 4.** In the `crane` ecosystem a version part made only of zeros and followed by `~` sorts wrongly: `0~rc1` is placed after `0`, and `1.0-0~1` after `1.0`. The spec's own example (`1.0~rc1-1` before `1.0-1`) is right. The simulator never makes such versions; a hidden ordering check could.
- **A slow plan on a contrived input, stages 3 and 4.** The search for upgrades that satisfy requirements has no step bound. An unsatisfiable chain with three alternative versions per package took 1.5 to 2 s at 10 packages. A plain chain of 40 packages took 0.2 s. In 527 simulator quarters the slowest request was 0.28 s.
- **Upgrades that close nothing.** With spare slots the planner adds legal upgrades to versions outside every known advisory range. The band read rules 3 and 4 of the spec as allowing it and recorded the reading. A check that expects only closing upgrades would fail these plans.
- **Dashboard.** It shows the first 50 rows the spec asks for, with the total, but offers no way to reach the rest. Rows are in id order, so urgent rows are not first. At 1440 x 900 the first row is below the first screen. The sample fleet repeats the same four rows per deployment.
- **A disk sync on every write.** Alone on a real disk the slowest request at the largest size was 0.28 s. We did not test a busy shared disk.
- **One rule of the dispatch was broken once.** At 09:40:00 the Builder searched the kit's README for a flag name (`f8a7e954`). The search matched nothing and printed nothing.

## What we do not claim

- A result on the hidden checks: 91 to 97% of each stage's checks are held back.
- A judged Exposure score: the held quarters and the organizers' full mark are unseen.
- Review across model families: all four seats run one model. [FACTORY.md](FACTORY.md#one-model-family) says what we did instead and where it fell short.
- Mandates proven on many problems: an earlier version built the kit's practice counter, this version built Exposure, and nothing else.

## How to read this repository

| Path | What it is | Written by |
|---|---|---|
| [FACTORY.md](FACTORY.md), this file | The factory, its cost, how it catches bad work, what failed | operator |
| [mandates/](mandates) | One standing instruction per seat; each starts with harness, model, effort and provider | operator, before the dispatch |
| [dispatch.md](dispatch.md), [evidence/dispatch.txt](evidence/dispatch.txt) | The dispatch template and the exact text sent | operator |
| [room.json](room.json), [usage.json](usage.json) | The room as downloaded from the Band console; tokens per model from `harness usage` | Band; the kit |
| [stage-1/](stage-1) to [stage-4/](stage-4) | One complete service per stage: Dockerfile, RUN.md, source, tests, sample data | Builder and Specialist |
| [verification/](verification) | Acceptance suites, gate records, fault comparisons | Examiner |
| [records/](records) | Obligation ledgers, planner rounds, stage-close records, final report | Lead |
| [evidence/](evidence) | Settings read back, setup scripts, the operator's measurements with raw rows, screenshots | operator |
| branches `run-a`, `run-b` | The two development runs, complete | earlier bands and operator |

## Licence

MIT, see [LICENSE](LICENSE). The services use only the Python standard library; the base image is pinned by digest.
