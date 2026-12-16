# Stage 1 independent verification

Run from the repository root against an expendable Stage 1 service. The tests replace its state, create per-case credentials and discard them.

```sh
python3 -B verification/s1/http_suite.py http://127.0.0.1:18080
python3 -B verification/s1/http_suite.py http://127.0.0.1:18080 --group smoke
python3 -B verification/s1/http_suite.py http://127.0.0.1:18080 --group full \
  --container review-exposure-s1 --import-url http://127.0.0.1:18081
```

The full command takes the name of the first container, without automatic removal, and the URL of a second disposable instance of the same build. The restart tests hard-kill and start the first container on its existing storage. For the selectable starting policy, start an instance with the documented baseline switch and run the contract command with `--baseline`.

| Check | Independent evidence |
| --- | --- |
| `Contract.test_01` | Reset and readiness, authentication and authorization matrix, ownership concealment. |
| `Contract.test_02` | Exposure open, retain, close, reopen; severity boundaries; risk at and after the due day. |
| `Contract.test_03` | Disjoint and unbounded ranges, feed before release, numeric order, maintenance windows, legal plan. |
| `Contract.test_04` | Authentication, role, path, body, repeated-key, stale-time and state precedence; repeat a refusal. |
| `Contract.test_05` | Caller-scoped keys, token rotation and old tokens, repeat across paths. |
| `Contract.test_06` | Fleet/team and deployment-specific exposure paging, simple string order and exact tail boundaries. |
| `Contract.test_07` | Exact large integer days, maximum-length IDs and version components, overlapping ranges, zero-weight closings. |
| `Contract.test_08` | Scan sort and replacement, inclusive range boundaries, risk and hand-derived loss over three days. |
| `Contract.test_09` | A valid keyed flag refused on a missing advisory replays that 404 after publication. |
| `FailureBattery.test_01` and `test_02` | Malformed bodies, isolated field mutations at every public input depth, reset atomicity. |
| `FailureBattery.test_03` | Cross-instance transfer, rejection of malformed exports, hard restart, accepted/refused key durability. |
| `FailureBattery.test_04` | 50 simultaneous requests, exact repeated replies and one effect under conflicting keys and bodies. Full mode uses every named capacity dimension. |
| `FailureBattery.test_05` | Independent starting-policy tie-break and oldest compatible release. |

The suite enforces the handoff's 0.5 s ordinary HTTP and 5 s reset/import margins and reports the slowest observed response by route. It checks public HTTP behavior without importing implementation modules. The isolated harness and supplied world run are separate gate evidence.

`container_gate.py --tier 1 --stage-directory <fresh-clone>/stage-1` builds disposable isolated instances and runs the contract and smoke battery. The full mode (`--tier 2`) requires the allowed simulator directory and three distinct seeds selected after pinning, via `--seed` twice and `--maximum-seed`. Run it using the harness environment's Python so that the supplied simulator's dependencies are available. Use `--probe-python` with the actual container's Python executable to verify network routes from inside its namespace. Docker's internal bridge does not publish the port on this host. The runner uses the container's internal address for the independent battery and checks that the network is internal and that CPU and memory caps are applied.
