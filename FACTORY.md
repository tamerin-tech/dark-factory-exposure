# FACTORY.md: a four-seat Exposure factory in Band Desktop

**In one line:** 4 of 4 Exposure stages, every folder claiming its stage on the shipped checks in isolated mode on a fresh clone · delivery **2 h 50 min** from the one dispatch to the final report · **$46.86** model spend at list price · the band's own checks caught **16 of 16** seeded faults, the shipped checks 7 of 16.

Judged run: room `exposure`, dispatched 2026-12-15 16:25:15 UTC, final report 19:15:50 UTC, the band's final main `ea8a8ae5797cede22b1474edc44ed20e7b5998b0`; the operator's last commit adds only README, FACTORY, room.json, usage.json, dispatch.md and evidence/. Every full run we made is listed in section 9.

## 0. Four short answers

1. **The crew.** Four Codex seats on `gpt-6.2-sol`, effort high, served by Azure OpenAI.

   | Seat | The one job it owns |
   |---|---|
   | Lead | Coordination: obligation ledger, work split, rulings, stage close, final report. Writes no product code |
   | Builder | The core: state, interfaces, persistence, concurrency, versions; packaging; integration of the main line |
   | Specialist | Separable components: the user-facing surface, objective-driven logic (the planner), parsers and format rules |
   | Examiner | Independent verification: acceptance suite written before reading the code, failure-mode battery, simulator gate, fault seeding; the ACCEPTED or BLOCKED verdict |

2. **Who talks to whom.** The Lead mentions every seat (roll call once per run, one HANDOFF per stage, rulings, STAGE CLOSED). The Specialist delivers components to the Builder, copying the Lead. The Builder delivers the integrated main line to the Examiner and the Lead. The Examiner sends each VERDICT to the producer and the Lead. A producer contests to the Lead and the Examiner, never to the other producer. Nobody mentions the person after the dispatch.

3. **One typical flow.** Person dispatches → @Lead ROLL CALL, every seat RECEIVED → one HANDOFF to all three (work split first, then the whole task and the whole current spec verbatim with SHA-256) → producers build while the Lead commits the ledger and the Examiner audits it and commits its acceptance suite → @Specialist DELIVERY to @Builder → @Builder integrates, DELIVERY rev → @Examiner tier 1 → @Lead names the close candidate (experiment already decided) → @Examiner tier 2 on a fresh clone, VERDICT ACCEPTED → @Lead STAGE CLOSED rev → next stage → final report.

4. **What breaks without the room.** No work item reaches a producer with the spec attached, no verdict can stop a revision, and no stage closes: the Examiner's BLOCKED in the room is the only path from a defect to a fix.

## 1. Seats and setup

### 1.1 Roster

| Display name | Mandate | Commits to | SHA-256 of mandate |
|---|---|---|---|
| Lead | mandates/lead.md | records/ | dc8dfe77b50e8d4e6bc90722011e989344ba6a61e7455a1b7419662d67a71c9d |
| Builder | mandates/builder.md | stage-N/ core; integrates and merges | ef6b7eb42709c0733a3d8a8c8c9584a1ac45b3611787031759b3726c06e61114 |
| Specialist | mandates/specialist.md | stage-N/ components, merged by the Builder | f98b3ffbf69169fd7313cdbaa586e4d86b013b9d93d6560bc96f955f964b09e9 |
| Examiner | mandates/examiner.md | verification/ | 8ef364d05518064600984dc483cb0ed1746f49155e26cbecd6f8dd846997174b |

All four seats run the same model family. We planned a Claude Examiner for correlated-blind-spot reasons and dropped it because our Azure credits do not cover Claude; the Examiner's independence comes instead from writing its suite before it reads the code, running every check on a fresh clone, and seeding faults.

### 1.2 Machine and versions

| Item | Value |
|---|---|
| Host | Azure VM, Ubuntu 24.04, 8 vCPU, 32 GiB (Standard_D8s_v7), 128 GiB SSD, westus3 |
| Band | 0.6.3 (`.deb`), **headless**: the daemon runs as a systemd user service; seats are created and configured with the `band` CLI; no desktop session is used during a run |
| Codex CLI | 0.177.4 |
| Docker | 29.10; the isolated runner image built once before the run |
| Python / harness | 3.12.3; kickoff kit checkout made read-only after its venv and browser were installed |

### 1.3 Model access, with no key anywhere

- Azure OpenAI deployment named exactly `gpt-6.2-sol` (so `usage.json` prices it), Global Standard, Responses API.
- A 140-line local gateway on `127.0.0.1` forwards each request and adds an Entra token from the VM's managed identity. **Key authentication is disabled on the Azure resource**, so no model key exists to leak into `room.json`, the repository or a log.
- The seat user and every container are firewalled off the metadata endpoint, so no seat can mint a token itself. Codex gets a placeholder value for its key variable; a seat counted 0 environment names containing KEY, TOKEN or SECRET.
- Codex `stream_idle_timeout_ms` 180000 (see section 4).

