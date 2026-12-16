# Run A (mandates v8, branch `run-a`), measured 16 Dec 2026

Stage folders unmodified; every quarter played over HTTP against a throwaway container. The starting policy was selected in the start command (run A has no start option for it).
Seeds 1216001 to 1216003 and 1216011 are ours; seeds 1, 101, 102, 104, 204, 304 and 404 are seeds for which other
public entries publish their starting-policy loss (ours equals theirs on 10 of 10 in run B, 9 of 10 in run A).

## Estimated score per quarter (shipped planner against the starting policy)

| Stage | Profile | Seed | Starting-policy loss | Shipped loss | Score | Audit |
|---|---|---:|---:|---:|---:|---|
| 1 | standard | 1216001 | 65,086,079 | 40,609,442 | 37.6 | passed |
| 1 | standard | 1216002 | 103,914,310 | 55,806,317 | 46.3 | passed |
| 1 | standard | 1216003 | 54,045,648 | 34,769,901 | 35.7 | passed |
| 2 | standard | 1216001 | 72,103,563 | 31,976,298 | 55.7 | passed |
| 2 | standard | 1216002 | 52,063,094 | 24,756,350 | 52.4 | passed |
| 2 | standard | 1216003 | 40,987,357 | 21,293,262 | 48.0 | passed |
| 3 | shared | 1216001 | 386,589,676 | 328,268,386 | 15.1 | passed |
| 3 | shared | 1216002 | 295,120,875 | 266,365,852 | 9.7 | passed |
| 3 | shared | 1216003 | 300,719,800 | 228,955,103 | 23.9 | passed |
| 3 | staggered | 1216001 | 354,238,809 | 307,022,452 | 13.3 | passed |
| 3 | staggered | 1216002 | 293,059,962 | 258,075,539 | 11.9 | passed |
| 3 | staggered | 1216003 | 298,178,651 | 236,069,554 | 20.8 | passed |
| 3 | standard | 1216001 | 290,163,857 | 242,554,582 | 16.4 | passed |
| 3 | standard | 1216002 | 216,180,246 | 185,997,442 | 14.0 | passed |
| 3 | standard | 1216003 | 193,252,084 | 130,530,817 | 32.5 | passed |
| 4 | interrupted | 101 | 330,483,372 | 271,750,136 | 17.8 | passed |
| 4 | interrupted | 102 | 511,163,313 | 414,737,900 | 18.9 | passed |
| 4 | interrupted | 404 | 496,671,453 | 423,748,033 | 14.7 | passed |
| 4 | interrupted | 1216001 | 483,549,876 | 441,764,950 | 8.6 | passed |
| 4 | interrupted | 1216002 | 328,983,179 | 284,379,367 | 13.6 | passed |
| 4 | interrupted | 1216003 | 373,974,579 | 278,356,036 | 25.6 | passed |
| 4 | shared | 101 | 308,743,487 | 259,566,646 | 15.9 | passed |
| 4 | shared | 204 | 292,830,621 | 191,014,022 | 34.8 | passed |
| 4 | shared | 1216001 | 455,921,839 | 409,175,195 | 10.3 | passed |
| 4 | shared | 1216002 | 314,409,808 | 270,487,641 | 14.0 | passed |
| 4 | shared | 1216003 | 339,166,848 | 273,342,031 | 19.4 | passed |
| 4 | staggered | 101 | 302,494,536 | 255,721,396 | 15.5 | passed |
| 4 | staggered | 304 | 270,797,856 | 212,851,055 | 21.4 | passed |
| 4 | staggered | 1216001 | 430,423,651 | 393,140,478 | 8.7 | passed |
| 4 | staggered | 1216002 | 316,822,652 | 270,948,427 | 14.5 | passed |
| 4 | staggered | 1216003 | 359,408,317 | 286,448,769 | 20.3 | passed |
| 4 | standard | 1 | 266,019,955 | 223,346,743 | 16.0 | passed |
| 4 | standard | 101 | 220,210,916 | 171,130,418 | 22.3 | passed |
| 4 | standard | 104 | 169,766,909 | 127,009,492 | 25.2 | passed |
| 4 | standard | 1216001 | 379,589,364 | 335,983,824 | 11.5 | passed |
| 4 | standard | 1216002 | 230,815,685 | 192,533,921 | 16.6 | passed |
| 4 | standard | 1216003 | 237,023,350 | 182,417,935 | 23.0 | passed |

