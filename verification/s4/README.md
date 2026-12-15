# Stage 4 verification

The checks were written from the four specifications and obligation ledgers before inspecting the Stage 4 implementation. Earlier tests project out Stage 4's added record members. Stage 4-specific checks assert the new fields directly and compare historical replies without projecting old response bytes.

## HTTP and browser

Start the three accepted earlier services and two disposable Stage 4 containers with independent writable layers. Run from the repository root.

```sh
python3 -B verification/s4/temporal_check.py --url http://127.0.0.1:8080 \
  --previous1-url http://127.0.0.1:8081 --previous2-url http://127.0.0.1:8082 \
  --previous3-url http://127.0.0.1:8083 --peer-url http://127.0.0.1:8084 \
  --container-id "$examiner_container_id" --peer-container-id "$examiner_peer_container_id" --mode full
```

The full battery resets these services. It checks previous-stage workflows, parallel reads and writes at capacity, byte-identical prior responses, native re-export and SIGKILL, and both imported temporal floors. `--mode smoke` requires only the target service. Use `--test` to reproduce a targeted Stage 4 check.

The Stage 2 browser program runs unchanged and captures six workflows at three widths.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s2/dashboard_check.py \
  --url http://127.0.0.1:8080 --screenshots "$examiner_screenshots_dir"
```

## Workloads and final checks

Run `standard`, `shared`, `staggered` and `interrupted` at `default` and `largest` with fresh seeds. The runner calls the supplied `world_4.World.play()` and `world_4.audit()`.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s4/simulate.py \
  --url http://127.0.0.1:8080 --test-materials /srv/df/a/starfield-buildathon-2026 \
  --configuration interrupted --size largest --seed "$examiner_seed"
```

The isolated gate uses the pinned Stage 4 service with three distinct invocations: suites 1 and 4 with Stage 3 as previous build, suite 2 with Stage 1, and suite 3 with Stage 2. Record each weighted suite rate and the Offline output. After closure, run Offline again on a fresh clone of final main and verify the accepted service trees.

## Obligation evidence

| Contract | Independent proof |
| --- | --- |
| Inherited O1–O3 | Reused HTTP, dependency planning and browser suites, exact temporal boundaries, offline runtime, full-capacity load, earlier exports and stateful restart |
| O4.3–O4.16 | Amendment and withdrawal validation, whole replacement and partial changes, stale inputs, cached success and refusal, advisory record fields, late exploit scope and original publication bound |
| O4.17–O4.30 | Replay the simpler temporal reference across 104 corrected or prior-knowledge snapshots. Check moment order, same-day ties, interrupted chronology, scope and pagination, the exact 14-day allowance, and the first accepted mutation past each knowledge cutoff |
| O4.31–O4.42 | Reopen during retained acceptance, overlapping and one-day intervals, strict expiry, overdue and risk suppression, scoped writes, replay after auth rotation, and retention when a late scan revises earlier exposure |
| O4.43–O4.48 | Execute only part of a coordinated plan, preserve scanner authority and replan later. Migrate from earlier real services and preserve exact cached replies, both import floors, temporal fields and native replay. Respect accepted exclusions from the required fill test |
| O4.49–O4.54 | Split isolated suites 1–4, both sizes of four supplied workload configurations, pinned and final-main Offline, exact evidence and closure |

The independent capacity case uses five 50-way batches across a maximum-size fixture. It checks two earlier plan races, corrected historical and prior-knowledge reads, and simultaneous late-scan retries with competing bodies. The late-scan race verifies that only the accepted body changes the effective history.
