# Exposure, built by a four-seat dark factory

**Team:** No Humans Were Harmed (Ron Tamerin) · **Track:** exposure · **Event:** Starfield x BAND Dark Factory, December 2026

**Result:** 4 of 4 stages, each folder claiming its stage on the shipped checks in isolated mode on a fresh clone · **2 h 50 min** from the one dispatch to the final report · **$46.86** model spend at list price · the band's own checks caught **16 of 16** seeded faults, the shipped checks 7 of 16.

Four Codex seats on `gpt-6.2-sol` in Band Desktop: a Lead that coordinates and writes no product code, two producers with disjoint ownership (Builder for the core, Specialist for the planner and the dashboard), and an Examiner that writes its acceptance checks before reading the code, gates every stage on a fresh clone with the supplied simulator, and can block any revision. One human message started the run; nothing else came from a person.

## How to read this repository

| Path | What it is |
|---|---|
| FACTORY.md | The factory: seats and setup, design choices and costs, what failed, time per stage and spend per run, how it catches bad work, how to stand it up |
| mandates/ | One standing instruction per seat, named after the seat; each starts with the harness, model, effort and provider it ran |
| dispatch.md | The dispatch template; the exact text sent is evidence/dispatch.txt |
| room.json | The judged room, downloaded from the Band console unchanged |
| usage.json | Tokens per model, from `python -m harness usage` |
| stage-1/ … stage-4/ | One complete service per stage: Dockerfile, RUN.md, source |
| verification/ | The Examiner's acceptance suites, fault-seeding tables and verdicts |
| records/ | The Lead's ledgers, work splits, stage-close records and final report |
| evidence/ | The dispatch as sent, Band settings read back, the model bake-off, the sample-data helper |

## See the dashboard with data

A fresh container holds no data and no token. Start stage 4 as `stage-4/RUN.md` says, then from the repository root,
with the kit's Python requirements installed, run

```sh
python evidence/see_it_with_data.py /path/to/starfield-buildathon-2026 http://localhost:8080 4
```

It **resets** the service, so use a disposable instance, then loads 20 simulated days through the public API with
the event kit's own simulator and prints the operations token to submit in `/dashboard`. For stage 2 or 3, start
that folder instead and pass `2` or `3`: the stage number must match the running folder. The helper is the
operator's, not the band's.

Build from a normal readable checkout (umask 022): with umask 077 the copied sources are unreadable inside the
images and the services fail at startup.

## Four short answers

- **Crew:** Lead (coordination, ledger, rulings, stage close), Builder (core and integration), Specialist (planner, dashboard, parsers), Examiner (independent verification and the verdict). All Codex · gpt-6.2-sol · effort high.
- **Who talks to whom:** the Lead hands each stage to everyone; the Specialist delivers to the Builder; the Builder delivers the integrated line to the Examiner; the Examiner's verdicts go to the producer and the Lead; nobody mentions the person.
- **One flow (stage 3):** Lead HANDOFF 17:31 → the Builder's full-volume check times out at 12 s in the Specialist's planner 17:47 → Specialist DELIVERY with a fixed selector, 175 ms on the Builder's fixture 17:51 → the Builder's integrated HTTP race at 487 ms 17:59 → Lead names the close candidate 18:00 → Examiner VERDICT ACCEPTED on a fresh clone 18:11 → Lead STAGE CLOSED 18:12.
- **Without the room:** no work item reaches a producer with the spec, no verdict stops a revision, and no stage closes.

## Links

The video (2 min 25 s, the real room and the app) and the presentation (PDF, 8 slides) are uploaded with the submission. Earlier runs and the model bake-off are in FACTORY.md section 9; they were not judged.

## Licence

MIT, see LICENSE.
