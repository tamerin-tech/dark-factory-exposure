# Stage 2 delivery verification

Tier 1 passed for main revision `17fa2f08b5089e226b5961047dfc7fdc216b20a7` and Stage 2 tree `6142dddad9c87cc4e94116d840ffdd4947880e54`. Both runs used a new detached clone at `/srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0`. Stage 1 still resolves to `1bfbb3022ba3e064c0194577992456619ea36ae2`. The protected root documents and mandates match the Stage 1 accepted revision.

## Named host suites

From `/srv/df/b/starfield-buildathon-2026`, under the heavy lock and with bytecode writes disabled:

```sh
.venv/bin/python -m harness run --track exposure --mode host \
  --build /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0/stage-2 \
  --implementation-stage 2 \
  --previous-build /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0/stage-1 \
  --stages 1 2 --out /srv/df/b/band-work/checks/s2-examiner-t1-17fa2f0 --health-timeout 30
```

Exited 0 in 6.296 seconds. Suite 1 passed 8/8 and suite 2 passed 12/12. Each weighted file pass rate was 1.0, with zero failures, errors, leaks or fabrications. Exact result lines:

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t1-17fa2f0/stage-1.log)
  stage 2: pass  (log: /srv/df/b/band-work/checks/s2-examiner-t1-17fa2f0/stage-2.log)
highest contiguous stage: 2
report: /srv/df/b/band-work/checks/s2-examiner-t1-17fa2f0/report.json
```

Both Pytest logs contain read-only task-material cache warnings. The named checker printed no new product obligations.

## Independent battery

```sh
.venv/bin/python /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0/verification/s2/run_gate.py \
  --tier 1 --stage-directory /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0/stage-2 \
  --previous-stage-directory /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0/stage-1 \
  --screenshots /srv/df/b/band-work/scratch/examiner/s2-t1-17fa2f0-screenshots
```

Exited 0. The Stage 2 native battery passed 8 applicable checks, including the exact Stage 1 import bytes and ten cached replies after hard restart. The Stage 1 regression battery passed 13 applicable checks on Stage 2. Each battery deferred its one baseline-only check for the starting-policy instance. The 1280 × 800 keyboard browser check passed, including exact large integers, token errors, ordered rows, recovery and a late response after the filter changed. Its screenshots are in the named scratch directory.

The service ran on an internal Docker network with zero IPv4 default routes, 2 vCPU and 3 GiB. First candidate health took 0.550 seconds and the slowest hard recovery took 0.427 seconds. The slowest ordinary request took 0.049489 seconds, including both 50-way mutation smoke races. Reset peaked at 0.010499 seconds and import at 0.007715 seconds.

The independent gate covers the full-scale, isolated and quality checks on Lead's separate close handoff.
