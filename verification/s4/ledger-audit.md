# Stage 4 ledger audit

Audited all 33 Stage 4 rows and 15 house rows against the four specs and the opening handoff. The ledger at `a0bce5522703fc126f1bcc0e174a60479657f6c6` has blob `53ea105187617e47fe9859a96eda03b9250eafe9`. The Stage 4 spec hash is `fe46c716be02b5615b9f56b8ec45240d63ed9f5eac799b5b5c4983dbae986923`. Pure copy commit `7f690b3f19e27fd0e2ae64df99879e427b33b948` adds 20 files, all under `stage-4/`, with the accepted Stage 3 tree `3346d37b788bc49563777c4fd57fb7e9533e443b`.

| Rows | Independent evidence |
|---|---|
| O4.001–O4.002 | Run compatible prior groups and distinguish the superseded assertions on due day, scan staleness and response extensions. Preserve the frozen Stage 1–3 trees and protected root files. |
| O4.003–O4.008 | Check feed-only amendment and withdrawal, exact response shapes, each allowed partial amendment, all four ecosystem orders, nested validation, withdrawn conflicts and both successful and refused replays. |
| O4.009–O4.011 | Check integer `since`, publication and request bounds, defaulting, exact record, and a backdated flag visible in revised past readings only after its observation enters the selected accepted prefix. |
| O4.012–O4.019 | Independently sort by effective day and acceptance sequence. Check repeated effective dates, a short same-day interruption, a late scan between two existing scans, `fix_by` recalculation under continuous coverage, and current `last_scan_day` and high water. |
| O4.020–O4.021 | Filter the accepted sequence first, then order eligible events by effective day. The fixture makes a future refusal, an accepted later-day request, a replay of an earlier result and a late scan that changes the revised past but is excluded from the old knowledge view. |
| O4.022–O4.027 | Check allowed callers, scoped missing deployments, unknown and closed advisories, exact replay after scope-preserving rotation, inclusive overlapping coverage, reopen, overdue suppression, zero accepted weight, and zero suppression after expiry. |
| O4.028–O4.029, O4.033 | Check omissions in both selectable policies with fully accepted and mixed exposure sets, inspect dependency residual fill, and leave inventory untouched through a plan with a failed application. Apply a successful change only by scan. |
| O4.030–O4.032 | Export and directly import all three frozen services. Keep Stage 3 `as_of` when the new scan and `known` floors reject the same date. Keep the Stage 2 historical floor, prior replies and native recovery. |
| H4.01–H4.04, H4.07–H4.09 | Prove standalone Docker, literal build/test/sample, selectable starting policy, resource and egress isolation, pinned inputs, matched lint/type checks and no credential disclosure. |
| H4.05–H4.06, H4.13 | Use two fresh defaults and one largest paired quarter for each of the four profiles after pin. Use the shared-profile largest size for interrupted because its quarter generator adds shared bundle waves. Audit each pair and exercise a 50-request full-volume workload with historical reads, revised records and both policies. Run four faults only after acceptance. |
| H4.10–H4.12, H4.14 | Clone the exact candidate fresh, check every stage in isolated mode, record every weighted file pass rate and checker result line, run prescribed offline checks and match the delivered tree to the close record. |
| H4.15 | Exercise `known` with `as_of`, revised historical values, accepted-until, retained legacy fields, filters, keyboard, responsive widths, loading/error and superseded reads, and the literal sample. |

The ledger covers the original text. Three proof details need explicit tracking:

- Under O4.021, lock the cutoff to the **first accepted** request dated above `known`, even when that request leaves fleet state unchanged. A plan or release can be the crossing. The most recent scan day, a refusal, or an original response being replayed cannot move that crossing. If malformed `as_of` and `known` produce the same public error body, source review is needed to distinguish their validation order.
- Under H4.15, continue to check the Stage 2 `exposure-…-state` field's prescribed `exploited`, `overdue`, or `open` text. Verify acceptance with its added `accepted_until` presentation on a row, including a row that remains `exploited` while its accepted risk is zero.
- Under H4.05, `world_4` delegates bundle sizes to the Stage 3 generator and maps `interrupted` to `shared`. Check candidate versus starting loss on each paired input as well as totals, and cite the pin and the two-thirds cutoff separately from the independent fresh scores.
