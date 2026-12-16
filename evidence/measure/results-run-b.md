# Run B (this repository, mandates v9), measured 16 Dec 2026

Stage folders unmodified; every quarter played over HTTP against a throwaway container. The starting policy was selected with the service's documented switch, `EXPOSURE_POLICY=baseline`.
Seeds 1216001 to 1216003 and 1216011 are ours; seeds 1, 101, 102, 104, 204, 304 and 404 are seeds for which other
public entries publish their starting-policy loss (ours equals theirs on 10 of 10 in run B, 9 of 10 in run A).

## Estimated score per quarter (shipped planner against the starting policy)

| Stage | Profile | Seed | Starting-policy loss | Shipped loss | Score | Audit |
|---|---|---:|---:|---:|---:|---|
| 1 | standard | 1216001 | 65,086,079 | 35,312,075 | 45.7 | passed |
| 1 | standard | 1216002 | 103,914,310 | 48,483,678 | 53.3 | passed |
| 1 | standard | 1216003 | 54,045,648 | 32,353,650 | 40.1 | passed |
| 2 | standard | 1216001 | 72,103,563 | 28,292,381 | 60.8 | passed |
| 2 | standard | 1216002 | 52,063,094 | 20,294,023 | 61.0 | passed |
| 2 | standard | 1216003 | 40,987,357 | 18,924,884 | 53.8 | passed |
| 3 | shared | 1216001 | 386,589,676 | 182,338,086 | 52.8 | passed |
| 3 | shared | 1216002 | 295,120,875 | 69,004,171 | 76.6 | passed |
| 3 | shared | 1216003 | 300,719,800 | 62,694,609 | 79.2 | passed |
| 3 | staggered | 1216001 | 354,238,809 | 134,890,898 | 61.9 | passed |
| 3 | staggered | 1216002 | 293,059,962 | 69,912,756 | 76.1 | passed |
| 3 | staggered | 1216003 | 298,178,651 | 64,532,245 | 78.4 | passed |
| 3 | standard | 1216001 | 290,163,857 | 139,538,329 | 51.9 | passed |
| 3 | standard | 1216002 | 216,180,246 | 73,475,690 | 66.0 | passed |
| 3 | standard | 1216003 | 193,252,084 | 64,799,564 | 66.5 | passed |
| 4 | interrupted | 101 | 330,483,372 | 121,345,585 | 63.3 | passed |
| 4 | interrupted | 102 | 511,163,313 | 115,827,094 | 77.3 | passed |
| 4 | interrupted | 404 | 496,268,136 | 204,132,829 | 58.9 | passed |
| 4 | interrupted | 1216001 | 483,549,876 | 281,732,010 | 41.7 | passed |
| 4 | interrupted | 1216002 | 328,983,179 | 111,318,445 | 66.2 | passed |
| 4 | interrupted | 1216003 | 373,974,579 | 103,011,698 | 72.5 | passed |
| 4 | shared | 101 | 308,743,487 | 104,656,041 | 66.1 | passed |
| 4 | shared | 204 | 292,830,621 | 66,083,975 | 77.4 | passed |
| 4 | shared | 1216001 | 455,921,839 | 246,349,980 | 46.0 | passed |
| 4 | shared | 1216002 | 314,409,808 | 90,940,675 | 71.1 | passed |
| 4 | shared | 1216003 | 339,166,848 | 80,203,062 | 76.4 | passed |
| 4 | staggered | 101 | 302,494,536 | 104,400,284 | 65.5 | passed |
| 4 | staggered | 304 | 270,797,856 | 77,031,928 | 71.6 | passed |
| 4 | staggered | 1216001 | 430,423,651 | 193,374,627 | 55.1 | passed |
| 4 | staggered | 1216002 | 316,822,652 | 95,594,286 | 69.8 | passed |
| 4 | staggered | 1216003 | 359,408,317 | 88,049,545 | 75.5 | passed |
| 4 | standard | 1 | 266,019,955 | 136,973,228 | 48.5 | passed |
| 4 | standard | 101 | 220,210,916 | 105,747,793 | 52.0 | passed |
| 4 | standard | 104 | 169,766,909 | 78,469,879 | 53.8 | passed |
| 4 | standard | 1216001 | 379,589,364 | 192,513,631 | 49.3 | passed |
| 4 | standard | 1216002 | 230,815,685 | 103,975,846 | 55.0 | passed |
| 4 | standard | 1216003 | 237,023,350 | 85,458,189 | 63.9 | passed |

