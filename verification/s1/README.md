# Stage 1 independent verification

The HTTP suite is derived from the Stage 1 specification and the Lead's obligation ledger. It uses only public service routes and synthetic records. It never imports the service or reads its storage.

Run the fast groups against an expendable service at `http://127.0.0.1:PORT`:

```sh
python3 verification/s1/contract.py http://127.0.0.1:PORT --group smoke
```

Use `--group all` for the rest of the contract and the full-capacity concurrency and paging checks. Both commands replace all state on the target service. The restart check uses a named expendable Docker container and the same container disk. See `run_gate.py` for isolated startup, restart, simulator and score commands.

Against a built candidate image, use `python3 verification/s1/run_gate.py IMAGE --mode smoke` for tier 1 and `--mode full` for tier 2. The runner creates and removes its own containers and isolated networks.

For paired scores, run `run_gate.py IMAGE --mode score --simulator-dir ABSOLUTE_TEST_DIR --workload default --seed SEED_A --seed SEED_B` with the task environment's Python from the task material directory. Repeat with `--workload largest` and a separate seed. Choose seeds after the policy is pinned. The runner uses the supplied simulator and scoring function in place and prints a table with individual pair losses, elapsed times and peaks. A workload's paired total loss must meet the baseline.

Each group reports the assertion that failed, continues with the remaining independent groups, and exits nonzero on any failure. Request timings include the complete HTTP response. The gate applies 0.5 seconds to ordinary requests and 5 seconds to reset and import. Readiness is measured separately from container start.

Stage 1 has no earlier state version and no user-facing page. The suite checks state export and import between independent Stage 1 instances in addition to restart.
