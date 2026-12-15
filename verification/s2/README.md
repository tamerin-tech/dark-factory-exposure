# Stage 2 verification

The suite was written from the Stage 1 and Stage 2 specifications and the obligation ledger before reviewing Stage 2 implementation. It uses the Stage 1 HTTP test driver and reruns the Stage 1 behavioral tests against Stage 2. That regression run projects out the ecosystem tags added to plain-package responses by Stage 2. The Stage 2 tests check the new tags directly and check original cached Stage 1 response bodies without projection.

## Run against disposable instances

Use two Stage 2 containers with independent writable layers, and a Stage 1 container built from the accepted earlier tree.

```sh
python3 -B verification/s2/api_check.py --url http://127.0.0.1:8080 \
  --previous-url http://127.0.0.1:8081 --peer-url http://127.0.0.1:8082 \
  --container-id "$examiner_container_id" --mode full
```

The complete Docker container ID is required for SIGKILL and restart on the same storage. `--mode smoke` needs only `--url`. Use `--test` to reproduce a specific Stage 2 case. Test cases reset their target services.

Use the supplied Python environment with Playwright and installed Chromium for the dashboard.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s2/dashboard_check.py \
  --url http://127.0.0.1:8080 --screenshots "$examiner_screenshots_dir"
```

The full dashboard run uses keyboard and mouse workflows at 390, 768 and 1,440 CSS pixels. It captures signed-out, invalid, populated, refreshed, rejected-after-success, and empty fleet states. It checks the first 50 rows, all four filters and the unfiltered view against fixture-backed HTTP data, verifies exact field text, blocks navigation and asset requests to other origins, and records document width and rendered colors for screenshot review. `--smoke` uses keyboard at 390 pixels.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s2/simulate.py \
  --url http://127.0.0.1:8080 --test-materials /srv/df/a/starfield-buildathon-2026 \
  --profile largest --seed "$examiner_seed"
```

Use both `default` and `largest` in the gate, with freshly selected seeds. The supplied `World` and `audit` check the service as the quarter plays. The runner also computes the loss of the optional Stage 2 starting policy on the same quarter.

## Obligation evidence

| Obligations | Independent proof |
| --- | --- |
| Inherited O1 obligations | Repeat the Stage 1 battery for plain, including invalid inputs, 50-way capacity races, restart, exposure lifecycle, expiry, pagination, authorization, retries, and state transfer. Use the Stage 2 cases for amended meaning |
| O2.3–O2.19 | Omitted ecosystem defaults, same-name ecosystem isolation, emitted tags, package and page ordering, canonical equality, and exact supplied version spelling |
| O2.20–O2.50 | Explicit adjacent ranges and grammar tables for all four ecosystems, including equality aliases, numeric and string ordering, unbounded ranges, epochs, suffixes, punctuation, maximum length, malformed text, and in-range scans |
| O2.51–O2.56 | Independent plain slots, one-slot group identity, distinct ecosystem groups, and underfilled plans including legal zero-weight upgrades |
| O2.57–O2.68 | Yank and freeze request validation, authorization, inclusive overlap, availability effects, canonical release lookup, duplicate and conflicting requests, retained cache and state after restart and transfer |
| O2.69–O2.71 | Export actual earlier service history, restore to the Stage 2 instance, compare migrated live shapes and exact cached responses, and continue from the exported day |
| O2.72–O2.87 | Offline-origin browser workflows with literal dashboard test IDs, authentication transitions, summary fields, filters, 50-row boundary, version and due spelling, and state precedence |
| O2.88–O2.94 | Documented reference policy comparison, both supplied simulator sizes, isolated suites 1 and 2, and exact offline diagnostics. Record emitted held results if present |

The grouped-slot proof uses a case where all eligible upgrades share one slot and the maximum is two. This makes the undersubscription rule observable without prescribing a policy when the budget is already full. The two-ecosystem case uses the same package name and release text in each ecosystem, with a one-slot budget.
