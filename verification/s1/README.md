# Stage 1 verification

The HTTP checks were written from the Stage 1 specification and the obligation ledger before inspection of the service. Stage 1 has no earlier export format to migrate. All fixtures are independent of the held quarters.

## Run the checks

From the repository root, with a freshly started service at the given HTTP origin:

```sh
python3 -B verification/s1/acceptance.py --url http://127.0.0.1:8080 --mode smoke
```

For the full battery, supply two distinct containers with independent storage. The first container is killed and started with the same writable layer. Its Docker ID must be the full ID.

```sh
python3 -B verification/s1/acceptance.py --url http://127.0.0.1:8080 \
  --peer-url http://127.0.0.1:8081 --container-id "$examiner_container_id" --mode full
```

Both modes reset the service and are intended for disposable verification instances. Add `--test` with a method name to reproduce one finding. Stage 1's smoke mode runs every contract test other than the fleet-capacity race and hard restart. The full battery adds those checks and compares imported state against the source instance.

The simulator entry point imports the supplied checker from the read-only materials. Run it with `--profile smoke` for a delivery check, then separately with `--profile default` and `--profile largest` for the gate. Choose the seed independently of production development inputs.

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s1/simulate.py \
  --url http://127.0.0.1:8080 --test-materials /srv/df/a/starfield-buildathon-2026 \
  --profile default --seed "$examiner_seed"
```

The simulator independently replays the optional §14 policy on the same generated quarter to report its loss. The candidate's loss is measured after its plan is carried out. Timing excludes baseline replay, with the generated volume, slowest request, and projection to 180 days recorded in JSON.

The planner-only comparison uses `compare_policies.py` with an archived exact planner revision, the same `--test-materials` argument and a master seed drawn after the pin. It calls each selector without editing the archive, checks legal outputs and input immutability, and compares each observed baseline loss with the independent §14 reference. HTTP timing is measured in the service gate.

## Evidence map

| Contract | Verification |
| --- | --- |
| O1.1–O1.3, O1.11, O1.13–O1.23 | Dependency/provenance review, documented Docker run from a fresh cache, nondefault port, isolated network, 2 CPUs and 3 GiB, 50 requests in flight, maximum specified fleet volume, hard restart |
| O1.4–O1.10, O1.24–O1.28 | Exact state across scans, changes, plans and retries, window and numeric-version rules, must-fill including zero-severity exposures, exact deadline arithmetic, stale requests and highest accepted day |
| O1.12, O1.29–O1.63 | Unknown references, independent invalid types and members at every body depth, identifier patterns and length bounds, reset atomicity, request precedence, every caller class, scoped reads and rotated credentials |
| O1.64–O1.111 | Release, advisory, deployment and plan response shapes, scan replacement, open and close events, deadline bands, overlap and zero weight, cursor boundaries and page sizes, summary recomputation, generated simulator |
| O1.112, O1.124 | Generated simulator loss and §14 baseline comparison |
| O1.113–O1.119 | Required keys on every mutation, key boundaries, independent caller scope, replay after rotation and later accepted days, preserved refusals, equal-key concurrency, SIGKILL and restart |
| O1.120–O1.123 | Cross-instance export/import, response replay, rejected foreign data, comparison after identical future requests |
| O1.125–O1.127, O1.129 | Fresh-clone isolated suite and weighted report, both supplied simulator sizes, exact offline CLI output, held result as reported by the harness |

The capacity case creates 3,000 releases, 600 advisories, 100 packages, 300 deployments and 20 teams. Each deployment reports 30 packages, leaving 54,000 open exposures. Two rounds send 50 simultaneous plan requests against the same key. The first checks duplicate replies and a single effect. The second checks that the accepted body wins and the competing body receives `idempotency_key_reuse`.

Stage 1 §4 orders valid path references ahead of body validation and body validation ahead of key reuse. §12 protects successful responses and well-formed state refusals from subsequent state and time changes. The battery pairs competing failures to distinguish those steps. For plan eligibility, the battery asks whether another legal upgrade would close an open exposure whenever slots remain. Perfect quarter optimization is outside that invariant.
