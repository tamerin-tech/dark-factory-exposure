# Exposure, built by a four-seat dark factory

**Team:** No Humans Were Harmed (Ron Tamerin) · **Track:** exposure · **Event:** Starfield x BAND Dark Factory, December 2026

**Result:** 4 of 4 stages, each folder claiming its stage on the shipped checks in isolated mode on a fresh clone · planner scores of **46 / 59 / 68 / 63** for stages 1 to 4 against the spec's starting policy, on 37 fresh simulator quarters with none broken · **6 h 26 min** from the one dispatch to the final report · **$101.79** model spend at list price · two blocked verdicts, both fixed inside their window.

Four Codex seats on `gpt-6.2-sol` in Band Desktop: a Lead that coordinates and writes no product code, two producers with disjoint ownership (Builder for the core, Specialist for the planner and the dashboard), and an Examiner that writes its acceptance checks before reading the code, gates every stage on a fresh clone with the supplied simulator, and can block any revision. One human message started the run; nothing else came from a person.

![The stage-4 dashboard with 30 simulated days](evidence/screens/dashboard-desktop.png)

## How to read this repository

| Path | What it is |
|---|---|
| FACTORY.md | The factory: seats and setup, design choices and costs, what failed, time per stage and spend, how it catches bad work, what we know is imperfect, how to stand it up |
| mandates/ | One standing instruction per seat, named after the seat; each starts with the harness, model, effort and provider it ran |
| dispatch.md | The dispatch template; the exact text sent is evidence/dispatch.txt |
| room.json | The judged room, downloaded from the Band console unchanged |
| usage.json | Tokens per model, from `python -m harness usage` |
| stage-1/ … stage-4/ | One complete service per stage: Dockerfile, RUN.md, source, tests, and from stage 2 a sample-data loader |
| verification/ | The Examiner's acceptance suites, gate records, fault tables and verdicts |
| records/ | The Lead's ledgers, the Specialist's planner rounds, stage-close records and the final report |
| evidence/ | The dispatch as sent, Band settings read back, setup scripts for any harness or model, the operator's measurements with raw results, screenshots, the model bake-off |
| branch `run-a` | Our earlier, faster run with the previous mandates, complete; FACTORY.md section 4 says what it taught us |

## See the dashboard with data

The band wrote this path itself; every stage folder from stage 2 has it in its RUN.md. For stage 4:

```sh
cd stage-4
docker build -t exposure:stage-4 . && docker run --name exposure-stage-4 --cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-4-data:/data exposure:stage-4
# in a second terminal
docker exec exposure-stage-4 python /app/sample.py
docker cp exposure-stage-4:/tmp/exposure-sample-access ./exposure-sample-access
```

Open `http://localhost:8080/dashboard` and enter the ops token from that file. The sample shows an exploited, an overdue and an open exposure, an empty filter and the access error. For a fuller fleet (the picture above), `python evidence/see_it_with_data.py /path/to/starfield-buildathon-2026 http://localhost:8080 4 30` loads 30 simulated days with the kit's simulator; it resets the service first. Add `-e EXPOSURE_POLICY=baseline` to `docker run` to see the spec's starting policy instead of the planner.

| Phone | Wrong token |
|---|---|
| ![Phone layout](evidence/screens/dashboard-phone.png) | ![Access error](evidence/screens/dashboard-wrong-token.png) |

## Four short answers

- **Crew:** Lead (coordination, ledger, rulings, stage close), Builder (core and integration), Specialist (planner in registered rounds, dashboard, parsers), Examiner (independent verification and the verdict). All Codex · gpt-6.2-sol · effort high.
- **Who talks to whom:** the Lead hands each stage to everyone; the Specialist posts each planner round to the Lead and delivers to the Builder; the Builder delivers the integrated line to the Examiner and sends what its checks find straight to the Specialist; the Examiner's verdicts go to the producer and the Lead; nobody mentions the person.
- **One flow (stage 4):** Lead HANDOFF 14:44 → Specialist posts its objective model 14:45 and three planner rounds, pinned 15:16 → Builder integrates, DELIVERY 16:13 → Lead names the close candidate → Examiner VERDICT BLOCKED 16:29 (a plan request took 0.52 s under 50 simultaneous requests, over our half-second margin) → Specialist and Builder fix it by 16:36 with identical plans → Examiner VERDICT ACCEPTED on a fresh clone 17:37 → Lead STAGE CLOSED 17:38.
- **Without the room:** no work item reaches a producer with the spec, no round is registered before it is measured, no verdict stops a revision, and no stage closes.

![The room: the Specialist's objective model and first registered round](evidence/screens/room-objective-model-and-round-1.jpg)

## Links

The video and the presentation (PDF) are uploaded with the submission. Earlier runs and the model bake-off are in FACTORY.md section 9; they were not judged.

## Licence

MIT, see LICENSE.
