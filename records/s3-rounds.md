# Exposure Stage 3 policy selection

The objective is the reduction in total post-plan exposure weight across a quarter. Stage 3 adds simultaneous dependency constraints. The selected policy evaluates the risk effect of a closing release with its support upgrades and ranks the net reduction per slot. It then completes any legal remaining closures through the exact starting-policy walk and bundle search. The starting policy ranks individual exposure weights, walks legal single upgrades and then chooses a smallest legal repair for the first feasible exposure.

The initial Round 1 run stopped after seven pairs when the starting policy exceeded the planner latency margin on a maximum-size Shared quarter. Behavior-preserving singleton filtering and caching of identical dependency and slot states allowed a full retry. The evidence below uses the complete retry and the later registered rounds. All four comparison commands exited 0. Tests through the component adapter use World legality and loss. The independent gate checks the same behavior through the delivered HTTP service.

| Round | Candidate | Loss wins | Prior score total | Candidate score total | Mean gain per quarter | Candidate peak | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Stage 2 winner with legal dependency repairs | 12/12 | 0.0 | 788.3 | 65.692 | 44.901 ms | Promote |
| 2 | Alternatives when a preferred target cannot be repaired | 8/12 | 845.9 | 871.7 | 2.150 | 132.625 ms | Promote |
| 3 | Whole-bundle net gain per slot | 9/12 | 884.8 | 894.8 | 0.833 | 206.230 ms | Promote |
| 4 | Repair later offers against the active plan | 4/12 | 886.5 | 884.2 | -0.192 | 255.635 ms | Retain Round 3 and pin |

Rounds 3 and 4 each gained fewer than 2 mean paired quarter-score points. Lead directed the Round 3 pin at 13:34 UTC, before the scheduled 13:50:09 UTC pin. Stage 3 shipping uses the pinned policy and the selectable exact starting policy.

## Paired runs

