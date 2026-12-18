# Stage 2 independent verification

The Stage 2 gate uses HTTP and browser interactions. It imports the checked-in Stage 1 verification suite and runs its continuing expectations against the Stage 2 service. A separate Stage 1 service supplies the actual migration export. The migration probe compares raw status and response body for each historical write and refusal before testing the current schemas.

Build each image from its own folder. Use the Python environment with Chromium and Playwright available.

```sh
python verification/s2/gate.py smoke STAGE2_IMAGE STAGE1_IMAGE
python verification/s2/gate.py full STAGE2_IMAGE STAGE1_IMAGE --screenshots SCREENSHOT_DIRECTORY
```

The runner starts resource-limited containers on separate internal networks and removes them at the end. Full verification covers 180,000 concurrent open exposures, 50-way write races, exact grouping and eligibility, hard restart and independent migration. The browser probe uses keyboard navigation, visual evidence at three widths, and dark mode with reduced motion. Review saved screenshots for visible focus, contrast, layout, readable figure explanations, period and read time, and due-day context.

Run the documented sample command on the clean service with `gate.py sample --cwd STAGE2_DIRECTORY DOCUMENTED_COMMAND` to verify its output and open the resulting dashboard. The probe captures the output in memory and excludes the generated credential from logs and screenshots.

Run `gate.py score STAGE2_IMAGE --simulator-dir ABSOLUTE_TEST_DIRECTORY --workload default --seed SEED_A --seed SEED_B` from the task environment after the candidate pin. Repeat with `--workload largest` and a separate seed. The simulator, its final audit and the scoring function run in place with the paired baseline and optimized policy.
