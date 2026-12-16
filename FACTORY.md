# FACTORY.md: a four-seat Exposure factory in Band Desktop

**In one line:** 4 of 4 Exposure stages, every folder claiming its stage on the shipped checks in isolated mode on a fresh clone · planner scores of **46 / 59 / 68 / 63** for stages 1 to 4 against the spec's starting policy on 37 fresh simulator quarters, none broken · delivery **6 h 26 min** from the one dispatch to the final report · **$101.79** model spend at list price · two blocked verdicts, both fixed inside their window.

Judged run: room `exposure-b`, dispatched 2026-12-16 11:14:49 UTC, final report 17:41:58 UTC, the band's final main `47a76d5b0ba8df820bf2bea029ffd85f38e923a3`; the operator's commits add only README, FACTORY, room.json, usage.json, dispatch.md and evidence/. This is our second full Exposure run. The first (run A, a day earlier, mandates v8) was faster and cheaper and is kept on branch `run-a`; section 4 says why we ran again and section 9 lists every run.

## 0. Four short answers

1. **The crew.** Four Codex seats on `gpt-6.2-sol`, effort high, served by Azure OpenAI.

   | Seat | The one job it owns |
   |---|---|
   | Lead | Coordination: obligation ledger with house rows, work split, rulings, when objective rounds end, stage close, final report. Writes no product code |
   | Builder | The core: state, interfaces, persistence, concurrency, versions carried in; packaging; integration of the main line |
   | Specialist | Separable components: the user-facing surface with its sample data, parsers, and the objective-driven logic (the planner), improved in registered rounds |
   | Examiner | Independent verification: acceptance suite written before reading the code, failure-mode battery, simulator gate with a score table, fault seeding; the ACCEPTED or BLOCKED verdict |

2. **Who talks to whom.** The Lead mentions every seat (roll call once, one opening HANDOFF per stage, the close-gate HANDOFF, rulings, STAGE CLOSED). The Specialist posts each round's table to the Lead and delivers components to the Builder. The Builder delivers the integrated main line to the Examiner and the Lead, and posts what its checks find in the Specialist's component straight to the Specialist. The Examiner sends each VERDICT to the producer and the Lead. Nobody mentions the person after the dispatch.

3. **One typical flow.** Person dispatches → @Lead ROLL CALL, every seat RECEIVED → one HANDOFF (work split, the whole task, the whole current spec verbatim with SHA-256) → the Lead commits the ledger, the Examiner audits it and commits its suite before reading any code → @Specialist posts an objective model, then registers, measures and posts planner rounds until the stop rule → @Lead tells it to pin → @Specialist DELIVERY to @Builder → @Builder integrates, DELIVERY rev → @Lead names the close candidate → @Examiner gates it on a fresh clone and posts VERDICT → on BLOCKED the producer fixes inside one window and redelivers → VERDICT ACCEPTED → @Lead STAGE CLOSED rev → next stage → final report.

4. **What breaks without the room.** No work item reaches a producer with the spec attached, no round is registered before it is measured, no finding by one seat reaches the seat that must fix it, and no stage closes: the room is where the Builder's check became the Specialist's fix at stage 1, and where two blocked verdicts stopped a revision until it was corrected (section 6).

## 1. Seats and setup

### 1.1 Roster

| Display name | Mandate | Commits to | SHA-256 of mandate |
|---|---|---|---|
| Lead | mandates/lead.md | records/ | 758c09ce5c4a28381fc670dfff837cf5d7088bf3fd57b8df901cd003e02aa0d1 |
| Builder | mandates/builder.md | stage-N/ core; integrates and merges | 9d17c774f07731c5c8da5e7e99f5f0ab18cf243d59d351cd291d684b760ead29 |
| Specialist | mandates/specialist.md | stage-N/ components, merged by the Builder | 6967061d9f0813350f90a9eba6019bae8fb57ecf95cebf6f66e0942ab6dff3ea |
| Examiner | mandates/examiner.md | verification/ | 2977132ff8ceb4592027933148334a60bf22c68161debacf85bf4a95fa59c642 |

All four seats run the same model family. We planned a Claude Examiner for correlated-blind-spot reasons and dropped it because our Azure credits do not cover Claude; the Examiner's independence comes instead from writing its suite before it reads the code, running every check on a fresh clone, and seeding faults.

### 1.2 Machine and versions

