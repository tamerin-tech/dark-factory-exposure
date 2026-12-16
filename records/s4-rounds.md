# Exposure Stage 4 policy selection

The objective is reduction in total quarter loss after observed plan execution. Stage 4 continues simultaneous dependency and shared slot rules, uses current advisory revisions and scans, and treats currently accepted exposure risk as zero. The starting policy also excludes accepted exposures from required closures. A plan does not change installed state, so each mode bases later proposals on scans.

Each registered round used the supplied World to check daily execution, plan legality and loss through a component adapter. All runs completed with exit 0. The independent gate uses a packaged HTTP service, including historical knowledge reads and fresh pairs.

| Round | Candidate | Loss wins | Change in total loss | Prior score total | Candidate score total | Mean gain per quarter | Peak planner time | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Stage 3 winner with zero weight for accepted exposures | 16/16 | -10,549,999,305 | 0.0 | 1047.4 | 65.463 | 197.766 ms | Promote |
| 2 | Weight current risk relief by next-window distance | 9/16 | 1,333,315 | 1020.0 | 1023.8 | 0.238 | 344.243 ms | Retain Round 1 |
| 3 | Forecast daily relief through the next window, including due dates and acceptance expiry | 7/16 | 19,205,313 | 1070.1 | 1068.6 | -0.094 | 154.033 ms | Retain Round 1 and pin |

Round 2 won a majority of pairs and gained mean score, but increased total loss, so it did not pass the registered promotion rule. Both later rounds gained fewer than two mean paired quarter-score points. Lead confirmed the Round 1 pin at 15:16 UTC, ahead of the scheduled 16:04:37 UTC pin. Policy revision is `ac2ffbbfae19c690cc4a5a20c43aa63962410dce`.

## Paired runs