### 1.4 Band unattended profile

Set once, before the run; values read back from `band runtime defaults`.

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

The operator's one commit holds the mandates, the licence and one-line README and FACTORY placeholders. Each seat works in its own worktree with its own git identity; the machine has no global identity (`user.useConfigOnly`), so a commit in the wrong place fails. Main changes only by `merge --no-ff` under a merge lock; heavy checks run one at a time under a second lock, detached, with a log and a status file.

### 1.6 Stand it up yourself

1. A Linux machine with Docker, Python 3.12+, Codex and Band (`.deb`); sign Band in once (`band init --device`).
2. Set the runtime defaults in 1.4 once. Create four seats with `band agent create` (transport `codex-app-server`, your model, effort high, approval never, full access) named Lead, Builder, Specialist, Examiner; link each to its mandate with `band agent instructions set`; apply the grants with `band agent access set`.
3. Per run: clone the kit, build its venv and Chromium, run one isolated check so the runner image exists, make the checkout read-only; create the result repository with the operator commit; then one worktree per seat with its identity; point each seat's workspace at its worktree.
4. Create a room with exactly the four seats and post `dispatch.md` once, filled (paths, timeboxes, reply time). We use Band's Human API: one request creates the room, its participants and the message atomically.
5. After the final report: download the full session as `room.json`, run `harness usage` once, `harness check`, and the isolated `--all` run on a fresh clone.

## 2. Design choices and what they cost

| Choice | Why | What it cost |
|---|---|---|
| Four seats; the Lead writes no code | A coordinator that also codes serializes every handoff | The Lead posted 82 of 142 text messages (handoffs in parts) and made 38 of 56 merges |
| Two producers with disjoint ownership | Parallel work; code traces to more than one seat | 56 merges into main; commits: Builder 21, Lead 15, Examiner 13, Specialist 8 |
| Obligation ledger with IDs; acceptance suite committed before the implementation is read | Only 3–9% of the checks ship; the spec is the target | Examiner time; ledgers of 117 to 291 rows per stage in P1 |
| Every gate on a fresh clone, in isolated mode | What passes must pass for the judges, not in a producer's tree | One build per upgrade source |
| Simulator gate at default and largest size, for every variant | A broken quarter scores zero | 5 to 13 min of each stage's gate |
| Pre-registered planner experiments, decided before the close candidate (v8) | No tuning on judged inputs; one gate per stage | v7 gated twice per stage; the second gate cost up to 52 min in P1 |
| Margin on written time limits: half (v8 dispatch) | P1's stage-4 peak response was 0.75 s against the 1 s limit | Slower planner variants rejected |
| One roll call per run (v8) | v7 called the roll before every handoff | — |
| Headless Band, managed-identity gateway | No desktop to babysit; no key to leak | One day of setup |

## 3. Standing-instruction inventory

| Seat | Source | Content | SHA-256 |
|---|---|---|---|
| Lead, Builder, Specialist, Examiner | Instructions file | mandates/<seat>.md | as in 1.1 |
| all | Additional instructions, skills, presets, saved memory | none | — |
| Codex home | AGENTS.md, prompts, skills | none | — |
| operator | The dispatch | dispatch.md (template), evidence/dispatch.txt (as sent) | 6ce4db5587819c114611be95a7ab053ee73e15ff0dd341bb1687dfd3e85a4334 |

## 4. What we tried that failed

| What we tried | What happened | What we changed |
|---|---|---|
| Codex's own Linux sandbox on the VM | Did not start (workspace-write) | Full access on a disposable VM |
| A Claude Examiner for model diversity | Not covered by our Azure credits | Same family, independence by process (1.1) |
| Desktop sessions over RDP for Band | A second session for the seat user closed at once | Band fully headless; the desktop is only a fallback |
| Toy rehearsal | One Azure stream stalled; Codex waited 10 min | Stream idle timeout 3 min |
| v7 mandates in P1 | Two full gates per stage (baseline, then promoted planner); the Specialist idle ~80% | v8: experiment decided before the close candidate; idle producer takes the next obligation; one roll call |
| Model bake-off (section 9.2) | DeepSeek-V4-Pro and V4.1-Flash were fast on the toy but failed the Exposure simulator audit on day 1–3; OpenCode was ~20% faster with gpt-6.2-sol but one of three services hung under load | Codex + gpt-6.2-sol on every seat |
| Spec-only single agents | All failed the harness's health check: it expects `{"status":"ok"}`, which the stage-1 text does not state | Keep the harness inside the band's loop: the Examiner runs it on every candidate |