| Item | Value |
|---|---|
| Host | Azure VM, Ubuntu 24.04, 8 vCPU, 32 GiB (Standard_D8s_v7), 128 GiB SSD, westus3 |
| Band | 0.6.3 (`.deb`), **headless**: the daemon runs as a systemd user service; seats are created and configured with the `band` CLI; no desktop session is used during a run |
| Codex CLI | 0.177.4 |
| Docker | 29.10; the isolated runner image built once before the run |
| Python / harness | 3.12.3; kickoff kit at 4c87496, checkout made read-only after its venv and browser were installed |

### 1.3 Model access, with no key anywhere

- Azure OpenAI deployment named exactly `gpt-6.2-sol` (so `usage.json` prices it), Global Standard, Responses API.
- A 140-line local gateway on `127.0.0.1` forwards each request and adds an Entra token from the VM's managed identity. **Key authentication is disabled on the Azure resource**, so no model key exists to leak into `room.json`, the repository or a log.
- The seat user and every container are firewalled off the metadata endpoint, so no seat can mint a token itself. Codex gets a placeholder value for its key variable.
- Codex `stream_idle_timeout_ms` 180000 (a stalled stream once cost ten minutes in rehearsal).

### 1.4 Band unattended profile

Set once; read back just before the dispatch (evidence/settings.md).

| Setting | Value | Why |
|---|---|---|
| Human approval wait | 5 s, then denied | No permission ask can wait for a person |
| Question timeout | 10 s | A stray question cannot hang a seat |
| Room owners can approve permission asks | Off | Nobody can click Allow during the run |
| Stop idle agents after | 14400 s | Seats end turns to await replies; an idle stop would force a resume |
| Room activity feed | Tool calls | Evidence of the work in the room |
| Codex approval policy / tool access | never / full access | Docker and the harness need the network and the socket; the VM is disposable |
| Seat grants (`band agent access set`) | create agents, change runtimes, teams, create or rename chats, post as owner, add people, folders, integrations, routines: **off** for all; add agents to a room: Lead only | No seat can widen the roster or speak for the person |
| Automatic contacts | registry, organization and public directory off | Only the four seats are in the room |
| Instructions | the run's `mandates/<seat>.md` file; no additional instructions, skills or presets | What ran is byte-identical to `mandates/` |

### 1.5 Repository, git and locks

The operator's one commit holds the mandates, the licence and one-line README and FACTORY placeholders. Each seat works in its own worktree with its own git identity; the machine has no global identity (`user.useConfigOnly`), so a commit in the wrong place fails. Main changes only by `merge --no-ff` under a merge lock. Heavy checks (builds, harness runs, timings) run one at a time under a second lock, detached, with a log and a status file; planner rounds have a third lock of their own so they never wait behind a build.

Before the dispatch the folders of every earlier run on the machine were made unreadable to the seat user (owner root, mode 700), so no seat could open an earlier solution. The room confirms it: no tool call touches an earlier run's folder or runs one of its images.

### 1.6 Stand it up yourself

`evidence/setup/` holds the three scripts we use and a README: `new-run.sh` (workspace, kit, runner image, result repository, one worktree and identity per seat), `seats.sh` (create or re-point the seats; transport, model and effort are parameters) and `dispatch.py` (room, participants and the one message in a single request). In short:

1. A Linux machine with Docker, Python 3.12+, your harness and Band; sign Band in once (`band init --device`) and set the runtime defaults of 1.4.
2. Change the first lines of each mandate to what your seats run, then `sh new-run.sh <root> ./mandates "<name>" <email>`.
3. `MODEL=<id> TRANSPORT=<transport> sh seats.sh <root>`.
4. Fill `dispatch.md` (workspace path, timeboxes, reply time) and send it once with `dispatch.py`.
5. After the final report: download the full session as `room.json`, run `harness usage`, `harness check`, and the isolated `--all` run on a fresh clone.

Authorship: product code comes from the Builder and the Specialist; the Builder's stage-opening commits copy a closed stage folder forward unchanged; the Examiner writes `verification/`, the Lead `records/`.

Checkout permissions: build from a normal readable checkout (umask 022).

## 2. Design choices and what they cost

