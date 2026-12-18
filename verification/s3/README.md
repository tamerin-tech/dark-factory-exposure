# Stage 3 independent verification

The suite reuses the compatible Stage 1 and Stage 2 probes and adds Stage 3 release requirements, graph ancestry, exact dependency-plan rules and historical snapshots. The plan oracle enumerates final states in small synthetic fleets, including legal residual bundles. It does not import the planner.

```sh
python verification/s3/gate.py smoke STAGE3_IMAGE STAGE1_IMAGE STAGE2_IMAGE
python verification/s3/gate.py full STAGE3_IMAGE STAGE1_IMAGE STAGE2_IMAGE --screenshots SCREENSHOT_DIRECTORY
```

Use the task Python environment for Playwright and Chromium. Build each image from its own stage directory. The harness uses disposable resource-limited containers with internal networks. Full verification exercises exact concurrent plan and history requests at 180,000 exposures, direct transfer from both earlier services, distinct historical and current states, and same-container hard restart. The browser groups cover the continuing dashboard and the historical date and ancestry fields at three widths and in dark mode with reduced motion.

Validate the one-command demonstration with `gate.py sample --cwd STAGE3_DIRECTORY --container SERVICE_NAME -- DOCUMENTED_COMMAND`. The generated credential is captured in memory and kept out of output and screenshots.

After the pin, use `gate.py score STAGE3_IMAGE --simulator-dir ABSOLUTE_TEST_DIRECTORY --profile PROFILE --workload default --seed SEED_A --seed SEED_B` for each of standard, shared and staggered. Repeat each with `--workload largest` and a separate seed. Pair baseline and optimized on identical quarters and run the simulator's default final audit. The score is the supplied `held.quarter_score`.
