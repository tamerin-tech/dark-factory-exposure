# Stage 4 independent verification

The Stage 4 checks use HTTP, Docker, Chromium and the supplied simulator. The exposure oracle orders writes by effective day and uses request acceptance order to resolve ties. To read a past knowledge window, it first restricts which accepted events it can use. The earlier Stage 1 state-transfer probe assumes any late scan is stale. Stage 4's native-recovery group covers the new late-scan boundary, accepted responses and historical state through export, import and hard restart.

```sh
python verification/s4/verify.py smoke STAGE4_IMAGE STAGE1_IMAGE STAGE2_IMAGE STAGE3_IMAGE
python verification/s4/verify.py full STAGE4_IMAGE STAGE1_IMAGE STAGE2_IMAGE STAGE3_IMAGE --screenshots ABSOLUTE_SCREENSHOT_DIRECTORY
```

Build each image from its complete stage directory. Use the task Python environment for Playwright and Chromium. Run builds and timed checks under the prescribed heavy lock. The suite starts disposable internal networks, tests direct migration from each frozen earlier image and checks both selectable planning policies. Full mode exercises 50 concurrent requests at 180,000 exposures, late historical changes, byte-exact replies and restart. Screenshots also cover the inherited dashboard behavior across three widths and desktop reduced motion in dark mode.

Use `verify.py sample --cwd STAGE4_DIRECTORY --container SERVICE_NAME -- DOCUMENTED_COMMAND` with the running container and the literal sample command. It captures the demonstration credential in memory, checks accepted exposure rows and compares a past day across knowledge windows.

Run the isolated supplied suites from a fresh clone checked out at the delivered full SHA. Use `exact_checks.py ABSOLUTE_CLONE FULL_CANDIDATE_SHA --materials ABSOLUTE_MATERIALS_ROOT --reports ABSOLUTE_CHECK_ROOT --run-id UNIQUE_RUN` under the heavy lock. The reports keep the required prior build for each suite partition. Use `--offline-only` for the final fresh main clone.

After the policy pin, draw fresh seeds and run the matching candidate image with both policies. The manifest contains two defaults and one largest quarter per profile. The largest interrupted quarter uses the shared bundle dimensions. The standard run covers every pair. `--profile PROFILE` selects one profile when diagnosing a failure.

```sh
python verification/s4/verify.py draw-seeds ABSOLUTE_MANIFEST --pin FULL_PIN_SHA
python verification/s4/verify.py score STAGE4_IMAGE --simulator-dir ABSOLUTE_TEST_DIRECTORY --manifest ABSOLUTE_MANIFEST
```

After an accepted verdict, use `faults.py EXACT_CLONE ABSOLUTE_SCRATCH ABSOLUTE_MATERIALS_ROOT ABSOLUTE_CHECK_ROOT --run-id UNIQUE_RUN` under the heavy lock. Each of the four comparisons uses its own throwaway copy and runs all four supplied suites.