| Choice | Why | What it cost |
|---|---|---|
| Four seats; the Lead writes no code | A coordinator that also codes serializes every handoff | The Lead posted 65 of 213 text messages; 51 first-parent merges into main (Examiner 22, Lead 20, Builder 9) |
| Two producers with disjoint ownership | Parallel work; code traces to more than one seat | Non-merge commits: Builder 32, Examiner 28, Lead 20, Specialist 16 |
| Obligation ledger with IDs, plus **house rows** for what the task and the mandates ask of every deliverable (run instructions, sample data, selectable starting policy, committed tests, score report); acceptance suite committed before the implementation is read | Only 3–9% of the checks ship; the spec is the target. In run A the sample-data path was mandate prose and nobody built it | Examiner time; 128, 92, 41 and 49 new spec rows and 14, 12, 12 and 14 house rows for stages 1 to 4 |
| **Objective rounds**: the Specialist writes an objective model, then registers one candidate per round, measures it with the task's own scorer against the starting policy and the current winner on quarters it was not developed on, and posts the table; rounds stop at the pin time or after two rounds in a row gain under 2 points | Run A's band stopped experimenting after stage 1 and scored about 17 of 100 at stages 3 and 4 (section 4) | 13 rounds over the four stages; stage 3 and 4 rounds took about ten minutes each |
| Score table in every gate, close record and the final report; no profile may score below the starting policy | In run A nobody measured the score after stage 1 | Paired simulator plays at each close: 6, 6, 18 and 24 quarters |
| Planner work bounded by counts, never by the clock | The same plan on a slow machine as on a fast one | Nothing measurable; see section 6 for the check |
| Every gate on a fresh clone, in isolated mode | What passes must pass for the judges, not in a producer's tree | One build per upgrade source |
| Margin on written time limits: half | Headroom for slower hardware | Stage 4 was blocked for a 0.52 s plan request; the fix and the full re-gate added about an hour |
| Headless Band, managed-identity gateway | No desktop to babysit; no key to leak | One day of setup |

## 3. Standing-instruction inventory

| Seat | Source | Content | SHA-256 |
|---|---|---|---|
| Lead, Builder, Specialist, Examiner | Instructions file | mandates/<seat>.md | as in 1.1 |
| all | Additional instructions, skills, presets, saved memory | none | — |
| Codex home | AGENTS.md, prompts, skills, memories | none (the memory store is untouched since installation) | — |
| operator | The dispatch | dispatch.md (template), evidence/dispatch.txt (as sent) | 8a4a56cbff332aefa6e6787b9165edfccbb23ece6cd1069bb328532673b45080 |

## 4. What we tried that failed

| What we tried | What happened | What we changed |
|---|---|---|
| **Mandates v8, run A** (the day before; complete, valid, on branch `run-a`) | Tuned for delivery time: 4 of 4 stages in 2 h 50 min for $46.86, every gate passed first time. But after stage 1 the Specialist only "adapted the previous winner", stages closed in about half their timeboxes, and no gate compared the service with the starting policy. Measured afterwards on 37 fresh quarters: 39.9 / 52.1 / 17.5 / 17.7 for stages 1 to 4. It also shipped no sample-data path, so a fresh dashboard was empty | Mandates v9 and this run: objective rounds, score at every close, house rows, a sample-data command, tests in the stage folder. Same model, same harness, same machine: 46.4 / 58.5 / 67.7 / 62.6 on the same quarters |
| The stop rule for rounds ("two in a row under 2 points"), as we wrote it in the dispatch | It fired after three rounds in six minutes at stage 1, because early rounds are measured in seconds; 34 of the 40 minutes reserved for rounds went unused there | Not changed in this run (a second message would be steering). Next time: a minimum number of rounds before the rule applies |
| Fault-seeding budget left to the Lead | It set two minutes per stage, so 2 faults per stage were seeded (run A: 4) | Next time the dispatch fixes the number |
| Codex's own Linux sandbox on the VM | Did not start (workspace-write) | Full access on a disposable VM |
| A Claude Examiner for model diversity | Not covered by our Azure credits | Same family, independence by process (1.1) |
| Desktop sessions over RDP for Band | A second session for the seat user closed at once | Band fully headless |
| v7 mandates in rehearsal P1 | Two full gates per stage; the Specialist spent about 292 of 339 minutes between its turns | One gate per stage; an idle producer takes the next obligation |
| Model bake-off (section 9.2) | DeepSeek-V4-Pro failed the Exposure simulator audit within days 1–3 on both Codex and OpenCode; OpenCode with gpt-6.2-sol built faster, but one of its three Exposure services hung under the simulator | Codex + gpt-6.2-sol on every seat |

## 5. Measured time and spend (judged run)

| Stage | Opening HANDOFF (UTC) | STAGE CLOSED (UTC) | Handoff to close | Timebox | Verdicts accepted / blocked | Claimed, isolated, fresh clone |
|---|---|---|---|---|---|---|
| 1 | 11:16:52 | 11:53:46 | 36:53 | 60 | 1 / 0 | yes |
| 2 | 11:54:47 | 12:42:20 | 47:32 | 80 | 1 / 0 | yes |
| 3 | 12:43:26 | 14:43:19 | 119:52 | 100 | 1 / 1 | yes |
| 4 | 14:44:33 | 17:38:41 | 174:08 | 120 | 1 / 1 | yes |

