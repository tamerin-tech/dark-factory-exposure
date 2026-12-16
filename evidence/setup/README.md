# Stand the factory up on your own harness and model

Three scripts and the two files they need. Nothing here is specific to our cloud, model or track:
the mandates' bodies never name a harness, and the only harness-specific lines are the header of
each mandate and one `band agent create` option.

| File | What it does | Tested |
|---|---|---|
| `new-run.sh` | A fresh workspace: the kickoff kit with its venv, the isolated runner image, the kit made read-only, the result repository with the operator commit, one worktree and git identity per seat | yes, end to end on a second machine (Ubuntu 24.04, Docker 29, Python 3.12) |
| `seats.sh` | Creates or re-points the Band seats: transport, model, effort, unattended approvals, the mandate as the only standing instruction, contacts off, grants off | the Codex values are the ones both of our Exposure runs used; other transports are options of the same CLI that we did not run |
| `dispatch.py` | Creates the room with exactly the seats and posts the one human message in a single request | yes (the same request our runs used) |

## Steps

1. One Linux machine with git, Docker, Python 3.12+, your coding-agent harness and Band; sign Band in once
   (`band init --device`). In Band's runtime defaults set: approval wait 5 s, question timeout 10 s, idle stop
   14400 s, room-owner approvals off, activity feed "tools".
2. Put the four mandates in a folder and change only their first lines to what your seats run, for example
   `Harness: Claude Code`, `Model: claude-sonnet-5-5`, `Effort: high`, `Provider: Anthropic`.
3. `sh new-run.sh /srv/df/run1 ./mandates "Your Name" you@example.test`
4. `MODEL=<model id> TRANSPORT=<transport> sh seats.sh /srv/df/run1`
   Transports Band 0.6.3 offers: `codex-app-server`, `claude-code-cli`, `opencode`, `acp`, `copilot-sdk`.
   Harness-specific options go in `EXTRA`; if your harness reads a key from the environment, name that one
   variable in `KEY_ENV` and keep every other secret out of the seat user's environment.
5. Fill `dispatch.md` (workspace path, timeboxes, reply time), check `grep -c '{{'` prints 0, then
   `python dispatch.py <room title> dispatch-filled.txt` (dry run) and again with `--send`.
6. Hands off until the coordinator's final report. Then download the full session as `room.json`, run
   `python -m harness usage`, `harness check`, and the isolated `--all` run on a fresh clone.

## What changes with the harness or model, and what does not

| Stays the same | Changes |
|---|---|
| The mandates' bodies, the dispatch, the workspace layout, the locks, the gates, the ledger, fault seeding, objective rounds | The four header lines of each mandate; `TRANSPORT`, `MODEL`, `EFFORT`, `EXTRA` for `seats.sh`; your harness's own config file for the provider |
| The delivered service: it is judged over HTTP from its own image, so it does not depend on what built it | Speed and spend. Ours, on Codex with gpt-6.2-sol: see FACTORY.md section 5 |

Three things the factory relies on that a harness must give it: unattended tool use (no approval prompt),
a shell with Docker, and Band's room messaging. A model that cannot hold the mandate and a 10,000-character
handoff in context will not follow the protocol; our own bake-off (FACTORY.md section 9.2) shows where a
weaker model failed as a single agent.

## Other operating systems

The dispatch uses `flock` and `setsid`, so the seats need Linux (or WSL2). The delivered services are
plain Docker images built from a digest-pinned multi-architecture base image, so they build and run
natively on x86-64 and arm64 hosts.