## Estimated score per stage

| Stage | Quarters | Mean | Lowest | Highest | Weight |
|---|---:|---:|---:|---:|---:|
| 1 | 3 | 46.4 | 40.1 | 53.3 | 1/10 |
| 2 | 3 | 58.5 | 53.8 | 61.0 | 2/10 |
| 3 | 9 | 67.7 | 51.9 | 79.2 | 3/10 |
| 4 | 22 | 62.6 | 41.7 | 77.4 | 4/10 |

Weighted over the stages measured (stage N counts N): 61.7 of 100, before the organizers' full-mark cap and the hidden-check scaling.

## Slowest request (limit 1 s)

| Stage | Size | CPUs allowed | Profile | Seed | Requests | Slowest (s) | Over 0.5 s | Audit |
|---|---|---:|---|---:|---:|---:|---:|---|
| 1 | largest | 0.5 | standard | 1216011 | 10403 | 0.0291 | 0 | passed |
| 2 | largest | 0.5 | standard | 1216011 | 13371 | 0.0283 | 0 | passed |
| 3 | largest | 2 | shared | 1216011 | 23440 | 0.2086 | 0 | passed |
| 3 | largest | 2 | staggered | 1216011 | 23286 | 0.1575 | 0 | passed |
| 3 | largest | 2 | standard | 1216011 | 23786 | 0.1174 | 0 | passed |
| 3 | largest | 0.5 | shared | 1216011 | 23440 | 0.1949 | 0 | passed |
| 3 | largest | 0.5 | staggered | 1216011 | 23286 | 0.1704 | 0 | passed |
| 3 | largest | 0.5 | standard | 1216011 | 23786 | 0.1152 | 0 | passed |
| 4 | largest | 2 | interrupted | 1216011 | 26584 | 0.1587 | 0 | passed |
| 4 | largest | 2 | interrupted | 1216011 | 26584 | 0.15 | 0 | passed |
| 4 | largest | 2 | shared | 1216011 | 26771 | 0.1235 | 0 | passed |
| 4 | largest | 2 | shared | 1216011 | 26771 | 0.1305 | 0 | passed |
| 4 | largest | 2 | staggered | 1216011 | 27021 | 0.3042 | 0 | passed |
| 4 | largest | 2 | staggered | 1216011 | 27021 | 0.1271 | 0 | passed |
| 4 | largest | 2 | standard | 1216011 | 28481 | 0.083 | 0 | passed |
| 4 | largest | 2 | standard | 1216011 | 28481 | 0.0885 | 0 | passed |
| 4 | largest | 1 | interrupted | 1216011 | 26584 | 0.1626 | 0 | passed |
| 4 | largest | 1 | shared | 1216011 | 26771 | 0.1443 | 0 | passed |
| 4 | largest | 1 | staggered | 1216011 | 27021 | 0.1268 | 0 | passed |
| 4 | largest | 1 | standard | 1216011 | 28481 | 0.0918 | 0 | passed |
| 4 | largest | 0.5 | interrupted | 1216011 | 26584 | 0.2549 | 0 | passed |
| 4 | largest | 0.5 | shared | 1216011 | 26771 | 0.2048 | 0 | passed |
| 4 | largest | 0.5 | staggered | 1216011 | 27021 | 0.196 | 0 | passed |
| 4 | largest | 0.5 | standard | 1216011 | 28481 | 0.09 | 0 | passed |

Default-size quarters: 37 played, slowest request 0.3004 s (stage 3, standard, seed 1216001).

Quarters played: 98; failed audit or broke a rule: 0.