Stages 3 and 4 ran over their timeboxes: each had one blocked verdict, a fix, and a second full gate on a fresh clone (58 minutes at stage 4).

Whole run: dispatch 11:14:49 UTC; delivery **6 h 26 min** measured from the first to the last seat text message (11:15:29.4 to 17:41:58.4 UTC). Tokens (usage.json, all `gpt-6.2-sol`): 5,492,649 input, 5,483,693 cache write, 633,507,253 cache read, 1,374,801 output; at the kit's list prices ($2, $2.50, $0.10, $10 per million) that is **$101.79**. Spend is measured per run, not per stage. Host: one 8-vCPU VM, about $0.40 per hour. Human messages after the dispatch: 0.

## 6. How the factory catches bad work

- **Two blocked verdicts that changed the code.**
  - *V3.1, 14:14:36.* After a stage-1 archive was imported directly into the stage-3 service, reads as of an earlier day were refused. The Examiner cited the clause, gave the command and expected against observed. The Builder delivered a fix with a regression test at 14:22:24; accepted on a fresh clone at 14:42:30.
  - *V4.1, 16:29:34.* Under 50 simultaneous plan requests on the largest fixture a plan took 0.52 s and 0.53 s: inside the spec's 1 s, outside our half margin. Specialist and Builder delivered at 16:34:53 and 16:36:50 with identical plans (the 9,000-upgrade output matched by digest); recheck 0.346 s; accepted after a full second gate at 17:37:27.
- **Findings before any verdict.** At stage 1 the Builder's checks found two issues in the Specialist's component and posted them to it with the commands; the fix came back within a minute. At stage 2 the Specialist asked the Builder to change how the plan request calls the planner, so the served plans matched the measured ones. The producers' own full-capacity checks caught slow requests before delivery: a 3.1 s advisory publication under a 50-way load (reworked to 0.2 s), a 0.65 s export (0.32 s), a 0.58 s scan at stage 3, and dense plans at stages 3 and 4, each fixed with the pinned plans unchanged.
- **Ledger coverage:** 128, 92, 41 and 49 new spec rows and 14, 12, 12 and 14 house rows for stages 1 to 4, each closed with passing evidence; the Examiner audited every ledger before reading the code.
- **Tests written before the code was read:** the Examiner's independent suites in verification/s1 to s4; browser checks at three widths from stage 2; replay of earlier stages' responses after every upgrade, from real archives of the earlier stage services.
- **Simulator gate with a score table:** every close played the supplied simulator against the candidate and against the starting policy on fresh seeds, per profile, at default and largest size: 54 audits, all passed; the candidate beat the starting policy in every pair.
- **Fault seeding** (two faults per stage in throwaway copies, never committed): the band's checks caught **8 of 8**; the shipped checks caught 2 of 8 (stage 1: 0 of 2, stage 2: 0, stage 3: 1, stage 4: 1). Tables in verification/s1 to s4.
- **Planner rounds** (records/s1-rounds.md to s4-rounds.md; registered in the room before measuring):

  | Stage | Rounds | What won | Mean score of the winner on its paired quarters |
  |---|---|---|---|
  | 1 | 3 | rank upgrades by the net weight they close and open; the newer version on a tie | 51.0 |
  | 2 | 3 | the same across deployments sharing a slot, plus neutral upgrades in spare shared slots | 63.5 |
  | 3 | 4 | whole simultaneous bundles ranked by net gain per slot, with alternative targets when a requirement blocks the first | 74.6 |
  | 4 | 3 | the stage-3 winner, aware of accepted risk | 65.5 |

- **The score, measured by the operator after the run** (evidence/measure; the same 37 fresh default-size quarters for both runs, the starting policy selected with the service's own `EXPOSURE_POLICY=baseline` switch, scored as the kit's `held.quarter_score`):

  | Stage | Quarters | Run A (v8) | This run (v9) | Range, this run |
  |---|---:|---:|---:|---|
  | 1 | 3 | 39.9 | 46.4 | 40.1 to 53.3 |
  | 2 | 3 | 52.1 | 58.5 | 53.8 to 61.0 |
  | 3 | 9 | 17.5 | 67.7 | 51.9 to 79.2 |
  | 4 | 22 | 17.7 | 62.6 | 41.7 to 77.4 |

  This run's loss is lower on 37 of 37 paired quarters. 98 quarters were played in all, none broken. These are public simulator quarters; the judges' held quarters and their full mark are unseen.
