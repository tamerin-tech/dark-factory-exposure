# Run C: the operator's measurements (18 Dec 2026)

Every figure below comes from the JSON lines in `raw/`. Score per quarter as the kit's `held.quarter_score`:
100 x (starting-policy loss - loss) / starting-policy loss, both played on the same seeded quarter against the
unmodified stage folder in Docker (2 CPUs, 3 GiB). No quarter failed its audit in any set.

## Fresh seeds 1218001 to 1218004 (run C)

Seeds chosen by the operator on 18 Dec before run C's result existed; the band never saw them. Queue: `fresh.json`.

| Stage | Quarters | Mean score | Lowest | Highest | By profile |
|---|---:|---:|---:|---:|---|
| 1 | 4 | 56.1 | 52.2 | 58.4 | standard 56.1 |
| 2 | 4 | 67.8 | 62.6 | 76.4 | standard 67.8 |
| 3 | 12 | 73.2 | 58.3 | 80.1 | shared 75.0, staggered 77.1, standard 67.5 |
| 4 | 16 | 67.3 | 53.4 | 77.0 | interrupted 65.4, shared 69.8, staggered 71.3, standard 62.6 |

Weighted by stage (N/10): **68.0**.

## The same fresh seeds, earlier run B (branch `run-b`)

For comparison: the previous run's stage folders on the identical quarters.

| Stage | Quarters | Mean score | Lowest | Highest | By profile |
|---|---:|---:|---:|---:|---|
| 1 | 4 | 53.7 | 51.8 | 56.0 | standard 53.7 |
| 2 | 4 | 66.8 | 61.6 | 76.2 | standard 66.8 |
| 3 | 12 | 72.4 | 56.0 | 79.6 | shared 74.7, staggered 76.5, standard 66.1 |
| 4 | 16 | 67.4 | 50.3 | 75.8 | interrupted 66.6, shared 71.4, staggered 70.9, standard 60.8 |

Weighted by stage (N/10): **67.4**.

Run C has the lower loss on 4 of 4 quarters at stage 1, 4 of 4 quarters at stage 2, 10 of 12 quarters at stage 3, 9 of 16 quarters at stage 4.

## Fixed set: seeds 1216001 to 1216003 and the cross-check seeds (run C)

The set every run of this factory has been measured on (37 quarters). Queues: `score.json`, `xcheck.json`.

| Stage | Quarters | Mean score | Lowest | Highest | By profile |
|---|---:|---:|---:|---:|---|
| 1 | 3 | 50.0 | 45.1 | 55.8 | standard 50.0 |
| 2 | 3 | 60.3 | 55.4 | 63.8 | standard 60.3 |
| 3 | 9 | 67.7 | 51.5 | 78.9 | shared 69.0, staggered 71.4, standard 62.7 |
| 4 | 22 | 63.6 | 44.4 | 78.4 | interrupted 64.0, shared 66.8, staggered 67.2, standard 57.6 |

Weighted by stage (N/10): **62.8**.

## Largest size and slower machines

180 days, 300 deployments, seed 1216011, measured alone on the real disk (`latency.json`, `raw/run-c-latency.jsonl`).

| Stage | CPUs | Profile | Loss | Slowest request (s) | Audit |
|---|---|---|---:|---:|---|
| 4 | 2 | interrupted | 537,148,042 | 0.19 | passed |
| 4 | 2 | shared | 449,563,160 | 0.17 | passed |
| 4 | 2 | staggered | 318,886,466 | 0.17 | passed |
| 4 | 2 | standard | 212,594,026 | 0.13 | passed |
| 4 | 1 | interrupted | 537,148,042 | 0.21 | passed |
| 4 | 1 | shared | 449,563,160 | 0.23 | passed |
| 4 | 1 | staggered | 318,886,466 | 0.23 | passed |
| 4 | 1 | standard | 212,594,026 | 0.28 | passed |
| 4 | 0.5 | interrupted | 537,148,042 | 0.25 | passed |
| 4 | 0.5 | shared | 449,563,160 | 0.24 | passed |
| 4 | 0.5 | staggered | 318,886,466 | 0.23 | passed |
| 4 | 0.5 | standard | 212,594,026 | 0.13 | passed |
| 3 | 2 | shared | 301,663,240 | 0.19 | passed |
| 3 | 2 | staggered | 187,491,193 | 0.17 | passed |
| 3 | 2 | standard | 170,046,079 | 0.20 | passed |
| 3 | 0.5 | shared | 301,663,240 | 0.24 | passed |
| 3 | 0.5 | staggered | 187,491,193 | 0.21 | passed |
| 3 | 0.5 | standard | 170,046,079 | 0.15 | passed |
| 2 | 0.5 | standard | 50,912,126 | 0.24 | passed |
| 1 | 0.5 | standard | 92,037,479 | 0.17 | passed |

Slowest request overall: **0.28 s** (limit 1 s). The loss is identical at every CPU cap and on both machines: yes.

## Further seeds

357 more default-size quarters with the shipped planner (`raw/run-c-more-seeds.jsonl`), played to look for a broken quarter or a slow request, not for a score: audits passed 357 of 357; slowest request 0.15 s.

## Totals

527 quarters played against run C's four stage folders; failed audits: 0; slowest request anywhere: 0.28 s.
