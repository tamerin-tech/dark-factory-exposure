# Stage 4 post-acceptance fault comparison

Accepted revision `b5e0ef4b96c9892e22a1eb985944e12653bc40b6`. The acceptance decision was
committed at `749726c248d187b041c3f09d5baadbdb3345483c` before any mutation ran. Four fresh
scratch clones ran under the heavy lock. The comparison finished in about 97 seconds and
exited 0.

| Fault and obligation | Isolated change | Independent result | Shipped suites 1, 2, 3, 4 |
| --- | --- | --- | --- |
| F1 · O4.27 | Shorten the late-scan window from 14 to 13 days | `test_late_scans_and_known_cutoffs` got 409 for a day-6 scan when the accepted day was 20. It expected 200. | 8/8, 12/12, 6/6, 5/6 |
| F2 · O4.33 | Ignore the accepted-request cutoff for `known` | `test_late_scans_and_known_cutoffs` found an exposure in the previously empty `as_of=5&known=10` view. Only a later accepted scan opened it. | 8/8, 12/12, 6/6, 5/6 |
| F3 · O4.13, O4.15–O4.16 | Always use the flag request's day as the exploitation day | `test_late_exploit_flag` got 200 for a `since` before publication. It expected 409. | 8/8, 12/12, 6/6, 4/6 |
| F4 · O4.39–O4.41 | Exclude the last day from an acceptance interval | `test_risk_acceptance_intervals` got `accepted_until: null` on day 12. It expected 12. | 8/8, 12/12, 6/6, 6/6 |

The independent suite caught all four injected faults. The shipped suites caught three.
All four independent cases passed on the accepted original.

The runner at `/srv/df/a/band-work/scratch/examiner/s4-faults-b5e0ef4b96c9.sh` used
an internal-network container for each independent test and repeated the three isolated
harness splits with unchanged previous builds. The harness reports are under
`/srv/df/a/band-work/checks/s4-examiner-fault-b5e0ef4b96c9-<fault>-<split>/report.json`.
The targeted test logs and exit statuses are under `/srv/df/a/band-work/scratch/examiner/`.