| Round | Profile | Size | Seed | Starting loss | Prior winner loss | Candidate loss | Prior score | Candidate score |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | standard | default | 112456731 | 172,783,354 | 172,783,354 | 87,559,464 | 0.0 | 49.3 |
| 1 | standard | default | 256813995 | 195,583,907 | 195,583,907 | 91,792,061 | 0.0 | 53.1 |
| 1 | standard | maximum | 617042823 | 1,109,168,903 | 1,109,168,903 | 351,615,323 | 0.0 | 68.3 |
| 1 | standard | maximum | 896070301 | 1,083,096,234 | 1,083,096,234 | 523,892,996 | 0.0 | 51.6 |
| 1 | shared | default | 156487329 | 252,587,870 | 252,587,870 | 79,626,281 | 0.0 | 68.5 |
| 1 | shared | default | 308094973 | 228,664,411 | 228,664,411 | 68,003,477 | 0.0 | 70.3 |
| 1 | shared | maximum | 703621579 | 1,482,288,236 | 1,482,288,236 | 390,205,703 | 0.0 | 73.7 |
| 1 | shared | maximum | 953864029 | 1,336,101,004 | 1,336,101,004 | 435,061,475 | 0.0 | 67.4 |
| 1 | staggered | default | 195801311 | 244,904,854 | 244,904,854 | 88,621,118 | 0.0 | 63.8 |
| 1 | staggered | default | 389230741 | 252,908,341 | 252,908,341 | 65,807,525 | 0.0 | 74.0 |
| 1 | staggered | maximum | 784523839 | 1,425,351,304 | 1,425,351,304 | 316,560,067 | 0.0 | 77.8 |
| 1 | staggered | maximum | 991018219 | 1,750,046,471 | 1,750,046,471 | 516,083,237 | 0.0 | 70.5 |
| 2 | standard | default | 128033419 | 191,660,661 | 83,368,768 | 88,031,127 | 56.5 | 54.1 |
| 2 | standard | default | 267540193 | 249,870,740 | 91,237,818 | 92,379,184 | 63.5 | 63.0 |
| 2 | standard | maximum | 624805421 | 879,522,184 | 222,045,232 | 228,551,712 | 74.8 | 74.0 |
| 2 | standard | maximum | 839175297 | 723,032,549 | 226,565,879 | 231,096,780 | 68.7 | 68.0 |
| 2 | shared | default | 143789239 | 294,538,921 | 109,288,786 | 81,121,746 | 62.9 | 72.5 |
| 2 | shared | default | 350901723 | 306,105,984 | 92,955,556 | 88,723,786 | 69.6 | 71.0 |
| 2 | shared | maximum | 726325981 | 1,114,542,466 | 212,555,376 | 174,153,509 | 80.9 | 84.4 |
| 2 | shared | maximum | 947098379 | 2,366,622,769 | 632,559,448 | 609,047,415 | 73.3 | 74.3 |
| 2 | staggered | default | 176528843 | 294,486,463 | 87,060,344 | 68,611,509 | 70.4 | 76.7 |
| 2 | staggered | default | 410752961 | 689,431,845 | 160,274,511 | 142,165,268 | 76.8 | 79.4 |
| 2 | staggered | maximum | 765053007 | 1,300,927,129 | 406,820,801 | 354,034,483 | 68.7 | 72.8 |
| 2 | staggered | maximum | 981032671 | 1,347,095,450 | 272,697,363 | 249,838,016 | 79.8 | 81.5 |
| 3 | standard | default | 116197051 | 177,166,500 | 84,473,555 | 81,030,940 | 52.3 | 54.3 |
| 3 | standard | default | 286230771 | 108,884,651 | 43,300,199 | 39,193,503 | 60.2 | 64.0 |
| 3 | standard | maximum | 648075877 | 817,513,697 | 259,212,213 | 255,659,496 | 68.3 | 68.7 |
| 3 | standard | maximum | 868458709 | 1,180,822,875 | 324,609,386 | 314,225,588 | 72.5 | 73.4 |
| 3 | shared | default | 160571249 | 286,263,097 | 64,229,296 | 66,768,428 | 77.6 | 76.7 |
| 3 | shared | default | 372786101 | 450,982,333 | 71,505,047 | 71,465,971 | 84.1 | 84.2 |
| 3 | shared | maximum | 750853977 | 1,114,562,230 | 357,100,738 | 350,121,600 | 68.0 | 68.6 |
| 3 | shared | maximum | 906515313 | 1,422,610,230 | 274,270,264 | 282,313,509 | 80.7 | 80.2 |
| 3 | staggered | default | 192618379 | 303,554,621 | 45,361,633 | 43,560,514 | 85.1 | 85.6 |
| 3 | staggered | default | 438856279 | 307,660,559 | 63,366,319 | 56,863,421 | 79.4 | 81.5 |
| 3 | staggered | maximum | 801795761 | 1,387,467,654 | 214,063,484 | 217,964,576 | 84.6 | 84.3 |
| 3 | staggered | maximum | 995738343 | 1,989,356,811 | 557,412,628 | 531,479,626 | 72.0 | 73.3 |
| 4 | standard | default | 137021567 | 260,791,742 | 100,056,515 | 103,406,024 | 61.6 | 60.3 |
| 4 | standard | default | 298513211 | 145,084,120 | 40,696,000 | 41,599,895 | 72.0 | 71.3 |
| 4 | standard | maximum | 654077003 | 1,364,211,956 | 473,193,966 | 472,537,845 | 65.3 | 65.4 |
| 4 | standard | maximum | 872125187 | 646,720,220 | 205,202,267 | 207,286,960 | 68.3 | 67.9 |
| 4 | shared | default | 169629563 | 206,847,433 | 46,772,185 | 46,884,745 | 77.4 | 77.3 |
| 4 | shared | default | 383842237 | 377,936,161 | 105,578,862 | 105,781,386 | 72.1 | 72.0 |
| 4 | shared | maximum | 743603129 | 1,902,688,586 | 506,300,263 | 512,448,968 | 73.4 | 73.1 |
| 4 | shared | maximum | 917663443 | 1,647,533,555 | 408,739,943 | 409,513,803 | 75.2 | 75.1 |
| 4 | staggered | default | 218120417 | 283,022,907 | 59,173,048 | 58,937,962 | 79.1 | 79.2 |
| 4 | staggered | default | 451822369 | 232,627,675 | 32,100,430 | 32,223,260 | 86.2 | 86.1 |
| 4 | staggered | maximum | 811307543 | 1,502,144,837 | 375,368,094 | 368,286,338 | 75.0 | 75.5 |
| 4 | staggered | maximum | 995398601 | 1,065,373,837 | 203,180,741 | 202,373,590 | 80.9 | 81.0 |

Evidence is in the Specialist scratch directory `/srv/df/b/band-work/scratch/specialist/`, in the `s3round1isolated`, `s3round2`, `s3round3` and `s3round4` log and status files. The selected policy delivery is `07f8cc9e6f625ac8c68deff945ca9b8b73fc0ddd`.
