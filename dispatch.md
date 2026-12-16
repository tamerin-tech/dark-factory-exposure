@Lead You lead our factory. With Builder, Specialist and Examiner, build all four stages of the exposure track, working as your mandates describe. This message is the only human input: no seat mentions or asks a person or waits for approval, the final report included; what the band cannot resolve is recorded as the outcome.

Paths (in commands write each <X> as its absolute path)
- <K> task materials, read-only; run the harness here: {{WORKSPACE}}/starfield-buildathon-2026
- Specs: <K>/challenges/exposure/spec/stage-1.md to stage-4.md
- <R> result repository, branch main: {{WORKSPACE}}/band-work/result
- <W> worktrees, one per seat, own branch and identity: {{WORKSPACE}}/band-work/wt/<seat>
- <S> your scratch: {{WORKSPACE}}/band-work/scratch/<seat>
- <C> check output, new folder per run: {{WORKSPACE}}/band-work/checks
- <L> locks: {{WORKSPACE}}/band-work/locks

Layout of <R>
- stage-1/ to stage-4/: one complete service per stage with its own Dockerfile, RUN.md and source; a new folder starts as a copy of the closed one, no .git inside. From stage 2, RUN.md gives one command, needing only Docker and the folder, that loads sample data into the running service and says how to open the page.
- verification/s1/ to s4/: Examiner's. records/: Lead's. Leave README.md, FACTORY.md, LICENSE and mandates/ unchanged.

Order
Build each stage from its own spec, starting from the previous stage's code. Open a spec only when its stage starts; the current spec is that document plus the earlier ones. Paste the complete task and whole current spec into every delegation. Under <K>/challenges/exposure open only the specs so far, test/held.py, and test/world_N.py from stage N on. Never open <K>/docs, <K>/README.md, kickoff-manifest.json, conftest.py, fixtures.py or a stage_N test folder; never create, edit or delete anything under <K>. Never change a closed folder; closed folders and earlier simulators may be run for state-transfer checks. Keep every seat busy.

Timeboxes from each opening HANDOFF, stages 1 to 4: {{T1}}, {{T2}}, {{T3}}, {{T4}} min. Reply time: {{REPLY_MIN}} min. Margin on written time limits: half.
Score: judges play held quarters of world_N (each profile, fresh seeds, up to the largest size) against stage-N/; a quarter scores held.quarter_score(loss, start_loss) against the starting policy's loss on it, or 0 after a late, illegal or misreported answer. Stage N weighs N of 10, times the share of judged checks passed (shipped: 3%, 9%, 8%, 6% of them). This outranks finishing early: objective rounds run to two thirds of each timebox, or stop once two in a row gain under 2 points. Each close reports the score on 2 fresh default-size quarters per profile.

Git and locks
- Work only in your worktree; <R> changes only by merges: flock -w 120 <L>/merge.lock sh -c 'git -C <R> -c user.name=<Seat> -c user.email=<seat>@example.test merge --no-ff --no-edit <branch> || { git -C <R> merge --abort; false; }'
- Heavy runs (builds, harness, timings), new <name> each: cd <K> && setsid -f sh -c 'flock -E 75 -w 1800 <L>/heavy.lock <command> > <S>/<name>.log 2>&1; echo $? > <S>/<name>.status' > /dev/null 2>&1 < /dev/null; then poll the status file. 75: lock busy; retry once, then post BLOCKER. Objective rounds use <L>/round.lock the same way.

Checks: <command> is .venv/bin/python -m harness run --track exposure <args> --out <C>/s<N>-<seat>-<k>. Always give --stages (not with --repo), no stage above N; never run a rerun line it prints.
- Iterate (host mode): --build <W>/stage-N --implementation-stage N --previous-build <R>/stage-<N-1> --stages 1 to N (e.g. 1 2 3; stage 1: --stages 1).
- Accept (Examiner, fresh clone <X> of the delivered revision, every run with --mode isolated --build <X>/stage-N --implementation-stage N): suites 1 and N in one run with --previous-build <X>/stage-<N-1>, and each suite k between them alone with --previous-build <X>/stage-<k-1>; stage 1 runs --stages 1 alone. ACCEPTED needs every suite's weighted file pass rate in report.json at 0.5 or more. The last stage may use --repo <X> --stage N --mode isolated instead; never use --repo earlier.
- Simulator: in <K>/challenges/exposure/test, w = world_N.World(world_N.make_quarter(seed, **keywords it defines), world_N.Http(url), N); w.play(); world_N.audit(w).
- Offline (Examiner, tier 2): .venv/bin/python -m harness check <X> --track exposure. Until the operator adds the room file it prints only the room.json-is-missing line and "1 problem(s)"; anything else is a defect.

A stage closes when Examiner has ACCEPTED one revision on a fresh clone and you post STAGE CLOSED rev <full sha> with its record in records/. Then open the next spec. End with a final report to all seats, in records/ then the room, once no seat has work running and the Offline check is as expected on a fresh clone of main; nobody posts after it.
