# Stage 1 planner comparison

The planner at `3486c9844a82226e6028b11e37f08e7a7d2cd7f8` was compared using the supplied Stage 1 quarter generator. The master seed `4836664453812737349` was chosen after the revision was pinned. The detached run under the heavy lock exited 0.

| Profile | Generated seed | §14 loss | Weighted loss | §14 slowest planner call | Weighted slowest planner call | Weighted world time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 17917875728448212782 | 67,551,752 | 41,536,391 | 0.002258 s | 0.008100 s | 2.448 s |
| Largest | 2621981463307482735 | 195,688,182 | 110,032,983 | 0.009206 s | 0.010443 s | 7.175 s |
| Default | 14937138227244842992 | 73,838,826 | 42,803,038 | 0.008858 s | 0.008432 s | 2.550 s |
| Largest | 8862522435808544246 | 205,056,632 | 102,236,365 | 0.012352 s | 0.011831 s | 7.112 s |
| Default | 16972851709493981418 | 110,485,649 | 58,649,723 | 0.003082 s | 0.002442 s | 2.778 s |

The weighted planner reduced loss on 5 of 5 pairs and reduced total loss from 652,621,041 to 355,258,500, a 45.6% reduction. Both policies passed the plan legality, available-slot and input immutability checks on every simulated day. The shipped baseline selector produced the same loss as the separate §14 implementation in every pair.

For reproduction, archive `stage-1/planner.py` from the recorded revision and run:

```sh
/srv/df/a/starfield-buildathon-2026/.venv/bin/python -B verification/s1/compare_policies.py \
  --planner "$examiner_candidate_dir/stage-1/planner.py" \
  --test-materials /srv/df/a/starfield-buildathon-2026 --seed 4836664453812737349
```

The weighted selector qualifies under the registered planner comparison. The measured calls invoke the selectors directly through the simulator and preserve the exact planner archive. The integrated candidate still needs the HTTP gate to verify end-to-end behavior and timings.