## 5. Measured time and spend (judged run)

| Stage | Opened (HANDOFF) | Closed (STAGE CLOSED) | Wall clock | Verdicts accepted / blocked | Claimed, isolated, fresh clone |
|---|---|---|---|---|---|
| 1 | 16:28 | 17:00 | 35 min (from the dispatch) | 1 / 0 | yes |
| 2 | 17:02 | 17:31 | 29 min | 1 / 0 | yes |
| 3 | 17:31 | 18:12 | 41 min | 1 / 0 | yes |
| 4 | 18:13 | 19:12 | 59 min | 1 / 0 | yes |

Whole run: delivery 2 h 50 min (first to last seat message 16:25:40 to 19:15:50 UTC). Tokens (usage.json): 2.59 M input, 272.9 M cached input, 0.79 M output, all `gpt-6.2-sol`. Model spend **$46.86** at list price. Host: one 8-vCPU VM, about $0.40 per hour. Human messages after the dispatch: 0.

## 6. How the factory catches bad work

- **Ledger coverage:** 129, 96, 41 and 54 new obligations for stages 1 to 4 (each later ledger carries every earlier row forward as unchanged, amended or superseded); every obligation closed with passing evidence, no recorded gaps.
- **Tests written before the code was read:** the Examiner's independent HTTP batteries grew to 12, 23, 32 and 40 cases; browser workflows at three widths from stage 2; byte-identical replay of earlier stages' responses after every upgrade.
- **Simulator gate:** every close played the supplied simulator at default and largest size and ran its audit.
- **Fault seeding** (four faults per stage in throwaway copies, never committed): the band's checks caught **16 of 16**; the shipped checks caught 7 of 16 (stage 1: 0 of 4, stage 2: 1, stage 3: 3, stage 4: 3). Tables in verification/s1 to s4.
- **One defect, end to end:** at 17:47 the Builder's full-volume timing check (300 deployments x 30 packages, 600 advisories) showed the Specialist's stage-3 planner missing the time limit; the Specialist's original selector took 12 s on the Builder's fixture. At 17:51 the Specialist delivered a fixed selector; the Builder measured 487 ms on the rerun; the Examiner's gate accepted stage 3 at 18:11. Review across seats changed the code before any verdict had to block it.
- **Planner experiments:** pre-registered in the room before measuring; in stage 1 the selected planner lowered combined loss by 45.6% over five paired quarters on fresh inputs, against the spec's starting policy kept as the selectable floor.

## 7. Host recovery

Allowed during a judged run, and logged here: restarting the Band daemon, a stopped agent process or Docker. Forbidden: any message in the room, approving or answering anything, re-dispatching, editing the band's files. Used in the judged run: none.

## 8. Reproduce without Azure

Only the first four lines of each mandate name the provider. Point Codex at any OpenAI-compatible Responses endpoint (or change `Harness:`/`Model:` to what your seats run), then follow 1.4 to 1.6.

## 9. Every full run

### 9.1 Runs

| Run | Track | Mandates | Result | Wall clock | Spend | Judged |
|---|---|---|---|---|---|---|
| toy | toy (practice) | v7 | 4/4 stages, isolated `--all` 100% | 1:05 | $17.58 | no |
| P1 | exposure | v7 | 4/4 stages claim on the shipped checks; fault seeding 12/12 vs 4/12 | 5:40 | $75.85 | no |
| A (this repository) | exposure | v8 | 4/4 stages claim on the shipped checks; fault seeding 16/16 vs 7/16 | 2:50 | $46.86 | **yes** |

### 9.2 Model bake-off (operator, outside the band)

One agent per candidate built the toy track and Exposure stage 1 from the spec alone; the kit's harness and simulator graded the result. gpt-6.2-sol on Codex: 24/24 toy tests, 3 of 3 Exposure services clean over 6 simulated quarters each, $0.61 per toy build. gpt-6.2-astra: equal quality, slower, 3.6 times the cost. DeepSeek-V4-Pro / V4.1-Flash: fast on the toy, 0 of 6 quarters on Exposure. Details: evidence/bakeoff.md.

## 10. Evidence index

| What | Where |
|---|---|
| The judged room, downloaded unchanged | room.json |
| Tokens per model | usage.json |
| Stage-close records, ledgers, work splits, final report | records/ |
| Acceptance suites, battery, fault tables, verdicts | verification/ |
| The dispatch as sent; settings read back; bake-off | evidence/ |

## 11. Reuse and licences

Band, Codex and the event's harness ran the seats and the checks; the harness is used in place and is not vendored. Libraries each service uses are pinned in its own folder. MIT, see LICENSE.