| Round | Profile | Size | Seed | Starting loss | Prior winner loss | Candidate loss | Prior score | Candidate score |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | standard | default | 186204037 | 184,925,085 | 184,925,085 | 74,750,727 | 0.0 | 59.6 |
| 1 | standard | default | 285110057 | 254,913,871 | 254,913,871 | 127,233,440 | 0.0 | 50.1 |
| 1 | standard | maximum | 601848521 | 2,150,228,966 | 2,150,228,966 | 891,302,224 | 0.0 | 58.5 |
| 1 | standard | maximum | 851157107 | 891,446,217 | 891,446,217 | 338,213,604 | 0.0 | 62.1 |
| 1 | shared | default | 133603171 | 348,942,221 | 348,942,221 | 170,713,365 | 0.0 | 51.1 |
| 1 | shared | default | 378675217 | 282,574,463 | 282,574,463 | 68,864,474 | 0.0 | 75.6 |
| 1 | shared | maximum | 613172597 | 1,502,986,258 | 1,502,986,258 | 356,070,880 | 0.0 | 76.3 |
| 1 | shared | maximum | 931896379 | 1,198,907,035 | 1,198,907,035 | 278,433,002 | 0.0 | 76.8 |
| 1 | staggered | default | 140639909 | 315,669,844 | 315,669,844 | 115,874,783 | 0.0 | 63.3 |
| 1 | staggered | default | 429006631 | 228,845,306 | 228,845,306 | 49,972,386 | 0.0 | 78.2 |
| 1 | staggered | maximum | 733009679 | 1,502,326,626 | 1,502,326,626 | 336,021,648 | 0.0 | 77.6 |
| 1 | staggered | maximum | 969013427 | 1,821,348,076 | 1,821,348,076 | 551,710,693 | 0.0 | 69.7 |
| 1 | interrupted | default | 226751069 | 508,693,374 | 508,693,374 | 212,312,797 | 0.0 | 58.3 |
| 1 | interrupted | default | 539719023 | 382,538,441 | 382,538,441 | 162,058,583 | 0.0 | 57.6 |
| 1 | interrupted | maximum | 754636301 | 1,644,514,746 | 1,644,514,746 | 544,282,926 | 0.0 | 66.9 |
| 1 | interrupted | maximum | 897561743 | 2,448,181,307 | 2,448,181,307 | 839,226,999 | 0.0 | 65.7 |
| 2 | standard | default | 120984997 | 216,808,807 | 92,201,616 | 93,812,157 | 57.5 | 56.7 |
| 2 | standard | default | 294770011 | 127,133,386 | 71,249,010 | 67,933,405 | 44.0 | 46.6 |
| 2 | standard | maximum | 632201431 | 907,843,451 | 352,078,228 | 354,235,090 | 61.2 | 61.0 |
| 2 | standard | maximum | 862751067 | 1,152,847,909 | 431,921,630 | 426,004,551 | 62.5 | 63.0 |
| 2 | shared | default | 152894189 | 320,737,288 | 97,664,583 | 96,367,534 | 69.5 | 70.0 |
| 2 | shared | default | 388736171 | 298,430,439 | 64,283,365 | 63,258,825 | 78.5 | 78.8 |
| 2 | shared | maximum | 667211137 | 1,582,522,592 | 476,601,982 | 467,511,914 | 69.9 | 70.5 |
| 2 | shared | maximum | 919600361 | 1,976,394,141 | 500,378,243 | 524,875,906 | 74.7 | 73.4 |
| 2 | staggered | default | 164533171 | 256,846,652 | 94,127,435 | 91,951,067 | 63.4 | 64.2 |
| 2 | staggered | default | 446071397 | 256,685,776 | 84,093,937 | 84,118,627 | 67.2 | 67.2 |
| 2 | staggered | maximum | 712972423 | 1,692,769,408 | 422,698,237 | 425,480,965 | 75.0 | 74.9 |
| 2 | staggered | maximum | 961000637 | 1,372,342,094 | 409,787,552 | 401,973,629 | 70.1 | 70.7 |
| 2 | interrupted | default | 228851659 | 414,983,558 | 167,680,484 | 169,179,634 | 59.6 | 59.2 |
| 2 | interrupted | default | 501319381 | 381,031,083 | 178,046,832 | 174,602,670 | 53.3 | 54.2 |
| 2 | interrupted | maximum | 772858381 | 2,169,750,967 | 766,688,556 | 780,838,803 | 64.7 | 64.0 |
| 2 | interrupted | maximum | 976003729 | 2,091,232,407 | 1,068,497,538 | 1,057,187,766 | 48.9 | 49.4 |
| 3 | standard | default | 112853227 | 251,958,077 | 99,181,279 | 99,820,863 | 60.6 | 60.4 |
| 3 | standard | default | 281609519 | 286,044,655 | 123,910,501 | 123,624,228 | 56.7 | 56.8 |
| 3 | standard | maximum | 643245643 | 1,297,237,804 | 414,578,860 | 415,787,840 | 68.0 | 67.9 |
| 3 | standard | maximum | 893044337 | 738,212,070 | 302,130,930 | 302,154,153 | 59.1 | 59.1 |
| 3 | shared | default | 173206337 | 375,097,057 | 95,776,356 | 93,907,631 | 74.5 | 75.0 |
| 3 | shared | default | 394112977 | 222,164,447 | 67,432,655 | 66,762,109 | 69.6 | 69.9 |
| 3 | shared | maximum | 680015653 | 1,557,362,272 | 555,165,981 | 561,873,070 | 64.4 | 63.9 |
| 3 | shared | maximum | 944796803 | 1,474,989,550 | 369,391,110 | 373,424,334 | 75.0 | 74.7 |
| 3 | staggered | default | 193702017 | 335,242,760 | 119,131,611 | 118,633,854 | 64.5 | 64.6 |
| 3 | staggered | default | 478047701 | 306,362,067 | 92,382,922 | 93,868,359 | 69.8 | 69.4 |
| 3 | staggered | maximum | 730961389 | 1,289,937,768 | 303,042,391 | 297,612,897 | 76.5 | 76.9 |
| 3 | staggered | maximum | 962644093 | 1,707,445,157 | 446,800,389 | 457,823,657 | 73.8 | 73.2 |
| 3 | interrupted | default | 239289421 | 230,704,831 | 85,531,694 | 84,182,633 | 62.9 | 63.5 |
| 3 | interrupted | default | 520496209 | 363,605,973 | 132,191,810 | 137,398,151 | 63.6 | 62.2 |
| 3 | interrupted | maximum | 788602513 | 1,653,934,235 | 542,259,475 | 538,399,629 | 67.2 | 67.4 |
| 3 | interrupted | maximum | 989936653 | 2,275,254,116 | 822,322,269 | 825,162,138 | 63.9 | 63.7 |

The three exact run logs and statuses are under `/srv/df/b/band-work/scratch/specialist/` with names `s4round1`, `s4round2` and `s4round3`. The pinned component checks use `s4pinned-check.log` and `s4pinned-check.status`.
