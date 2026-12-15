# Stage 2 gate

**VERDICT ACCEPTED** for `dcac16ca6d5ee667c2c7d4d5d7f0f1da3d118a3b`.

The fresh clone was pinned at `dcac16ca6d5ee667c2c7d4d5d7f0f1da3d118a3b`. Repository tree `cf25d9bfccd617c70baed87e1e3f4f144e58b8aa`. Stage 2 service tree `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff`. The Stage 1 tree remained `676859d3252ae1615c4a9c60800eaa926fb2048f`, the exact tree accepted for Stage 1. The Stage 2 black-box checks were committed at `9aec0be93fdb22bf2ea20be38e3c499b16493e0e` before service inspection.

## Named isolated checks

From `/srv/df/a/starfield-buildathon-2026`, under the heavy lock:

```sh
.venv/bin/python -m harness run --track exposure --mode isolated \
  --build /srv/df/a/band-work/scratch/examiner/s2-examiner-gate-dcac16ca6d5e-clone/stage-2 \
  --implementation-stage 2 \
  --previous-build /srv/df/a/band-work/scratch/examiner/s2-examiner-gate-dcac16ca6d5e-clone/stage-1 \
  --stages 1 2 --out /srv/df/a/band-work/checks/s2-examiner-gate-dcac16ca6d5e
```

Exit 0. The report names the pinned revision and isolated mode. File weights were 1 by default. Each weighted rate meets the required 0.50. The run lasted 7.542 seconds.

| Suite | Passed tests | Passed files | Weighted file pass rate |
| --- | ---: | ---: | ---: |
| 1 | 8/8 | 1/1 | 1.00 |
| 2 | 12/12 | 1/1 | 1.00 |

Report `/srv/df/a/band-work/checks/s2-examiner-gate-dcac16ca6d5e/report.json`.

## Deployment and independent HTTP checks

The documented Docker build, run and readiness commands passed with a new BuildKit cache. Readiness took 0.602 seconds on the published port. The service uses a pinned Python base and local Python and dashboard files. The Dockerfile and dashboard requests were reviewed for external dependencies.

The independent gate ran at nondefault ports under 2 vCPU, 3 GiB and an internal Docker network. Primary readiness took 0.604 seconds. Both the IPv4 and IPv6 test-network probes received a routing failure. The same isolated network let Chromium reach the service by container IP.

The smoke run passed all 19 cases in 3.027 seconds. The full independent battery passed all 23 in 17.774 seconds. This included Stage 1 regressions for plain packages, all four version grammars and alias cases, literal response spelling, ecosystem and page boundaries, grouped slots, new retry precedence, overlapping freeze endpoints, and yanked-release handling. The full Stage 1-derived capacity run used 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories and 30 installed packages per deployment. At 50 requests in flight, duplicate and conflicting plan requests took at most 0.166 and 0.031 seconds. A separate mixed-body 50-way yank race enforced one effect and the request margin.

Stage 2 SIGKILL recovery took 0.477 seconds. Inherited hard-restart verification took 0.525 seconds. Both used the same container and writable layer, then verified retained plans, refusals and live state. The transfer case used a separately built accepted Stage 1 service and checked original cached answers against the source. Migrated live packages gained `plain` and the quarter continued with the imported day, advisory, exposures, authorization and saved replies.

The supplemental [wire check](replay_wire.py) captured ten original Stage 1 status and body byte pairs. All ten matched after Stage 2 import and continuation, and after Stage 2 re-export, import onto a third container and SIGKILL. This run exited 0, with restart readiness in 0.463 seconds.

## Dashboard

All six Chromium workflows passed with keyboard and mouse at 390×844, 768×900 and 1440×900. The route opened without authorization and showed the required empty and invalid states, source order of the first 50 rows, literal labels and numbers, every filter, refresh with retained selection, and removal of fleet data after a forbidden re-open. The API-generated fixture included 64 initial rows and a 65th added for refresh. It included a row both exploited and overdue, for which the dashboard rendered `exploited`.

Network requests went only to the service origin. No page-level horizontal overflow was observed. At phone width, the exposure table scrolls in its own region. Screenshot review checked focus rings, table columns, label contrast and wrapping. The lowest sampled ratio for dynamic text was 5.82:1. Images are in `/srv/df/a/band-work/scratch/examiner/s2-dcac16ca6d5e-screenshots/`. The documented dashboard-opening path worked with the API-seeded data.

## Supplied Stage 2 simulator

All three profiles played and audited using the supplied `world_2` and selected post-pin inputs. The wall column excludes the separate starting-policy recomputation. Every recorded maximum request met the 0.5-second margin.

| Profile | Seed | Days | Timed calls | Max request | Wall | 180-day projection | Loss | Starting-policy loss |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Smoke | 4845465769894908623 | 10 | 220 | 0.012179 s | 1.258 s | 22.638 s | 39,472 | 41,753 |
| Default | 6996015043644361514 | 90 | 5,813 | 0.024996 s | 18.340 s | 36.680 s | 16,719,463 | 30,191,043 |
| Largest | 6113604572312976274 | 180 | 13,075 | 0.016719 s | 44.899 s | 44.899 s | 90,219,996 | 300,267,823 |

The largest profile used 20 teams, 300 deployments, 100 packages and 600 advisories. Its generator produced 1,216 releases, 54 yanks and 56 freezes. The 3,000-release bound was checked separately in the full battery.

## Offline

`/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B -m harness check /srv/df/a/band-work/scratch/examiner/s2-examiner-gate-dcac16ca6d5e-clone --track exposure` returned exit 1 and exactly:

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

## Code quality and evidence scope

Ruff 0.11.13 lint and format checks passed for all six Python modules, and mypy 1.16.1 with `--check-untyped-defs` reported no issues. `node --check stage-2/dashboard.js` passed. The seven Builder unit checks passed after the test imports were pointed at the pinned clone, including 150 generated journals within the replay test. The clone stayed clean and the delivered Stage 2 tree remained identical to Builder's pinned tree.

The isolated report emitted no held score under O2.94. The supplied generated workloads passed their audits. The obligation mapping and test commands are in [README.md](README.md). Run logs are in `/srv/df/a/band-work/scratch/examiner/` with the prefix `s2-dcac16ca6d5e-` for the HTTP, browser and simulator phases, plus `s2-quality-dcac16ca6d5e.log` and `s2-wire-dcac16ca6d5e.log`. The [post-acceptance fault comparison](faults-dcac16ca6d5e.md) is recorded separately.
