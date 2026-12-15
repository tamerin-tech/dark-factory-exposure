# Stage 3 post-acceptance fault comparison

Accepted revision `7198f7dea6026e7a3409e3abc9ea624ac0d49ba1`. The decision was committed at `2a9261d784ccc5d3e0ec7bfa464d1ab304a993f9` before fault seeding. Four fresh throwaway copies ran under the heavy lock. The detached run took about 62 seconds and exited 0.

| Fault and obligation | Isolated change | Independent observation | Shipped suites 1, 2, 3 |
| --- | --- | --- | --- |
| F1 · O3.12–O3.13 | Keep only the first root in each `via` list | `test_attribution_graphs` lost `runner` from the common package's expected two roots | 8/8, 12/12, 4/6 |
| F2 · O3.16 | Skip simultaneous bundle search when fewer than four slots remain | `test_coordinated_upgrade` found none of the three expected simultaneous upgrades in a legal three-slot case | 8/8, 12/12, 5/6 |
| F3 · O3.26 | Drop scans on the requested day from historical deployment records | `test_end_of_day` found different literal installed versions and scan day at the day-2 boundary | 8/8, 12/12, 5/6 |
| F4 · O3.6 | Allow a release to require its own package | `test_release_requirement_validation` observed 201 where 422 was required | 8/8, 12/12, 6/6 |

Independent checks caught all four faults. The shipped suites caught three. The targeted checks passed on the accepted original.

The runner `/srv/df/a/band-work/scratch/examiner/s3-faults-7198f7dea602.sh` made one private scratch clone per mutation. It ran the two isolated harness commands with the unchanged Stage 2 and Stage 1 previous builds, then exercised the affected API on a disposable internal-network container. Reports are at `/srv/df/a/band-work/checks/s3-examiner-fault-7198f7dea602-{via,bundle,history,requirement}-{1-3,2}/report.json`.
