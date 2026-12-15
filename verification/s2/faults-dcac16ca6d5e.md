# Stage 2 post-acceptance fault comparison

The decision accepting `dcac16ca6d5ee667c2c7d4d5d7f0f1da3d118a3b` was committed at `79f0294c2ddda33243a30780a114f09cd3c8aa5d` before fault seeding. Four fresh throwaway copies ran sequentially under the heavy lock. The complete detached run took about 48 seconds and exited 0.

| Fault and obligation | Isolated change | Independent observation | Shipped suites 1 and 2 |
| --- | --- | --- | --- |
| F1 · O2.33 | Break wren pre-release build-metadata aliases by adding their original text to the equality key | `test_aliases_and_literal_spelling` received 201 for the equivalent second release, where 409 was due | 8/8, 12/12 |
| F2 · O2.67 and O2.68 | Make the end of a freeze exclusive | `test_grouped_slots_yanks_and_freezes` received a heron upgrade for `d1` on the last day of its overlapping freeze | 8/8, 12/12 |
| F3 · O2.61 | Keep a yanked release eligible for the plan on the yank day | `test_default_ecosystem` received an upgrade to a release yanked that day, where zero upgrades were possible | 8/8, 11/12 |
| F4 · O2.86 | Give `overdue` display precedence over `exploited` | Dashboard keyboard smoke saw `overdue` where the literal required text was `exploited` | 8/8, 12/12 |

The independent checks caught all four faults with assertion failures. The shipped checks caught one fault. All four targeted cases passed on the accepted original.

The runner is `/srv/df/a/band-work/scratch/examiner/s2-faults-dcac16ca6d5e.sh`. It cloned the pinned revision separately for each mutation, ran suites 1 and 2 under `--mode isolated`, and started a disposable internal-network container to run the targeted API or browser check. The unchanged Stage 1 tree was the previous-build input. Per-fault shipped reports are in `/srv/df/a/band-work/checks/s2-examiner-fault-dcac16ca6d5e-{metadata,freeze,yank,dashboard}/report.json`.
