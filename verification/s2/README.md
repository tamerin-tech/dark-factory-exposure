# Stage 2 independent verification

Use disposable services because these checks replace their state. Start a separate container of the accepted Stage 1 tree for migration. The baseline check takes an instance with the documented starting policy selected.

```sh
python3 -B verification/s2/http_suite.py http://127.0.0.1:18080 \
  --previous-url http://127.0.0.1:18081
python3 -B verification/s2/http_suite.py http://127.0.0.1:18080 \
  --previous-url http://127.0.0.1:18081 --group full --container review-exposure-s2
python3 -B verification/s2/http_suite.py http://127.0.0.1:18082 --baseline
python3 -B verification/s2/http_suite.py http://127.0.0.1:18080 --legacy \
  --group full --container review-exposure-s2 --import-url http://127.0.0.1:18083
python3 -B verification/s2/dashboard.py http://127.0.0.1:18080 \
  --screenshot-dir /path/to/disposable/screenshots
```

The browser command requires Python Playwright and Chromium. Keyboard testing uses actual Tab, Enter and select navigation at 1280, 768 and 360 CSS pixels, with a pointer pass at 1280. Credentials are generated per fixture and the input is masked in screenshots. The browser checks the initial, loading, populated, filtered, empty, refreshed, unknown-token and wrong-role states, plus exact integers above JavaScript's safe integer range. The gate also checks screenshots for contrast, alignment, overflow and a visible loading sign and runs the documented sample command separately.

The legacy mode runs the original Stage 1 cases through a narrow view that removes `ecosystem: plain` from package records for comparisons. The Stage 2-native cases independently require the new field. Migration sends the exact Stage 1 export bytes and compares accepted and refused historical response bytes, while requiring new reads to expose the ecosystem field.

| Check | Coverage |
| --- | --- |
| `Contract.test_01` | Same name in all four ecosystems, optional plain default, sort, alias spelling, filtered paging and access isolation. |
| `Contract.test_02` | Manual version order, equivalent spellings, exclusive ranges and positive boundaries of wren, heron and crane. |
| `Contract.test_03` | Isolated malformed versions, types and ecosystems at every public request depth that accepts them. |
| `Contract.test_04` and `test_05` | Grouped capacity, original release spelling, yank and freeze effects, inclusive overlapping freezes, ordered failures and idempotency. |
| `Contract.test_06` and `test_07` | New-format durability, exact migration bytes and historical effects after hard restart, rejected corrupt import, continuing changes. |
| `Contract.test_08` | The starting policy fills an existing group when the oldest available alternative would take a new slot. |
| `Contract.test_09` | Two 50-way duplicate/conflict races. Full mode includes 20 teams, 300 deployments, 100 packages, 3,000 releases, 600 advisories, 30 installed packages per deployment, 180 days and 180,000 open exposures. The plan must cover every remaining legal closer after the race. |

The API tests enforce the half-limit request margins from the handoff. The named isolated harness, clean sample load, paired simulator timing and seeded-fault results are recorded separately.

`run_gate.py` groups the independent checks against disposable Docker instances that use an internal network, 2 vCPU and 3 GiB. Give it the candidate and closed predecessor directories from the exact checkout. Tier 1 runs the API, migration, Stage 1 regression and desktop keyboard smoke checks. Tier 2 also runs the full-volume races, screenshots at all widths, cross-instance transfer and the starting-policy and paired simulator checks. Tier 2 requires a screenshot directory and the allowed simulator directory, plus two distinct `--seed` values and a distinct `--maximum-seed` chosen after pinning. Run it under the prescribed heavy lock with the harness environment's Python.
