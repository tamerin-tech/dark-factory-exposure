# Stage 3 verification

The suite was written from the three stage specifications and the obligation ledger, before inspecting the Stage 3 service. It reuses the Stage 1 and 2 HTTP and browser drivers and checks the new historical behavior independently.

## HTTP and browser

Use two disposable Stage 3 containers with independent writable layers, plus the exact earlier services.

```sh
python3 -B verification/s3/history_check.py --url http://127.0.0.1:8080 \
  --previous1-url http://127.0.0.1:8081 --previous2-url http://127.0.0.1:8082 \
  --peer-url http://127.0.0.1:8083 --container-id "$examiner_container_id" \
  --peer-container-id "$examiner_peer_container_id" --mode full
```

The full mode exercises both prior import paths, plus native Stage 3 transfer and SIGKILL with the same writable layer. It compares thirteen original Stage 2 HTTP status/body byte pairs through migration, Stage 3 re-export and restart. The Stage 3 history floor is checked after each transfer. Smoke mode needs only `--url`. `--test` selects a targeted Stage 3 case. Data on the endpoints is reset.

Earlier API tests use the prior-stage view of response fields. The native Stage 3 tests require the new `requires` and `via` keys. The Stage 2 dashboard test runs unchanged and uses real keyboard interaction and screenshots at three widths.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s2/dashboard_check.py \
  --url http://127.0.0.1:8080 --screenshots "$examiner_screenshots_dir"
```

## Supplied workloads

Run default and largest for `standard`, `shared` and `staggered`, with fresh seeds. The runner calls the supplied `World.play()` and `audit()`, which includes end-of-day reads.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s3/simulate.py \
  --url http://127.0.0.1:8080 --test-materials /srv/df/a/starfield-buildathon-2026 \
  --configuration shared --size largest --seed "$examiner_seed"
```

Record timing, slowest request and loss. The isolated harness runs suites 1 and 3 together with Stage 2 as its previous build, and suite 2 separately with Stage 1 as its previous build. Verify each suite's weighted file pass rate separately. Use the exact pinned clone for the two-line Offline check.

## Obligation evidence

| Contract | Independent proof |
| --- | --- |
| Inherited O1 and O2 | Previous HTTP and dashboard batteries, 50 concurrent requests at specified data capacity, current and earlier transfer and hard restart, strict output and scoped authorization |
| Requirements and releases | Member validation at each level, same-ecosystem range order, duplicate/self requirement, unknown targets, maximum length, exact preserved range spelling, retry precedence |
| Top-level attribution | Transitive and shared ancestors, sort and deduplication, an unsatisfied edge, canonical installed aliases, absent dependencies, cross-ecosystem isolation, and cycles both with and without a reachable root |
| Dependency-safe plans | Three-way simultaneous upgrades, two-way cycles, unavailable packages and unsafe versions, unrelated broken requirements, installed yanked dependencies, shared slots, and 32 exhaustive generated plan cases |
| Historical endpoints | Expected end of day after same-day close/reopen, same-day settings races, gaps, strict expiry and exploitation boundaries, exact arithmetic, scoped paging and filters. The capacity battery also sends 50 historical reads across two dates, checking 500-row pages and exact summaries |
| State transfer | Stage 1 and 2 exports from real earlier containers, preserved native response bytes, floor and later historical reads after Stage 3 re-export and SIGKILL |
| Gate and scoring | Two isolated runs with individual weighted rates for all three suites, six supplied audited workloads, Offline, and any held result emitted by the harness |

The small plan oracle enumerates every possible additional upgrade set of one deployment whenever the returned plan takes fewer slots than requested. For each candidate set it checks the final installed versions against requirements on or of upgraded packages, the cost of reused groups, and whether the set closes an open exposure.
