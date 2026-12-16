# Stage 4 independent verification

`http_suite.py` drives disposable services through HTTP. The suite resets the current service and any predecessor donors it uses.

| Tests | Evidence |
| --- | --- |
| 01–03 | Advisory update and withdrawal records, validation, retry precedence, late exploitation dates and the knowledge cutoff. |
| 04–05, 11 | Effective scan days, 14-day limit, same-day acceptance order, distinct known and effective timelines, historical filters and authorization. |
| 06–07, 12 | Accepted risk through expiry and reopening, exact starting-policy omission and legal dependency support, grouped slots, and failed execution followed by a real scan. |
| 08–10, 13 | Native and genuine Stage 1–3 transfers, byte-exact replies after restart, separate import floors and a 50-way acceptance race. |
| 14 | 54,000 scans over 180 days, 300 deployments, 600 advisories, 3,000 releases and 50 requests in flight. Known and reconstructed historical views are compared against separate expected exposure counts. A native archive preserves both views. |

`run_gate.py` starts isolated Docker services with 2 vCPU, 3 GiB and no runtime external network. Set `--stage1-directory` through `--stage4-directory` to the four stage folders in the exact detached clone. Tier 1 runs the smoke battery and a desktop keyboard check. Tier 2 runs the complete HTTP and browser batteries with `--screenshots` and pairs the selectable starting policy with the candidate using `quarter.py`. `--phase contracts` and `--phase workloads` allow separate locked runs. Both phases are required for acceptance. A focused recheck selects methods using `--select Contract.TEST`.

For Tier 2 workloads, give the permitted simulator directory and one `--seed-group PROFILE:DEFAULT_A:DEFAULT_B:MAXIMUM` for each of `standard`, `shared`, `staggered` and `interrupted`. Use distinct seeds chosen after pin. The log preserves raw losses, peak request times, the audit for each individual run, and the paired scores. A failed audit still allows the other runs to finish and makes the workload command fail.

`documented_gate.py` runs the literal build, start, sample and test commands in the Stage 4 folder with a fresh Docker cache. Supply paths for the quality-tool binaries, scratch and screenshots. Its deadline is an absolute Unix timestamp. The sample browser check compares the dashboard to live API reads and verifies that an advisory amendment and a risk acceptance are observable.

Run the supplied isolated splits and offline check separately as specified in the handoff. The independent runner uses the task-materials virtual environment under the heavy lock with Python bytecode writes disabled.
