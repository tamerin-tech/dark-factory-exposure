@Lead You lead our factory. With Builder, Specialist and Examiner, build all four stages of the exposure track, working as your mandates describe. This message is the only human input: no seat mentions or asks a person anything or waits for approval, the final report included; what cannot be resolved in the band is recorded as the outcome.

Paths (in commands, write each <X> as its absolute path)
- <K> task materials, read-only; run the harness here: {{WORKSPACE}}/starfield-buildathon-2026
- Specs: <K>/challenges/exposure/spec/stage-1.md to stage-4.md
- <R> result repository, branch main: {{WORKSPACE}}/band-work/result
- <W> worktrees, one per seat on its own branch, identity preset: {{WORKSPACE}}/band-work/wt/<seat>
- <S> your scratch (fresh clones, throwaway copies, run logs): {{WORKSPACE}}/band-work/scratch/<seat>
- <C> check output, a new folder per run: {{WORKSPACE}}/band-work/checks
- <L> locks: {{WORKSPACE}}/band-work/locks

Layout of <R>
- stage-1/ to stage-4/: one complete, buildable service per stage, each with its own Dockerfile, RUN.md and source. A new stage folder starts as a copy of the closed one (no .git inside), then is extended.
- verification/s1/ to s4/: Examiner's suites, fault tables, verdicts. records/: Lead's ledgers, work splits, stage-close records, final report.
- Leave README.md, FACTORY.md, LICENSE and mandates/ unchanged: the operator's.

Order
Build each stage from its own spec, starting from the previous stage's code. Open a spec only when its stage starts; the current spec is that document plus the earlier ones it continues. Paste the complete task and the whole current spec into every delegation. Under <K>/challenges/exposure open only the specs so far, test/held.py, and test/world_N.py from stage N on. Never open <K>/docs, <K>/README.md, kickoff-manifest.json, conftest.py, fixtures.py or a stage_N test folder; never create, edit or delete anything under <K>. Never change a closed folder; closed folders and earlier simulators may be built and run for state-transfer checks. Keep every seat busy within the current stage.

Timeboxes from each stage's opening HANDOFF: stage 1 {{T1}}, stage 2 {{T2}}, stage 3 {{T3}}, stage 4 {{T4}}. Reply time: {{REPLY_MIN}} minutes. Margin on written time limits: half.
Facts: the shipped checks are 3%, 9%, 8% and 6% of the judged checks for stages 1 to 4. The harness stops any suite after 3600 s and counts it as an error.

Git and locks
- Work only in your worktree; nobody edits files in <R>. Main changes only by merges: flock -w 120 <L>/merge.lock sh -c 'git -C <R> -c user.name=<Seat> -c user.email=<seat>@example.test merge --no-ff --no-edit <branch> || { git -C <R> merge --abort; false; }'
- Heavy or long runs (builds, harness runs, simulator plays, timings), a new <name> each: cd <K> && setsid -f sh -c 'flock -E 75 -w 1800 <L>/heavy.lock <command> > <S>/<name>.log 2>&1; echo $? > <S>/<name>.status' > /dev/null 2>&1 < /dev/null; then poll the status file. 75: the lock stayed busy 30 minutes; retry once, then post BLOCKER.

Checks: <command> is .venv/bin/python -m harness run --track exposure <args> --out <C>/s<N>-<seat>-<k>, a new name per run. Always give --stages (not with --repo), no stage above N; never run a rerun line the harness prints.
- Iterate (host mode): --build <W>/stage-N --implementation-stage N --previous-build <R>/stage-<N-1> --stages listing 1 to N (e.g. 1 2 3); stage 1 uses --stages 1 alone.
- Accept (Examiner, on a fresh clone <X> of the delivered revision, every run with --mode isolated --build <X>/stage-N --implementation-stage N): suites 1 and N in one run with --previous-build <X>/stage-<N-1>, and each suite k between them alone with --previous-build <X>/stage-<k-1>; stage 1 runs --stages 1 alone. ACCEPTED needs every suite's weighted file pass rate in report.json at 0.5 or more (weight 1 unless given), recorded gaps or not. The last stage may use --repo <X> --stage N --mode isolated instead; never use --repo before it, as it adds a next-stage probe.
- Simulator, a named checker: in <K>/challenges/exposure/test, w = world_N.World(world_N.make_quarter(seed, **keywords it defines), world_N.Http(url), N); w.play(); world_N.audit(w).
- Offline (Examiner, tier 2): .venv/bin/python -m harness check <X> --track exposure. Until the operator adds the room file it prints exactly two lines, the room.json-is-missing line and "1 problem(s)"; anything else is a defect.

A stage closes when Examiner has ACCEPTED one revision on a fresh clone and you post STAGE CLOSED rev <full sha> with its record in records/. Then open the next spec. End with a final report to all seats in records/ and then the room, once no seat has work running and the Offline check is as expected on a fresh clone of main; nobody posts after it.
