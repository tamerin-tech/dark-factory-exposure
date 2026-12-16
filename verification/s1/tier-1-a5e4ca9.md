# Stage 1 delivery verification

Tier 1 passed for main revision `a5e4ca913962bc4280c0654771961c9c9392f069` and Stage 1 tree `1bfbb3022ba3e064c0194577992456619ea36ae2`. Both commands ran against a new detached clone at `/srv/df/b/band-work/scratch/examiner/s1-t1-a5e4ca9`. The checkout was clean and the Stage 1 tree matched the delivery's stated tree.

## Named host checker

From `/srv/df/b/starfield-buildathon-2026`, with bytecode writes disabled and the heavy lock held:

```sh
.venv/bin/python -m harness run --track exposure --mode host \
  --build /srv/df/b/band-work/scratch/examiner/s1-t1-a5e4ca9/stage-1 \
  --implementation-stage 1 --stages 1 --out /srv/df/b/band-work/checks/s1-examiner-t1-a5e4ca9 \
  --health-timeout 30
```

Exit 0 in 2.387 seconds. Exact summary:

```text
  stage 1: pass  (log: /srv/df/b/band-work/checks/s1-examiner-t1-a5e4ca9/stage-1.log)
highest contiguous stage: 1
```

`report.json` lists 8 collected, 8 passed, one file, weighted file pass rate 1.0, and zero errors, leaks or fabrications. The pytest log warns that the read-only task-material tree refused its cache write. It printed no additional requirements for the obligations ledger.

## Independent HTTP smoke battery

```sh
.venv/bin/python /srv/df/b/band-work/scratch/examiner/s1-t1-a5e4ca9/verification/s1/container_gate.py \
  --tier 1 --stage-directory /srv/df/b/band-work/scratch/examiner/s1-t1-a5e4ca9/stage-1 \
  --probe-python python
```

Exit 0. Thirteen checks passed and the baseline-specific check was skipped by design in the candidate smoke mode. The Docker run used an internal network with zero IPv4 default routes, 2 vCPU and 3 GiB. Initial health took 0.579 seconds. Two hard restarts reached health in 0.423 and 0.420 seconds. The slowest ordinary request was a plan at 0.053029 seconds. Reset and import peaked at 0.007769 and 0.005095 seconds. Live results verified both replay after an early path refusal and the smoke-level 50-way race.

The exact isolated gate, documented commands, full capacity, paired simulators and post-acceptance fault checks are recorded separately under H1.7–9 and H1.14.