## Estimated score per stage

| Stage | Quarters | Mean | Lowest | Highest | Weight |
|---|---:|---:|---:|---:|---:|
| 1 | 3 | 39.9 | 35.7 | 46.3 | 1/10 |
| 2 | 3 | 52.0 | 48.0 | 55.7 | 2/10 |
| 3 | 9 | 17.5 | 9.7 | 32.5 | 3/10 |
| 4 | 22 | 17.7 | 8.6 | 34.8 | 4/10 |

Weighted over the stages measured (stage N counts N): 26.7 of 100, before the organizers' full-mark cap and the hidden-check scaling.

## Slowest request (limit 1 s)

| Stage | Size | CPUs allowed | Profile | Seed | Requests | Slowest (s) | Over 0.5 s | Audit |
|---|---|---:|---|---:|---:|---:|---:|---|
| 1 | largest | 0.5 | standard | 1216011 | 10475 | 0.0475 | 0 | passed |
| 2 | largest | 0.5 | standard | 1216011 | 12645 | 0.023 | 0 | passed |
| 3 | largest | 2 | shared | 1216011 | 22679 | 0.2812 | 0 | passed |
| 3 | largest | 2 | staggered | 1216011 | 22874 | 0.1312 | 0 | passed |
| 3 | largest | 2 | standard | 1216011 | 22528 | 0.113 | 0 | passed |
| 3 | largest | 0.5 | shared | 1216011 | 22679 | 0.1962 | 0 | passed |
| 3 | largest | 0.5 | staggered | 1216011 | 22874 | 0.1333 | 0 | passed |
| 3 | largest | 0.5 | standard | 1216011 | 22528 | 0.0698 | 0 | passed |
| 4 | largest | 2 | interrupted | 1216011 | 26191 | 0.1775 | 0 | passed |
| 4 | largest | 2 | interrupted | 1216011 | 26191 | 0.2788 | 0 | passed |
| 4 | largest | 2 | shared | 1216011 | 26480 | 0.108 | 0 | passed |
| 4 | largest | 2 | shared | 1216011 | 26480 | 0.1878 | 0 | passed |
| 4 | largest | 2 | staggered | 1216011 | 26305 | 0.1589 | 0 | passed |
| 4 | largest | 2 | staggered | 1216011 | 26305 | 0.2649 | 0 | passed |
| 4 | largest | 2 | standard | 1216011 | 27844 | 0.0606 | 0 | passed |
| 4 | largest | 2 | standard | 1216011 | 27844 | 0.0943 | 0 | passed |
| 4 | largest | 1 | interrupted | 1216011 | 26191 | 0.2999 | 0 | passed |
| 4 | largest | 1 | shared | 1216011 | 26480 | 0.164 | 0 | passed |
| 4 | largest | 1 | staggered | 1216011 | 26305 | 0.2257 | 0 | passed |
| 4 | largest | 1 | standard | 1216011 | 27844 | 0.0757 | 0 | passed |
| 4 | largest | 0.5 | interrupted | 1216011 | 26191 | 0.1923 | 0 | passed |
| 4 | largest | 0.5 | shared | 1216011 | 26480 | 0.1864 | 0 | passed |
| 4 | largest | 0.5 | staggered | 1216011 | 26305 | 0.2616 | 0 | passed |
| 4 | largest | 0.5 | standard | 1216011 | 27844 | 0.1227 | 0 | passed |

Default-size quarters: 37 played, slowest request 0.1185 s (stage 3, shared, seed 1216001).

Quarters played: 98; failed audit or broke a rule: 0.
