# FACTORY.md: a four-seat software factory in Band Desktop

## 0. In one screen

- **What it is.** Four coding-agent seats in one Band room: a Lead that coordinates and writes no code, two producers with separate files (Builder, Specialist), and an Examiner that writes its checks from the spec, gates every stage on a fresh clone and decides ACCEPTED or BLOCKED.
- **What it did.** From one human message it built all four Exposure stages in 7 h 14 min for $138.83 of model use. Every close candidate was accepted at its first full gate.
- **How it catches bad work.** Full-volume checks by the producers before delivery, an acceptance suite frozen before the Examiner opens any product code, a gate on a fresh clone, and four seeded faults per stage after acceptance: 16 of 16 caught by the Examiner's checks, 4 of 16 by the kit's shipped checks.
- **What it scores.** Estimated 50.0 / 60.3 / 67.7 / 63.6 for stages 1 to 4 on 37 simulator quarters, and 56.1 / 67.8 / 73.2 / 67.3 on 36 others (section 5). The judges' quarters are unseen.
- **What went wrong.** Three audits of the closed stage folders, made outside the band, found two defects the band did not find (section 6.2). Three stages closed a few minutes past their timeboxes. All four seats run one model family.
- **The judged run.** Room `exposure-c`, dispatched 2026-12-18 07:40:17 UTC, final report 14:54:22 UTC, the band's final main `58868f375e6c14583cb290f483ee03efd118ea8e`. The operator committed the mandates, the licence and two placeholder files before the dispatch, and README, FACTORY, room.json, usage.json, dispatch.md and evidence/ after the final report; nothing else. Two earlier runs, A and B, were made while we developed the factory; they are on branches `run-a` and `run-b` and are not submitted.

