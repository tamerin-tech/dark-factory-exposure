# Stage 3 independent verification

Use disposable Stage 3, Stage 2 and Stage 1 containers. The suites reset their state.

```sh
python3 -B verification/s3/http_suite.py http://127.0.0.1:18083 \
  --stage1-url http://127.0.0.1:18081 --stage2-url http://127.0.0.1:18082
python3 -B verification/s3/http_suite.py http://127.0.0.1:18083 \
  --stage1-url http://127.0.0.1:18081 --stage2-url http://127.0.0.1:18082 \
  --group full --container review-exposure-s3 --import-url http://127.0.0.1:18084
python3 -B verification/s3/http_suite.py http://127.0.0.1:18085 --baseline
python3 -B verification/s3/http_suite.py http://127.0.0.1:18083 --legacy 1 --group full
python3 -B verification/s3/http_suite.py http://127.0.0.1:18083 --legacy 2 --group full \
  --stage1-url http://127.0.0.1:18081
```

The baseline command uses an instance with the starting policy selected. The frozen earlier suites compare through a view that removes the added release `requires` and exposure `via` fields. The Stage 1 view also removes the Stage 2 addition of `ecosystem: plain`. Stage 3-native cases verify the extra fields and compare the exact bytes of accepted and rejected replies independently of that view.

| Check | Coverage |
| --- | --- |
| `test_01` | Strict requirements shape at each depth, order, limits, unknown future packages, self/duplicate edges, version bounds, original spelling, and idempotency precedence. |
| `test_02` | Roots, multiple paths, cycles, unfulfilled installed edges, yanked installed releases, ecosystem separation, and historical provenance after a scan. |
| `test_03`–`test_05` | Outgoing and incoming constraints, original release spelling, missing requirements, unrelated existing breakage, grouped slots, freezes, and atomic bundles. |
| `test_06` | Fewest-upgrades bundle selection in the starting policy. |
| `test_07`–`test_08` | End-of-day state, same-day ordering, skipped days, exact independently computed risk, exploit and overdue boundaries, access, paging and very large days. |
| `test_09` | Native archive history, cross-instance transfer, rejected imports leaving state intact, hard recovery, and byte-exact historical replies. |
| `test_10` | Actual Stage 1 and Stage 2 archive bytes, successful and refused historical replies, Stage 2 history floor and preservation through another export. |
| `test_11` | A 50-way race over simultaneous plans, one effect, stable refusals, history and hard recovery. Full mode builds 180,000 exposures and 30-package bundles at every deployment within the declared capacity. |
| `test_12` | Exhaustive independent enumeration of a small graph with different feasible bundles and slot budgets. |

The browser surface reuses the Stage 2 keyboard, pointer and visual checks. The cold Stage 3 sample also verifies dependency provenance through the public API. Separate native HTTP cases exercise historical reads. All HTTP timings use the handoff's half-limit targets. The exact gate records the named harness, sample, quality and simulator results.

`run_gate.py` runs the independent HTTP and browser checks from the Stage 3 folder and both frozen predecessor directories. Tier 2 also runs the prior starting-policy checks, full-volume battery and supplied simulator. It takes a screenshot directory, the allowed simulator directory and one `--seed-group PROFILE:DEFAULT_A:DEFAULT_B:MAXIMUM` for each of `standard`, `shared` and `staggered`. Use distinct seeds selected after pin. Run it with the harness venv's Python under the heavy lock.
