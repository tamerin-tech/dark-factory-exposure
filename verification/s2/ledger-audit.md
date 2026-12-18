# Stage 2 ledger audit

Verified the Stage 2 spec SHA-256 `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8` and reconciled the spec, continuing Stage 1 clauses, opening handoff and mandates against `records/stage-2-ledger.md`. The audited ledger blob is `58055c9e678b711c6e13e1b9a154e39f7299b440` on main at `85989b50a24bc77417750de943945b968e57da77`.

| Rows | Evidence to collect |
|---|---|
| O2.001–O2.008 | Continuing Stage 1 suite, all ecosystem schemas, same-name coexistence, exact scan/package order, scoped filter and cursor behavior. |
| O2.009–O2.036 | Version syntax at release, range, yank and scan paths. Independent ordered adjacent intervals, equivalent spellings, original text, exact numeric and string boundaries. |
| O2.037–O2.040 | Group cost, frozen/windowed eligibility, pair uniqueness, alias identity, residual closers and own-slot behavior for plain. |
| O2.041–O2.046 | Yank and freeze status, authorization, inclusive days, overlap, precedence, retries and persistence. |
| O2.047 | Export from the accepted Stage 1 runtime into a clean Stage 2 service, byte-exact replay of each historical status/body, preserved identity and continued writes. |
| O2.048–O2.062 | Same-origin dashboard resources, keyboard and invalid-token flow, initial hidden fields, five decimal summary values, every ecosystem and row field, first-50 and ordering. |
| O2.063–O2.064 | Exact selectable baseline after yanks and freezes, original release spelling, grouped slot reuse when a cheaper release would need an additional slot. |
| H2.01–H2.04 | Pure copy metadata, protected paths, literal run/test/sample commands, selectable baseline, fallback and work bounds. |
| H2.05–H2.09 | Two independently seeded default pairs and largest pair, half margins, full-capacity simultaneous requests, same-disk recovery, matched quality tools and credential-safe observations. Seed only after policy pin and mutate throwaway copies only after acceptance. |
| H2.10–H2.12 | Exact fresh-clone isolated suites 1 and 2 scored separately, expected offline lines, service tree and provenance audit. |
| H2.13–H2.15 | Actual rounds through the pin, exact close evidence, dashboard interaction and screenshot evidence. |

The ledger covers the normative Stage 2 clauses and the continuing Stage 1 rows. Four proof details matter:

- O2.039 only imposes its underfill condition when the plan uses fewer than the requested slots. O2.064 still walks to the end of the sorted exposures at full cost, because a later deployment can share an already purchased target. The baseline fixture includes that case.
- O2.047 protects legacy response bodies byte for byte, including successes and refusals, after rotation and accepted-day advance. Newly evaluated reads and writes after import use the Stage 2 schemas. Compare byte bodies on replay and separately assert plain ecosystem on fresh reads.
- The O1.073–O1.076 replay/durability checks also apply to yanks and freezes because O2.042 and O2.045 both invoke §12. The Stage 2 battery adds those cases to Stage 1's tests.
- H2.15 also needs the before-data note, figure explanations, covered period and time read, secrets hidden with a show control, due-day timing and each visible error's recovery. Use screenshot review as well as scripted checks. H2.09's sample evidence must check the emitted credential without retaining its value.

The quality baseline established on the original Stage 1 close candidate is Ruff 0.15.7 and mypy 1.19.1. Retain the newer Ruff and mypy observations alongside that comparison.
