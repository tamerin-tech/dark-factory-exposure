# Stage 4 gate

**VERDICT ACCEPTED** for `b5e0ef4b96c9892e22a1eb985944e12653bc40b6`.

The fresh clone has repository tree `274f779377a0eaaf580e407aee40a61a77a66f96` and Stage 4 service tree
`41c5b72950f38fdbf472c08096b7c13f6af21662`, identical to the delivered service. The three closed trees match their
accepted hashes.

| Stage | Service tree |
| --- | --- |
| 1 | `676859d3252ae1615c4a9c60800eaa926fb2048f` |
| 2 | `9fd7c59bb65f800d84891ef752c2f61e2d0e6dff` |
| 3 | `61db27967647937bf469d16085705de220fa4e53` |

The independent suite was committed at `26ab01c2943c610a10f5d41b135b5c7abf6c1865`
before implementation inspection. The ledger audit verified all 54 new obligations, all
266 inherited dispositions and the four specification digests.

## Isolated suites · O4.49

All three runs used `--mode isolated --build /srv/df/a/band-work/scratch/examiner/s4-examiner-gate-b5e0ef4b96c9-clone/stage-4
--implementation-stage 4`. Suites 1 and 4 used the clone's Stage 3 build, suite 2 used
Stage 1, and suite 3 used Stage 2. Each command exited 0 and each suite reported one file
of weight 1. Run times were 9.530, 5.976 and 5.388 seconds.

| Suite | Passed tests | Passed files | Weighted pass rate |
| --- | ---: | ---: | ---: |
| 1 | 8/8 | 1/1 | 1.00 |
| 2 | 12/12 | 1/1 | 1.00 |
| 3 | 6/6 | 1/1 | 1.00 |
| 4 | 6/6 | 1/1 | 1.00 |

Reports are in `/srv/df/a/band-work/checks/s4-examiner-gate-b5e0ef4b96c9-{1-4,2,3}/report.json`.

## Independent HTTP and runtime

The documented build and launch worked from an empty BuildKit cache. At the documented port
the first healthy response arrived after 0.645 seconds. In the resource-limited
network the nondefault-port service was ready after 0.578 seconds. Docker enforced
2 vCPU and 3 GiB. Both IPv4 and IPv6 lacked a route out of the internal network.

Smoke passed 34 cases in 6.080 seconds and the full battery passed 40 in 24.799
seconds. The eight Stage 4 cases cover whole and partial amendment, withdrawal, late exploit
dating, corrected and prior-knowledge reads, overlapping accepted risk and partial coordinated
upgrade application. The temporal oracle compared corrected and prior-knowledge replies across 104
day and accepted-prefix snapshots with a simple forward replay. The full suite also covers
inherited validation and precedence, dependency plans, paging and isolation.

Independent concurrency checks populated 20 teams, 300 deployments, 100 packages, 3,000
releases, 600 advisories, 30 packages per deployment and 54,000 open exposures. The same-key
races verified a single effect. The corrected and prior-knowledge read batches checked
the response contents, including full pages, exact risk and the winning late scan.

| 50-way batch | Maximum response (s) |
| --- | ---: |
| duplicates | 0.215 |
| conflicts | 0.151 |
| historical reads | 0.071 |
| prior-knowledge reads | 0.145 |
| late-scan race | 0.031 |

Actual exports from the closed Stage 1, 2 and 3 services imported into Stage 4. The gate
preserved 10, 13 and 11 exact cached status/body pairs respectively through re-export,
transfer and SIGKILL. The suite preserved old alias spellings, yanks and freezes, the
inherited historical floor and the Stage 3 scan and knowledge floor. The independent
Stage 1 wire transfer was healthy again in 0.460 seconds. The four restart
readiness measurements from the full battery were 0.473, 0.478, 0.506, 0.516 seconds.

## Dashboard

Chromium passed keyboard and mouse workflows at 390×844, 768×900 and 1440×900. The
36 screenshots include initial, invalid, populated, refreshed, forbidden and empty states.
The browser compared exact summary text and the first 50 rows with the API, exercised all
five filters and refresh, and observed no external request or document overflow. The visual
review checked focus, readable colors, table alignment and mobile containment. The documented
dashboard route worked with the API-seeded fleet. Screenshots are in `/srv/df/a/band-work/scratch/examiner/s4-b5e0ef4b96c9-screenshots/`.

## Supplied workload audit · O4.50 and O4.52

Each of the eight independently seeded `world_4` runs passed play and audit. The slowest
request was 0.246599 seconds (interrupted, largest),
within the 0.5-second engineering target.

| Configuration | Size | Seed | Days | Requests | Prior snapshots | Max request (s) | Wall (s) | 180-day projection (s) | Loss |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | Default | 8714137104130900523 | 90 | 13,359 | 37 | 0.046821 | 48.219 | 96.438 | 163,472,923 |
| Standard | Largest | 5730064615908482970 | 180 | 29,220 | 76 | 0.157316 | 112.344 | 112.344 | 554,860,076 |
| Shared | Default | 7989563805042510691 | 90 | 12,062 | 37 | 0.098045 | 41.731 | 83.461 | 315,982,848 |
| Shared | Largest | 7127061516133997711 | 180 | 28,921 | 76 | 0.144823 | 112.390 | 112.390 | 1,016,579,455 |
| Staggered | Default | 4685675430983862080 | 90 | 11,930 | 37 | 0.109003 | 40.625 | 81.249 | 210,681,780 |
| Staggered | Largest | 6875478654041032420 | 180 | 29,857 | 76 | 0.146665 | 114.864 | 114.864 | 1,140,187,086 |
| Interrupted | Default | 7619985070966591485 | 90 | 11,801 | 37 | 0.122852 | 40.566 | 81.133 | 303,965,015 |
| Interrupted | Largest | 6430072461929687491 | 180 | 32,806 | 76 | 0.246599 | 134.162 | 134.162 | 1,316,802,731 |

O4.52 evidence scope. The three isolated reports emitted no held score. Their generated
workload results are above.

## Offline · O4.51

The pinned fresh clone check exited 1 with the expected output.

```text
room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
1 problem(s)
```

Final-main Offline follows the closure record under O4.51 and O4.54.

## Quality and evidence

Ruff lint and format checks, mypy with `--check-untyped-defs`, dashboard JavaScript
syntax and 120 generated temporal histories passed. The temporal unit check included four
native exports and imports. The checkout was clean after the checks.

Logs and exit statuses are in `/srv/df/a/band-work/scratch/examiner/` with the prefixes `s4-b5e0ef4b96c9-`,
`s4-docker-b5e0ef4b96c9`, `s4-wire-b5e0ef4b96c9`, `s4-quality-b5e0ef4b96c9` and
`s4-offline-b5e0ef4b96c9`. No product finding is open. The post-acceptance fault comparison
is recorded separately.