With five minutes: read this screen, the [fault table](#seeded-faults), [the one blocked verdict](#34-the-one-blocked-verdict-told-plainly) and the [known limits](#62-known-limits-of-what-was-delivered).

Contents: [1 What it is](#1-what-it-is) · [2 Stand it up yourself](#2-stand-it-up-yourself) · [3 How it catches bad work](#3-how-it-catches-bad-work) · [4 What it cost](#4-what-it-cost) · [5 The score](#5-the-score) · [6 What failed and what we do not claim](#6-what-failed-and-what-we-do-not-claim) · [Appendices](#appendix-a-hashes)

## 1. What it is

### 1.1 Seats

All four seats: Codex, `gpt-6.2-sol`, effort high, served by Azure OpenAI.

| Seat | The one job it owns | What it refuses | Why it is its own seat | Commits to |
|---|---|---|---|---|
| Lead | Opens each spec, keeps the obligation ledger, splits the work, sets timebox and pin time, rules on contested verdicts, closes stages, writes the final report | Writing product code. A close without ACCEPTED on that exact revision. A delegation without the whole task and spec | A coordinator that also codes makes every handoff wait for its own work | `records/` |
| Builder | The core: state, interfaces, persistence, concurrency, state carried in from earlier versions. Packaging. Integration of the main line | Delivering when a check fails or a margin breaks. Touching another seat's files | One owner for the main line and for every merge into it | `stage-N/` core |
| Specialist | Parts behind an interface: the page with its sample data, parsers and version rules, and the scored logic (the planner), improved in registered experiments | A candidate that was not registered before it was measured, or that is judged on the inputs it was developed on | The scored logic needs a seat that works on it for the whole stage, in files nobody else touches | `stage-N/` components, merged by the Builder |
| Examiner | Independent verification: acceptance suite, failure battery, simulator score table, fault seeding, the verdict | Editing product code. A check that ran only in a producer's tree. A delivery without a full commit id | The seat that says ACCEPTED must not have written what it accepts | `verification/` |

### 1.2 How work moves

1. The person sends one dispatch. The Lead posts ROLL CALL; each seat answers RECEIVED.
2. The Lead opens the stage's spec and posts one HANDOFF to every seat: the work split (separate files, one owner each), then the complete task and the whole spec word for word, the timebox, the pin time and the margins.
3. The Lead commits the obligation ledger: every testable sentence of the spec with an owner and a proving check, plus the requirements of the task itself. The Examiner audits it, then freezes its own black-box suite before it opens any product code.
4. The Specialist posts an objective model (what the score adds up, what the spec's starting policy ignores). It then runs planner experiments, called rounds, until the pin time. Each round names two to four single-change candidates and the pass rule in the room before anything is measured, then posts the result table.
5. The Builder builds the core, merges the Specialist's deliveries, and runs every limit at full volume. What its checks find in the Specialist's files goes straight to the Specialist, with the command.
6. The Builder posts DELIVERY with the commit id of the integrated main line. The Lead names it as close candidate in a HANDOFF that repeats task and spec. The Examiner gates it on a fresh clone: the shipped checks in isolated mode, its own suites, the full-volume battery, the simulator score against the starting policy on seeds drawn after the pin, the quality tools, and RUN.md followed to the letter.
7. The Examiner posts VERDICT ACCEPTED or VERDICT BLOCKED with the clause, the command, and expected against observed. On BLOCKED the producer fixes and redelivers. After ACCEPTED the Lead posts STAGE CLOSED with the record, and the Examiner seeds four faults in throwaway copies.
8. The Lead opens the next spec. After the last stage it posts the final report, the last message in the room.

### 1.3 Words used in the room

Every seat message starts with one header, so `room.json` can be searched for them: `ROLL CALL`, `HANDOFF`, `RECEIVED`, `DELIVERY rev`, `VERDICT ACCEPTED`, `VERDICT BLOCKED`, `CONTEST`, `RULING`, `BLOCKER`, `STAGE CLOSED`, `NOTE`. Run C used no CONTEST and no RULING.

| Id | Meaning |
|---|---|
| `O3.012` | Obligation 12 of stage 3: one testable sentence of the spec, in `records/stage-3-ledger.md` |
| `H4.06` | House row: a requirement of the dispatch or the mandates, not of the spec (run instructions, sample data, selectable starting policy, committed tests, the half margin on time limits) |
| `W2.3` | Work item 3 of stage 2, with one owner and its files |
| `V4.1` | Verdict 1 of stage 4 |
| pin | The moment the Specialist freezes the winning planner for the stage |
| close candidate | The revision the Lead proposes for acceptance |
| registered | Posted in the room before it is measured |

### One model family

All four seats run the same model. A second family on the Examiner seat was planned and dropped: our credits did not cover one. Copies of one model can share blind spots, and this run shows it: three audits from outside the band found two defects that none of the four seats found (section 6.2).

What stands in for a second family is process:

- The Examiner writes its suite from the spec and the ledger and commits it before it opens any product file. The room confirms it: between each stage's opening HANDOFF and the Examiner's "suite frozen" message, none of its tool calls (38, 28, 21 and 55) names that stage's folder.
- Every gate runs on a fresh clone of the delivered commit, never in a producer's tree.
- The Examiner cannot edit product code and commits only under `verification/`.
- Faults are seeded after acceptance and compared with the shipped checks.

A second family on the Examiner seat is the first change we would make.

## 2. Stand it up yourself

### 2.1 Steps

`evidence/setup/` holds the three scripts we use and a README.

1. One Linux machine with git, Docker, Python 3.12+, your coding-agent harness and Band. Sign Band in once (`band init --device`) and set the five runtime defaults of appendix D.
2. Put the four mandates in a folder. Change only their first four lines to what your seats run.
3. `sh new-run.sh <root> ./mandates "<name>" <email>`: the kit with its venv, the isolated runner image, the kit made read-only, the result repository with one operator commit, one worktree and git identity per seat.
4. `MODEL=<id> TRANSPORT=<transport> sh seats.sh <root>`: creates or re-points the seats, sets the mandate as each seat's only standing instruction, switches approvals and contacts off.
5. Fill `dispatch.md` (workspace path, timeboxes, reply time) and send it once with `dispatch.py`. It creates the room with exactly the seats and posts the one message in a single request.
6. Hands off until the final report. Then download the full session as `room.json`, run `harness usage`, `harness check`, and the isolated `--all` run on a fresh clone.

The factory needs three things from a harness: tool use without an approval prompt, a shell with Docker, and Band's room messaging. The dispatch uses `flock` and `setsid`, so the seats need Linux or WSL2.

### Point it at another problem

The mandates describe how seats work. The task lives in two other places.

| What | Where it lives | What you change for another problem |
|---|---|---|
| Who owns what, how work is handed over, what blocks a revision, how evidence is reported | `mandates/*.md` | Nothing in the bodies. Only the four header lines (harness, model, effort, provider) |
| Paths, folder layout, order of work, timeboxes, reply time, margin, how the result is scored, the checker's commands | `dispatch.md` | All of it: this is the one message you write per problem |
| What to build | The specification files the dispatch names | Yours |

Three clauses in the mandates apply only when the task has the matching part: "where an objective is scored" (the round protocol), "for a user-facing surface the task asks for" (the page rules), and "every supplied simulator or workload" (the score table). A task with none of them leaves the ledger, the split, the handoffs, the gate and the fault seeding.

What this rests on, and no more: the kit's vocabulary scan passes on these files. An earlier version of the same four mandates built the kit's practice counter track, 4 of 4 stages, with a different dispatch. This version built Exposure. The page rules and the round protocol grew after runs A and B (section 4, "Three runs"); a reader should open `mandates/specialist.md` and judge whether they still read as rules for any product.

### 2.3 What the dispatch contains

The exact text is `evidence/dispatch.txt` (4,763 characters). Beyond paths and git and lock commands it sets:

- the folder layout, including one sample-data command in each RUN.md from stage 2 on;
- the order: one spec at a time, the complete task and spec pasted into every delegation, which kit files may be opened and which never;
- timeboxes of 60, 80, 120 and 150 minutes, a reply time of 15 minutes, and a margin of half on every written time limit;
- how the result is scored, taken from the participant guide (held quarters, stage weights, the share of checks that ships);
- that planner rounds run to two thirds of each timebox, that each close reports the score on two fresh quarters per profile, and that four faults are seeded per stage.

It names no design and no algorithm, and it quotes no spec.

### 2.4 Nobody can approve anything

Set once and read back one minute before the dispatch (`evidence/settings.md`): a permission ask is denied after 5 s, a question times out after 10 s, room owners cannot approve, and no seat may create agents, post as the owner or add people. Only the Lead may add an agent to the room. Appendix D has the full table.

## 3. How it catches bad work

### 3.1 Five layers

| Layer | Who | When | In run C |
|---|---|---|---|
| Obligation ledger with a proving check per row, audited | Lead, Examiner | First minutes of each stage | 80, 64, 28 and 33 spec clauses and 15 house rows per stage; each audit changed the ledger |
| Limits measured at full volume before delivery | Builder, Specialist | During the build | Found requests of 4.2 s and over 15 s against a 1 s limit (3.3) |
| Suite written from the spec before the code is opened | Examiner | Before the first delivery | Frozen at 07:45, 08:50, 10:06 and 12:18 UTC |
| Gate on a fresh clone of the exact commit | Examiner | At each close | 4 accepted; 2 blocked deliveries at stage 4 (3.4) |
| Seeded faults compared with the shipped checks | Examiner | After each acceptance | 16 of 16 against 4 of 16 |

### Seeded faults

After each ACCEPTED the Examiner copied the accepted stage folder four times, put one fault in each copy, and ran its own checks and the kit's shipped suites against every copy. The accepted trees were not changed. Source: the last section of each `verification/sN/gate-*.md`.

| Stage | Seeded fault | Examiner's checks | Shipped checks |
|---|---|---|---|
| 1 | Count an exposure as overdue on its fix-by day | caught | passed 8/8 |
| 1 | Shorten the longest allowed retry key from 200 to 199 characters | caught | passed 8/8 |
| 1 | Refuse a plan with zero slots | caught | passed 8/8 |
| 1 | Repeat the cursor's row at the top of the next page | caught | passed 8/8 |
| 2 | Drop zero padding when comparing `heron` releases | caught | **caught** (suite 2: 10/12) |
| 2 | Answer a yank with the spelling the request used | caught | passed |
| 2 | Treat the last day of a freeze as not frozen | caught | passed |
| 2 | Show 49 rows on the dashboard, not 50 | caught | passed |
| 3 | Accept eleven requirements, more than the list limit | caught | passed |
| 3 | Stop following requirements past the top-level package | caught | **caught** (suite 3: 4/6) |
| 3 | Leave the highest accepted day out of history | caught | passed |
| 3 | Leave the chosen day out of the dashboard's requests | caught | passed |
| 4 | Allow a late scan 13 days back, not 14 | caught | **caught** (suite 4: 5/6) |
| 4 | Move the knowledge cut-off to the start of the day | caught | **caught** (suite 4: 5/6) |
| 4 | Report the earliest covering acceptance, not the latest | caught | passed |
| 4 | Leave "known on" out of the dashboard's requests | caught | passed |
| | **Total** | **16 of 16** | **4 of 16** (0, 1, 1, 2 per stage) |

Read the two numbers differently. The Examiner chose the faults and wrote the checks, so 16 of 16 says its checks cover what it thought of. The 4 of 16 is the useful number: it is what the shipped 3 to 9% of the checks would have let through.

### 3.3 What review changed

Times are UTC on 18 Dec 2026. Ids are the first eight characters of the message id in `room.json`. The band's own list is in `records/final-report.md`.

| Stage, time | Who found it | What was found | What changed | Messages; commits |
|---|---|---|---|---|
| 1, 07:43:02 | Examiner, in the ledger audit | One house row lacked evidence items; three clauses needed a stated reading | The Lead amended the ledger 32 s later. The audits at stages 2 to 4 changed it too | `4ebe5293`, `62f50a02`; `248cd94` |
| 1, 07:46:58 | Specialist asks before registering a candidate | Do rules 3 and 4 of the spec allow an upgrade in a spare slot that closes nothing? | The Examiner answered in 11 s, the Lead recorded the reading in 30 s. The candidate won round 9 and shipped (6.2) | `ccea557b`, `8ec98f56`, `584ae66e`; `d433b59` |
| 1, 07:52:19 | Builder, own full-volume check | A summary read took 4.247 s with 50 requests in flight; the spec allows 1 s | Writers queued, writes grouped into one commit, risk totals kept in the transaction: 0.044 s, and 0.338 s for the slowest request of the check | `8b9cb517`, `7b43b1ef`, `14aef7ca`; `edcc1d0`, `5b790ad`, `e18021f` |
| 1, 07:55:46 | Specialist, on the Builder's adapter | Plan requests of 0.78 s at full volume: inside 1 s, outside the half margin | The Lead split the work between the two. Same planner, new adapter: 0.639 s to 0.367 s, replies byte-identical | `15a10ba5`, `a652754b`, `1efb7c09`; `c56073f`, `492943b` |
| 1, 08:22:54 | Builder, in the Specialist's files | Formatter and eight type-check findings in the pinned planner | A format-and-types-only child of the pin, with the same plans on 360 simulator days | `6db2b7a0`, `34c87175`; `c7aca9b` |
| 2, 09:20:26 | Builder, own full-volume check | A 9,000-upgrade plan took 0.652 s (margin) | Projection cut, a second serialization of the reply removed: 0.346 s, same digests | `f47f66d7`, `75db63ca`, `64ad5b26`; `fb3c149` |
| 2, 09:48:44 | Examiner, in its own probe | Its browser check could read rows of the previous filter | The probe now waits for the new rows; rerun on the same service. Product unchanged | `406ddb19`; `1750e79` |
| 3, 10:13:44 | Specialist, then Builder | Dependency plans of 0.60 s at full volume; the Specialist's first planner gave no answer in 15 s on the Builder's run | Exact dependency walks reused across equal deployments, projection cut: 0.46 s, then 0.37 s at the gate | `624630e5`, `dc888ab1`, `838e2360`, `b9407c21`; `bbc23ca`, `c48215c` |
| 3, 10:33:43 | Builder, in the Specialist's files | Type-check findings in the planner, again on the pin at 11:18:50 | Two annotations as a child of the pin; the compiled planner is the same apart from line numbers | `055eb478`, `cc095b2a`, `78937192`; `e71f43c` |
| 4, 12:50:33 | Examiner | V4.1, see 3.4 | Three changes by two seats | `77f63d8d`, `e87ad330`, `a3e0eeb2`; `52ce174`, `157db54`, `301106c` |

### 3.4 The one blocked verdict, told plainly

V4.1 is about our own rule, not the spec. The dispatch allows half of every written time limit, so 0.5 s where the spec says 1 s.

| Time | Seat | What happened | Id |
|---|---|---|---|
| 12:25:30 | Specialist | Its own full-volume check found plans of 0.58 s. Cause: one accepted risk stopped 299 equal deployments from sharing a cache. Fix committed at 12:27:52 | `13d04119` |
| 12:50:33 | Examiner | VERDICT BLOCKED on main-line delivery `716a525`: a plan request took 0.505 s on its carried stage-1 fixture | `77f63d8d` |
| 12:59:35, 13:03:17 | Examiner | A recheck in fresh containers passed (0.41 s). A further run of the same image timed out at 0.5 s. It kept V4.1 open | `eedc589f`, `545e24ad` |
| 13:16:47 | Examiner | VERDICT BLOCKED again on `fa871f5`: plans now pass, but 50 different late scans with the starting policy still time out at 0.5 s | `e87ad330` |
| 13:20:38, 13:33:11 | Builder | Two BLOCKER messages on its own trees: it reproduced the late-scan miss and fixed it, then reported one plan wave at 0.501 s. A clean recheck passed at 0.44 s and it delivered at 13:35:53 | `5ab675d9`, `dfc66654`, `d88bb71e` |
| 13:40:11 | Examiner | V4.1 cleared on `5c67f2e`: the independent run ended at 13:39:48 with a worst request of 0.43 s | `a3e0eeb2` |
| 14:47:19 | Examiner | VERDICT ACCEPTED on close candidate `73f2de2`: dense plans at most 0.274 s, late scans at most 0.276 s | `74a7faa8` |

What to make of it. The Examiner's probes stop waiting at 0.5 s, so for the requests that timed out the room records "over 0.5 s", not the exact time. The one value recorded at the first block is 0.505 s. Timings this close to the margin moved between runs of the same image. So nothing here shows a request over the spec's 1 s, and nothing rules one out for the requests that timed out. We count V4.1 as the factory enforcing its own margin: it took 49 minutes while the planner rounds went on, and it brought the same requests from about 0.5 s to under 0.3 s. We do not count it as a caught defect.

### Where to look in room.json

| Time (UTC) | Seat | Id | What it shows |
|---|---|---|---|
| 07:40:17 | person | `555c63c6` | The dispatch: the only message from a person |
| 07:40:45 | Lead | `9f2e4405` | ROLL CALL; three RECEIVED within 11 s (`24db5753`, `3814114e`, `eee141d2`) |
| 07:41:29 | Lead | `7e58070d` | HANDOFF 1 of 5 for stage 1: the work split, then the whole task and the whole spec. The handoff that carries everything |
| 07:41:53 | Specialist | `e88e42e3` | The objective model, 24 s after the handoff |
| 07:42:19 | Specialist | `bf586c3e` | Round 1 registered: two candidates and the pass rule, before any measurement. Result table at 07:44:51 (`4967290c`), with the loser diagnosed |
| 07:43:02 | Examiner | `4ebe5293` | Ledger audit; the Lead folds it in at 07:43:34 (`62f50a02`) |
| 07:45:35 | Examiner | `1e1eb032` | Suite frozen: "No product implementation was opened" |
| 07:46:58 | Specialist | `ccea557b` | A question to two seats before a candidate is registered; answers `8ec98f56`, `584ae66e` |
| 07:52:19 | Builder | `8b9cb517` | Its own load check finds the 4.247 s read |
| 07:55:46 | Specialist | `15a10ba5` | A finding sent to the Builder with the reproduction; the Lead splits the work 10 s later (`a652754b`) |
| 08:21:38 | Specialist | `c61ac0ed` | DELIVERY of the pinned planner to the Builder: a handoff between producers |
| 08:22:54 | Builder | `6db2b7a0` | The Builder's checks find faults in the Specialist's files; the fix comes back at 08:24:33 (`34c87175`) |
| 08:30:58 | Builder | `a979a4cd` | DELIVERY of the integrated main line to the Examiner |
| 08:43:01 | Examiner | `4e2a30cc` | VERDICT ACCEPTED after the gate on a fresh clone; STAGE CLOSED at 08:43:43 (`59e842d5`) |
| 08:44:03 | Examiner | `f7bf4203` | Seeded faults at stage 1: 4 of 4 against 0 of 4 |
| 10:16:28 | Builder | `dc888ab1` | The Specialist's first stage-3 planner gives no answer in 15 s on the Builder's full-volume run |
| 12:50:33 | Examiner | `77f63d8d` | VERDICT BLOCKED V4.1 (3.4) |
| 14:54:22 | Lead | `3c98e7c2` | The final report: the last message |

### 3.6 Who did the work

| Seat | Commits, merges excluded | Share | Where | Tool calls | Share | Text messages | Share |
|---|---:|---:|---|---:|---:|---:|---:|
| Lead | 19 | 16% | `records/` | 622 | 16% | 136 | 34% |
| Builder | 37 | 31% | `stage-N/` | 1,016 | 26% | 65 | 16% |
| Specialist | 30 | 25% | `stage-N/` | 1,766 | 45% | 154 | 39% |
| Examiner | 33 | 28% | `verification/` | 545 | 14% | 45 | 11% |
| All seats | 119 | | | 3,949 | | 400 | |

No seat has more than 31% of the commits. The Specialist made 45% of the tool calls: the planner rounds are the tool-heavy part. Of the Lead's 136 messages, 57 are the parts of eight handoffs that carry the task and the spec. Main has 54 merges on its first-parent line (Examiner 25, Lead 18, Builder 11); the Specialist's work reaches main only through the Builder.

Who mentions whom, in text messages (a message that mentions three seats counts once for each):

| From \ to | Lead | Builder | Specialist | Examiner |
|---|---:|---:|---:|---:|
| Lead | – | 81 | 103 | 77 |
| Builder | 60 | – | 55 | 22 |
| Specialist | 152 | 58 | – | 8 |
| Examiner | 45 | 16 | 11 | – |

All six pairs of seats mention each other both ways. No seat message mentions the person.

### 3.7 When each spec was first opened

| Spec | First tool call that names it | Stage before it closed | Folder before it last changed on main |
|---|---|---|---|
| `stage-2.md` | 08:43:54, Lead (`efbc23c2`) | 08:43:43 | 08:30:44 |
| `stage-3.md` | 09:57:14, Lead (`23f9e24b`) | 09:57:09 | 09:46:07 |
| `stage-4.md` | 12:08:33, Lead (`5e6d964c`) | 12:08:27 | 11:37:38 |

The simulator of each stage (`world_N`) was first named at 08:44:02, 09:57:20 and 12:09:22, also after the close before it. No tool call names a folder or an image of an earlier run; those folders were unreadable to the seat user.

## 4. What it cost

### 4.1 Time

| Stage | Opening HANDOFF | Planner pinned | Close candidate named | VERDICT ACCEPTED | STAGE CLOSED | Handoff to close | Timebox | Rounds |
|---|---|---|---|---|---|---:|---:|---:|
| 1 | 07:41:29 | 08:21:28 | 08:31:29 | 08:43:01 | 08:43:43 | 62:14 | 60 | 12 |
| 2 | 08:44:36 | 09:37:55 | 09:46:42 | 09:56:23 | 09:57:09 | 72:32 | 80 | 19 |
| 3 | 09:57:52 | 11:17:51 | 11:38:29 | 12:07:33 | 12:08:27 | 130:36 | 120 | 10 |
| 4 | 12:09:14 | 13:49:07 | 13:58:54 | 14:47:19 | 14:48:13 | 158:59 | 150 | 11 |

Whole run: 7 h 14 min from the dispatch (07:40:17) to the final report (14:54:22). The guide measures from the first to the last message a seat sent: in `room.json` that is a tool call at 07:40:35 and a tool result at 14:54:31, 7 h 13 min 56 s. By seat text messages it is 07:40:45 to 14:54:22, 7 h 13 min 37 s. Stages 1, 3 and 4 closed 2, 11 and 9 minutes past their timeboxes: the gate with largest-size quarters was still running, and the Lead let it finish inside one fix window. The four close gates took 12, 10, 29 and 48 minutes, 99 of the 434. Each next handoff followed its close within a minute.

### 4.2 Tokens and spend

From `usage.json`, four sessions, all `gpt-6.2-sol`, priced by the kit's table ($2, $2.50, $0.10 and $10 per million):

| | Tokens | Cost |
|---|---:|---:|
| Input | 6,270,553 | $12.54 |
| Cache write | 6,256,583 | $15.64 |
| Cache read | 921,440,391 | $92.14 |
| Output | 1,850,496 | $18.50 |
| **Total** | | **$138.83** |

The parts are rounded; the total is the unrounded sum. Two thirds of the spend is cache reads: every turn reads the session so far again, long handoffs included. Spend is measured per run, not per stage. The machine costs about $0.40 an hour.

### 4.3 Design choices and what they cost

| Choice | Why | What it cost in run C |
|---|---|---|
| Four seats; the Lead writes no code | A coordinator that also codes makes every handoff wait | 136 of 400 seat messages and 16% of the tool calls go to coordination |
| Two producers with separate files | Parallel work; code that traces to more than one seat | Every Specialist change reaches main through a Builder merge; findings cross between them at every stage (3.3) |
| Whole task and whole spec pasted into every handoff | No seat works from a pointer or from memory | 57 handoff parts; the Lead's messages total 327,000 characters |
| Ledger with house rows, audited by the Examiner | Only 3 to 9% of the checks ship, so the spec is the target; in run A a requirement that lived only in mandate prose was never built | 205 spec clauses and 60 house rows over four stages; each ledger was on main within a minute and a half of its handoff |
| Planner rounds until a pin time at two thirds of the timebox | In run A the planner stopped improving after stage 1; in run B a stop rule ended the rounds after three or four | 52 rounds, against 13 in run B; 45% of all tool calls on one seat |
| Score against the starting policy at every close, on seeds drawn after the pin | In run A nobody measured it | 27 paired quarters (3, 3, 9, 12) inside the gates |
| Every gate on a fresh clone in isolated mode | What passes must pass for the judges, not in a producer's tree | 99 minutes of gates; three stages closed past their timebox |
| Half margin on written time limits | Headroom for slower hardware | Timing work at every stage; V4.1 at stage 4 |
| Four seeded faults per stage, after acceptance | Measures what the shipped checks miss | One to three minutes per stage |
| One model family | Credits | Shared blind spots (6.2) |

### Three runs and what each change bought

Same model, harness and machine. Only the mandates and the dispatch changed. Runs A and B are development runs: each had its own room and repository, and their folders were unreadable to the seats of the next run.

| | Run A | Run B | Run C (submitted) |
|---|---|---|---|
| Mandates, date | v8, 15 Dec | v9, 16 Dec | v10, 18 Dec |
| Timeboxes, minutes | see branch `run-a` | 60, 80, 100, 120 | 60, 80, 120, 150 |
| Delivery time | 2 h 50 min | 6 h 26 min | 7 h 14 min |
| Model spend | $46.86 | $101.79 | $138.83 |
| Planner rounds per stage | experiments at stage 1 only | 3, 3, 4, 3 | 12, 19, 10, 11 |
| Estimated score, the same 37 quarters | 39.9 / 52.0 / 17.5 / 17.7 | 46.4 / 58.5 / 67.7 / 62.6 | 50.0 / 60.3 / 67.7 / 63.6 |
| Weighted (stage N counts N of 10) | 26.7 | 61.7 | 62.8 |
| Estimated score, 36 other quarters | not measured | 53.7 / 66.8 / 72.4 / 67.4 | 56.1 / 67.8 / 73.2 / 67.3 |
| Seeded faults: band's checks, shipped checks | 16 of 16, 7 of 16 | 8 of 8, 2 of 8 | 16 of 16, 4 of 16 |
| Blocked verdicts | 0 | 2 | 1, blocked twice |
| Sample data | none | two steps | one command |
| The two defects of 6.2 | not checked | absent | present |

| What went wrong in the earlier run | What the mandates or the dispatch say now |
|---|---|
| A: after stage 1 the planner was only adapted, and no gate compared it with the starting policy | v9: an objective model, experiments registered before they are measured, the score in every close record |
| A: a sample-data path was mandate prose and nobody built it | v9: requirements of the task itself are ledger rows, gated like spec rows |
| B: the stop rule ("two rounds in a row under 2 points") ended the rounds after three or four | v10: rounds run to the pin time; the Lead says "pin" only after it |
| B: one candidate per round; an idea that lost on its first try was dropped without a look at why | v10: two to four single-change candidates per round on the same quarters; the remaining loss split by cause before each round; a loser is diagnosed and may be registered once more |
| B: the page was blank before opening, its figures were not explained, a refresh emptied it, the token was in clear text, later-stage fields were missing | v10: a list of what a first-time reader needs, built by the Specialist and checked by the Examiner |
| B: sample data needed two commands and a copied file | v10: one command that prints how to open every state, credentials included |
| B: the Lead set the fault budget and two faults per stage were seeded | v10 dispatch: four per stage |
| B: methods the service does not serve got the server library's HTML page | v10: the Examiner's battery covers every method and path not served |

What it bought. A to B: 3 h 36 min and $55 more moved stages 3 and 4 from 17.5 and 17.7 to 67.7 and 62.6. B to C: 48 minutes and $37 more bought 3.6 and 1.8 points at stages 1 and 2, nothing at stage 3 and one point at stage 4 on the 37 quarters (2.4, 1.0, 0.8 and -0.1 on the other 36), about one weighted point in all (1.1 and 0.6), and a page and sample data that run B did not have. Run C is not better on every count: both defects of 6.2 are in C and not in B. Run B has other limits, listed in its own FACTORY.md. We submit C for its page and its slightly higher estimate, and we list its defects. These are observed runs with several changes at once, not controlled experiments.

## 5. The score

### Every score in one table

A quarter's score is the kit's `held.quarter_score`: 100 x (starting-policy loss - loss) / starting-policy loss. Every row below plays the kit's simulator over HTTP against a stage folder in Docker, and plays the same quarter against the same image started with `EXPOSURE_POLICY=baseline` (run A has no such switch; there the starting policy was selected in the start command). No other score figure appears in README.md or in this file.

| Set | Who measured | Seeds | Quarters, stages 1 to 4 | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Weighted |
|---|---|---|---|---:|---:|---:|---:|---:|
| 1 | Operator, run C | 1216001 to 1216003, every profile; at stage 4 also 1, 101, 102, 104, 204, 304, 404 (`raw/run-c-score.jsonl`, `raw/run-c-xcheck.jsonl`) | 3, 3, 9, 22 (37) | 50.0 | 60.3 | 67.7 | 63.6 | 62.8 |
| 2 | Operator, run C | 1218001 to 1218004, every profile (`raw/run-c-fresh.jsonl`) | 4, 4, 12, 16 (36) | 56.1 | 67.8 | 73.2 | 67.3 | 68.0 |
| 3 | Examiner at each close, default size | drawn after each pin; listed in `records/stage-N-close.md` | 2, 2, 6, 8 (18) | 49.5 | 67.05 | 71.72 | 68.10 | 67.1 |
| 4 | Examiner at each close, largest size | as above | 1, 1, 3, 4 (9) | 62.1 | 63.4 | 78.70 | 75.65 | 72.8 |
| 5 | Operator, run B, set 1's quarters | as set 1 (branch `run-b`, `evidence/measure/`) | 37 | 46.4 | 58.5 | 67.7 | 62.6 | 61.7 |
| 6 | Operator, run B, set 2's quarters | as set 2 (`raw/run-b-fresh.jsonl`) | 36 | 53.7 | 66.8 | 72.4 | 67.4 | 67.4 |
| 7 | Operator, run A, set 1's quarters | as set 1 (branch `run-b`, `evidence/measure/`) | 37 | 39.9 | 52.0 | 17.5 | 17.7 | 26.7 |

We quote set 1 first: it is the lowest row for run C. File names are under `evidence/measure/`; the tables per stage and profile are in `evidence/measure/results-run-c.md`. Ranges for sets 1 and 2 are in README.md. The seeds of sets 1 and 2 appear nowhere in the room, except that the seven small seeds of set 1 could not be searched for. In sets 1 and 2 run C's loss is lower than the starting policy's on 73 of 73 quarters; in the Examiner's sets on 27 of 27.

What these numbers are not: the judges play held quarters we have not seen, cap each stage at a full mark we do not know, and scale it by the share of hidden checks passed.

### 5.2 Volume, latency and machine speed

- **Quarters played by the operator against run C's four folders:** 527, one JSON line each in `evidence/measure/raw/`. 72 on the fresh seeds (set 2 with its starting-policy pairs), 58 on the fixed seeds (27 pairs of set 1 and four largest-size quarters), 20 cross-check quarters (the other ten pairs of set 1), 357 on further seeds and 20 largest-size latency quarters. By stage: 80, 91, 159 and 197. 454 used the shipped planner, 73 the starting policy. 5,208,112 requests. Every audit passed. No request took more than 0.5 s; the slowest took 0.28 s.
- **What is not scored:** the 357 further quarters and the 24 largest-size ones used the shipped planner only. They were played to look for a failed audit or a late answer.
- **Disk:** the scored quarters (sets 1 and 2) were played with the service's data folder in memory, so that a shared cloud disk could not stall a request. The latency runs used a real disk.
- **Largest size (180 days, 300 deployments, seed 1216011), alone on a real disk:** slowest request at stage 4 0.13 to 0.19 s with 2 CPUs, 0.21 to 0.28 s with 1 CPU and 0.13 to 0.25 s with half a CPU. Stage 3: 0.17 to 0.20 s with 2 CPUs, 0.15 to 0.24 s with half. Stages 1 and 2 with half a CPU: 0.17 and 0.24 s. The seven quarters played at more than one CPU cap gave the same loss at every cap, and the four played on two machines gave the same loss on both.
- **The band's own gate, 180,000 open exposures and 50 requests in flight, final stage-4 tree:** plans at most 0.274 s, 50 different late scans at most 0.276 s, history pages at most 0.249 s.
- **Why the plans do not depend on the machine:** no planner file reads the clock, at any stage. It has no time cut-off; on one kind of input it also has no step limit (6.2).

## 6. What failed and what we do not claim

### 6.1 What we tried that failed

| What we tried | What happened | What we changed, or would |
|---|---|---|
| Mandates v8, run A | Fast and cheap, every gate first time, but a planner at 17 of 100 on stages 3 and 4 and no sample data | v9 (section 4, "Three runs") |
| Mandates v9, run B | The planner reached 68 and 63 at stages 3 and 4; the rounds stopped early and the page was bare | v10 (section 4, "Three runs") |
| v10: four times as many rounds | 52 rounds. At stage 4, 11 rounds over 636 screened quarters ended level with run B on fresh quarters (67.3 against 67.4) | Not changed in this run. Our reading: more rounds of the same kind do not help at stage 4; the objective model would have to change |
| v10: "bound the search by counts, never by the clock" | The clock rule held. The count bound did not: the stage-3 search shipped without a step limit, and no check built the input that shows it | Next: the Examiner's battery names a worst-case input for every search |
| The gate inside the timebox | Stages 1, 3 and 4 closed 2, 11 and 9 minutes late while a gate was running | Next: the dispatch reserves the gate's time |
| Half margin on time limits | 49 minutes of V4.1 on requests inside the spec's limit | Kept: the same work took the slowest requests from 0.5 s to under 0.3 s |
| Band's private task tools for the seats | They did not attach at start; the seats said so in the room and kept their task lists in scratch files | None needed |
| Codex's own Linux sandbox on the machine | Did not start | Full access on a disposable machine |
| A second model family for the Examiner | Not covered by our credits | Same family; independence by process (section 1) |
| Desktop sessions for Band | A second session for the seat user closed at once | Band runs headless |
| Model bake-off before the first run | One candidate model failed the simulator's audit within three days of a quarter; one harness produced a service that hung under the simulator | Codex with `gpt-6.2-sol` on every seat (`evidence/bakeoff.md`) |

### 6.2 Known limits of what was delivered

Found by three spec audits of the closed stage folders, made outside the band: about 210 clauses, several hundred API probes, 5 million version pairs, some 4,000 small simulated quarters, 29 full ones at stages 3 and 4, and more than 450,000 fuzzed plans. The last audit (stage 4: 40,000 fuzzed plans for each policy and 400 random and chaos quarters) found no further deviation. Not fixed: the code is as the band delivered it. Limits 1 and 2 can be reproduced from `evidence/audit/`.

| # | Limit | Stages | Who could meet it |
|---|---|---|---|
| 1 | **Version order.** In the `crane` ecosystem a version part made only of zeros and followed by `~` sorts wrongly: `0~rc1` is placed after `0`, `1.0-0~1` after `1.0`, and an advisory range from `0~rc1` to `0` is refused. The spec's own example (`1.0~rc1-1` before `1.0-1`) is right | 2, 3, 4 | A hidden ordering check that pairs an all-zero part with `~`. The simulator never makes such versions |
| 2 | **A slow plan.** The search for a set of upgrades that satisfies requirements has no step limit. On a chain that cannot be satisfied, with three alternative versions per package, a plan took 1.5 to 2 s at 10 packages; with two alternatives 0.4 s at 12 packages and 4.5 s at 16 (measured on a desktop PC). A plain chain of 40 packages took 0.2 s. The answer itself is right (an empty plan) | 3, 4 | A hidden check that builds such a chain. No simulator quarter does |
| 3 | **Upgrades that close nothing.** With spare slots the planner adds legal upgrades to versions outside every known advisory range. The band asked, answered and recorded the reading in the room (3.3, second row) and in `records/stage-1-ledger.md` | all | A check that expects a plan to hold only closing upgrades |
| 4 | **Dashboard: no way past row 50.** The page shows the first 50 rows the spec asks for and says "Showing 50 of 240". It has no search, paging or second view | 2, 3, 4 | A reader with more than 50 open rows |
| 5 | **Dashboard: first look.** Rows are in id order, so urgent rows are not first. At 1440 x 900 the first row is below the first screen. A past day is marked only by two grey lines. The sample fleet repeats the same four rows for each of 60 deployments and cannot show the empty state | 2, 3, 4 | A judge who opens the page |
| 6 | **A disk sync on every write.** Each accepted write waits for the disk before the reply. Alone on a real disk this is well inside the limit (section 5.2). On a busy shared disk an earlier run of ours with the same setting had requests stall past 1 s. Run C was not tested there | all | A host that shares one disk between services |
| 7 | **History reads under load.** One audit saw up to 0.95 s for 50 history reads at once, late in a largest-size quarter. Seen once; the band's gate measured 0.249 s on its fixture | 3, 4 | The concurrency checks, if they read history at that volume |
| 8 | **Two timings nobody explained.** At stage 2 advisory publication took 1.112 s and 0.930 s in one Builder run, and about 0.3 s in three reruns and at the gate (`64ad5b26`). The closed stage-2 folder later measured 0.556 s for a 9,000-upgrade plan with the starting policy: inside 1 s, over our margin | 2 | Unknown |
| 9 | **Browser tests are skipped inside the image.** Of 61 packaged tests, 55 run and pass in the container and 6 need Chromium; all 61 pass on a host that has it | 2, 3, 4 | A developer who runs RUN.md's test command and expects the page to be covered |

### 6.3 Four things a careful judge may question

1. **Three full runs.** Runs A and B were made while we developed the factory, as the guide allows. Run C had a fresh room and a fresh result repository. The earlier runs' folders were made unreadable to the seat user before the dispatch, and no tool call in the room names one. What we learned went into the mandates and the dispatch before the run, never into the room.
2. **The mandates grew between runs.** The Specialist's page rules and round protocol are longer in v10 than in v8 (section 4, "Three runs"). They are written as rules for any page and any scored objective, and the kit's scan finds no task vocabulary in them. They were written by an operator who had seen two Exposure runs. We claim that they are process rules; we do not claim they would have been written the same way without those runs.
3. **What the dispatch says beyond paths** is listed in 2.3. One line deserves a look: it asks for a sample-data command "from stage 2" that prints how to open "the page". That a page arrives at stage 2 is in the guide's public stage table. The band did not act on it at stage 1: ledger row H1.02 reads "Future-stage requirement".
4. **One rule of the dispatch was broken once.** At 09:40:00 the Builder searched the kit's `harness/__main__.py` and its README for a flag name (tool call `f8a7e954`). The dispatch forbids opening that README. The search matched nothing and returned exit code 1 with no output. The other five mentions of forbidden files in tool calls are the Lead quoting the rule in its handoffs.

### 6.4 What the operator did outside the room

- **Before the dispatch:** made a new workspace and result repository with one commit (mandates, licence, one-line README and FACTORY placeholders, 07:13:47 UTC); pointed the four seat identities of the earlier runs at the new workspace; read back the settings; made the earlier runs' folders unreadable to the seat user.
- **During the run:** read the room, read-only. Played simulator quarters against copies of closed stage folders on a second machine while later stages were still being built (stages 1 to 3). The spec audits worked on closed folders in the same way. Sent nothing to the room. The Band API export of the room shows each seat's runtime starting once, at 07:40, and no approval or question event; these runtime events are not part of the console download.
- **After the final report:** downloaded the room, ran `harness usage`, finished the measurements of section 5 and the audits, wrote README.md, FACTORY.md and `evidence/`. No file under `stage-N/`, `verification/`, `records/` or `mandates/` was touched.

The copies of closed folders were made with `git archive` of the accepted commit, which only reads the result repository. The one other command the operator ran in the workspace's neighbourhood during the run was `harness usage` at 12:15 UTC, to watch the spend; it reads the harness's own logs and wrote its output outside the workspace. The operator wrote nothing under the seats' workspace between the dispatch and the final report.

### 6.5 What we do not claim

- A result on the hidden checks. The shipped checks are 3%, 9%, 8% and 6% of the four suites; we pass those.
- A judged Exposure score. Section 5 is an estimate on public simulator quarters.
- That no defect remains. The audits covered about 210 clauses and found two; they were not proofs.
- Review across model families.
- Mandates proven on many problems: the kit's practice counter (an earlier version) and Exposure.
- That 16 of 16 seeded faults means the Examiner's checks catch everything (see the note under the fault table).

## Appendix A: hashes

| What | Value |
|---|---|
| `room.json`, SHA-256 | `9771cdc207bd909f1b4b6fd65bbdf1ce07a4cee5918270bfcfb70056db69cab1` |
| `room.json`, messages | 8,299: 1 text from a person, 400 texts from seats, 3,949 tool calls, 3,949 tool results |
| The dispatch as sent, SHA-256 | `3feeec3d27053af9c85c339ab65ab30526fcbd1ed94ee9d7ea123482e206ae35` |
| The band's final main | `58868f375e6c14583cb290f483ee03efd118ea8e` |
| The operator's commit before the dispatch | `c10c15e2f16b7ae5cbc054826daac3e9efdd635e` |
| `mandates/lead.md`, SHA-256 | `25d2855bca6d6857fc2b2dd7123be1ecf29344e69bc3c94d79c4de09af413e86` |
| `mandates/builder.md`, SHA-256 (unchanged since run B) | `9d17c774f07731c5c8da5e7e99f5f0ab18cf243d59d351cd291d684b760ead29` |
| `mandates/specialist.md`, SHA-256 | `a99ab665dd3eb0afab9b98a55c9b8ed020b29961ea82279351d7ad7844f5722d` |
| `mandates/examiner.md`, SHA-256 | `63c74cbee55bdd5415a6d99f3a46ed1b6a5416e756976d36521d5d08fe095386` |

| Stage | Accepted commit | Stage folder, git tree id |
|---|---|---|
| 1 | `83e514fd5173852a58880ae561ee2f47feac4285` | `c24a705181879127c734bb65a1bf25f97e51982f` |
| 2 | `afb5aeb78fd4c9375cf5d796fb3f0e89c4e23036` | `d30d525d8cb2ec07390e1123067038b71590800e` |
| 3 | `4a9025a06de47c5f092b572c43da5015414e7576` | `3346d37b788bc49563777c4fd57fb7e9533e443b` |
| 4 | `73f2de2a76a1f020d90a6bb0a92ce119e64ebbd9` | `4cb7b4c5f0df2018c9f0808a1ac803876b4c1899` |

The tree ids are what `git rev-parse HEAD:stage-N` prints on this branch.

## Appendix B: machine and versions

| Item | Value |
|---|---|
| Machine | One cloud VM, Ubuntu 24.04, 8 vCPU, 32 GiB, 128 GiB SSD; the same machine as runs A and B |
| Band | 0.6.3, headless: the daemon runs as a user service, seats are created and set with the `band` CLI, no desktop session is used during a run |
| Codex CLI | 0.177.4, transport `codex-app-server`, approval policy never, full tool access (Docker and the harness need the network and the socket; the machine is disposable) |
| Docker, Python | 29.10 and 3.12.3, as read on this machine on 16 Dec |
| Kit | The kickoff kit at commit `eaa253c`, read-only for the seats |
| Git | One worktree and identity per seat; main changes only by `merge --no-ff` under a lock; heavy checks run one at a time under a second lock, planner rounds under a third |

## Appendix C: model access

The model is an Azure OpenAI deployment named exactly `gpt-6.2-sol`, so that `usage.json` prices it. A small local gateway on the loopback interface forwards each request and adds a short-lived token from the machine's managed identity. Key authentication is disabled on the model resource, so no model key exists that could leak into `room.json`, the repository or a log. The seat user and every container are blocked from the identity endpoint, so no seat can obtain a token itself.

Checked again on 18 Dec, after the run: key authentication is disabled on the model resource. The seat user's Codex home holds no AGENTS.md, no prompts folder and no skill of ours (only the system skill folder the CLI installs for itself); its memory store has not been written since the CLI was installed on 15 Dec, and history persistence is switched off in its configuration.

## Appendix D: Band settings

Read back at 07:39 UTC on 18 Dec, one minute before the dispatch (`evidence/settings.md`).

| Setting | Value | Why |
|---|---|---|
| Human approval wait | 5 s, then denied | No permission ask can wait for a person |
| Question timeout | 10 s | A stray question cannot hang a seat |
| Room owners can approve permission asks | off | Nobody can click Allow during the run |
| Stop idle agents after | 14,400 s | Seats end turns to wait for replies; an idle stop would need a resume |
| Room activity feed | tool calls | The work is visible in the room |
| Seat grants | create agents, change runtimes, teams, create or rename chats, post as owner, add people, folders, integrations, routines: off for all four. Add agents to a room: Lead only | No seat can widen the roster or speak for the person |
| Standing instructions | the seat's `mandates/<seat>.md` and nothing else | What ran is what is in `mandates/` |

## Appendix E: every full run

| Run | Track | Mandates | Result | Time | Spend | Submitted |
|---|---|---|---|---|---|---|
| toy | the kit's practice counter | v7 | 4 of 4 stages | 1 h 05 | $17.58 | no |
| P1 | exposure | v7 | 4 of 4 stages claim on the shipped checks | 5 h 40 | $75.85 | no |
| A (branch `run-a`) | exposure | v8 | 4 of 4; every gate first time | 2 h 50 | $46.86 | no |
| B (branch `run-b`) | exposure | v9 | 4 of 4; two blocked verdicts fixed | 6 h 26 | $101.79 | no |
| **C (this branch)** | exposure | v10 | 4 of 4; one verdict blocked twice, cleared | 7 h 14 | $138.83 | **yes** |

Model spend for the five runs at the kit's prices: $380.91.

## Appendix F: evidence index

| Claim | Where | Check |
|---|---|---|
| The room, as downloaded | `room.json` | `sha256sum room.json` against appendix A |
| Tokens per model | `usage.json` | section 4.2 adds up to $138.83 |
| One human message; approvals off | `room.json`; `evidence/settings.md` | README, "Check it yourself", first row |
| Stage-close records, ledgers, planner rounds, final report | `records/` | start with `records/final-report.md` |
| Acceptance suites, gate records, fault comparisons, the V4.1 records | `verification/` | `verification/s4/integration-716a52.md`, `projection-fa871f.md`, `correction-5c67f2.md` |
| The dispatch as sent and its template | `evidence/dispatch.txt`, `dispatch.md` | `sha256sum evidence/dispatch.txt` against appendix A |
| Setup scripts | `evidence/setup/` | section 2.1 |
| The operator's tables: score per stage on two seed sets, run B on the same fresh seeds, latency at three CPU caps | `evidence/measure/results-run-c.md` | section 5 |
| One JSON line per quarter played, 527 for run C | `evidence/measure/raw/run-c-fresh.jsonl`, `run-c-score.jsonl`, `run-c-xcheck.jsonl`, `run-c-more-seeds.jsonl`, `run-c-latency.jsonl`; run B on the fresh seeds: `run-b-fresh.jsonl` | `python evidence/measure/fresh_summary.py C evidence/measure/raw/run-c-fresh.jsonl` prints the row of set 2 |
| The queues and scripts, and how to repeat one quarter | `evidence/measure/` (`fresh.json`, `score.json`, `xcheck.json`, `latency.json`, `drive.py`, `measure.py`) | `evidence/measure/README.md` |
| The two defects of 6.2, reproduced | `evidence/audit/` | |
| Dashboard screenshots: desktop, tablet and phone; before opening, wrong token, fleet, filter, two history views, dark, loading, failed refresh | `evidence/screens/` | README, "See the dashboard with data" |
| Model bake-off | `evidence/bakeoff.md` | |
| Runs A and B, complete | branches `run-a`, `run-b` | their own README and FACTORY |

## Appendix G: reuse and licences

Band, Codex and the event's harness ran the seats and the checks. The harness is used in place and is not copied into this repository. The four services import only the Python standard library; their base image is pinned by digest. MIT, see LICENSE.