- **Not machine-dependent:** at the largest size (180 days, 300 deployments) the slowest request was 0.21 s and 0.30 s with 2 CPUs on two different hosts, 0.16 s with 1 CPU and 0.26 s with half a CPU; every quarter's loss was identical on both hosts and at the three caps.

### Known limits of what was delivered

Found by two independent audits after the run (about 290 spec clauses, 5 million compared requests and reads, 227,427 plans checked by enumeration: every plan legal under rules 3 and 4). Not fixed: the band's code is as it delivered it.

- From stage 2 on the planner adds upgrades that close nothing (spare shared slots, newest version). The rules and the kit's checker allow them, and they gained 0.6 points; a check that expects a plan to hold only closing upgrades would not.
- The dashboard's refresh reads the token box again instead of keeping the token it opened with; it differs only if the box was edited after opening.
- Methods other than GET and POST get the server library's HTML 501 page instead of the JSON error document.
- One archive chain (stage 2 into stage 3 into stage 4 with no day in between, then a late scan on the import day) drops open exposures.
- The stage images install one pinned package (`zstandard 0.25.0`) from PyPI at build time.

## 7. Host recovery

Allowed during a judged run, and logged here: restarting the Band daemon, a stopped agent process or Docker. Forbidden: any message in the room, approving or answering anything, re-dispatching, editing the band's files. Used in the judged run: none. (Azure moved the VM to another host after an unplanned host failure at 18:23 UTC, 42 minutes after the final report; the workspace was intact and no message followed.)

## 8. Another harness or model

Only the first four lines of each mandate name the harness, model and provider; the bodies, the dispatch, the layout, the gates and the rounds do not. `evidence/setup/README.md` lists what changes (`TRANSPORT`, `MODEL`, `EFFORT` for `seats.sh`, your harness's provider config) and what the factory needs from a harness: unattended tool use, a shell with Docker, and Band's room messaging. The Codex values are the ones we ran; the other transports are options of the same Band CLI that we did not run. The two Exposure runs differ only in mandates and dispatch, on one model and one machine, which is our evidence that the gain comes from the process.

## 9. Every full run

### 9.1 Runs

| Run | Track | Mandates | Result | Wall clock | Spend | Judged |
|---|---|---|---|---|---|---|
| toy | toy (practice) | v7 | 4/4 stages, isolated `--all` 100% | 1:05 | $17.58 | no |
| P1 | exposure | v7 | 4/4 stages claim on the shipped checks | 5:40 | $75.85 | no |
| A (branch `run-a`) | exposure | v8 | 4/4 stages claim; every gate first time; planner 39.9 / 52.1 / 17.5 / 17.7 | 2:50 | $46.86 | no |
| **B (this repository)** | exposure | v9 | 4/4 stages claim; two blocked verdicts fixed; planner 46.4 / 58.5 / 67.7 / 62.6 | 6:26 | $101.79 | **yes** |

A to B is two observed runs with several changes at once (four mandate files, the dispatch, longer timeboxes), not a controlled experiment. List-price model spend for the four runs: $242.08.

### 9.2 Model bake-off (operator, outside the band)

One agent per candidate built from the spec alone; the kit's harness and simulator graded the result. **Toy track (all four stages):** all eight candidates reached 24/24; gpt-6.2-sol on Codex $0.61 per build, gpt-6.2-astra $2.20 (about 3.6 times) and slower. **Exposure stage 1:** gpt-6.2-sol on Codex 3 of 3 services clean over six simulated quarters each; gpt-6.2-sol on OpenCode 2 of 3 (one service hung under the simulator); DeepSeek-V4-Pro 0 of 6 quarters on both Codex and OpenCode. Astra and DeepSeek-V4.1-Flash were not tried on Exposure. Details: evidence/bakeoff.md.

## 10. Evidence index

| What | Where |
|---|---|
| The judged room, downloaded unchanged | room.json |
| Tokens per model | usage.json |
| Stage-close records, ledgers, planner rounds, final report | records/ |
| Acceptance suites, gate records, fault tables, verdicts | verification/ |
| The dispatch as sent; settings read back before the dispatch | evidence/dispatch.txt, evidence/settings.md |
| Setup scripts for any harness or model | evidence/setup/ |
| The operator's measurements of both runs, raw results, scripts and how to repeat them | evidence/measure/ |
| Dashboard screenshots | evidence/screens/ |
| Model bake-off | evidence/bakeoff.md |
| Run A, complete | branch `run-a` |

## 11. Reuse and licences

Band, Codex and the event's harness ran the seats and the checks; the harness is used in place and is not vendored. Each service's one third-party package is pinned in its Dockerfile. MIT, see LICENSE.
