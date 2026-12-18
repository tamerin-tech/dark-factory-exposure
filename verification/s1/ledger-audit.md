# Stage 1 ledger audit

Audited the Stage 1 specification at SHA-256 `9992e82e1b2b9389258788309124300a5dd0c2a404293cbca9ca3b0338485ad5` against the ledger in main revision `78cceef4da718219a0b64ea59db17477123460f6` (ledger blob `b1ddeeb4b519e1363917bbcc0689c94fe6b30872`), the opening handoff and the repository mandates.

| Ledger rows | Independent evidence needed |
|---|---|
| O1.001–O1.009 | Scope and provenance review, exact integer edge, inventory and exposure state machine, oracle for plan eligibility and remaining valid upgrades. |
| O1.010–O1.020 | Literal run instructions, clean Docker build, resource-limited and isolated runtime, readiness and request timings, 50-way duplicate and conflicting writes at full size, hard kill with same disk. |
| O1.021–O1.031 | Exact day monotonicity, version/range/name grammar, per-field invalid cases at each depth, precedence, reset refusal atomicity and successful clean reset. |
| O1.032–O1.038 | Role-by-route matrix, per-team isolation, rotation permutations, retired values and caller-scoped replay. |
| O1.039–O1.051 | Release and advisory lifecycle, scan replacement and ordering, scoped reads, deployment changes and post-plan scan. |
| O1.052–O1.061 | Both opening triggers, stable and reset due dates, severity cutoffs, exploitation and overdue thresholds, two-key ordering, cursor and filter boundaries. |
| O1.062–O1.070 | Plan response and conflicts, oracle checks against hosted planner with synthetic cases and simulator, independent summary and post-plan quarter loss. |
| O1.071–O1.078 | Key bounds on all mutations, replay and conflicts, rotation and hard-kill persistence, independent import receiver and follow-up behavior. |
| O1.079–O1.080 | Explicit baseline with known tie and version case, held scoring on paired unseen default and largest workloads. |
| H1.01–H1.04 | Packaging, documented tests and code map, baseline selection and fallback. H1.02 starts in Stage 2. |
| H1.05–H1.09 | Two paired default quarters, largest configuration, four post-acceptance faults, half-limit margin, quality and dependency checks, credential-safe logs. |
| H1.10–H1.12 | Isolated suite 1 with weighted file rate at least 0.5, offline output, changed-path and provenance review. |
| H1.13–H1.15 | Round notes, timing, model and promotion evidence, exact-revision gate, solver guards and deterministic fallback. |

The ledger covers the Stage 1 normative clauses. Three scope clarifications affect the gate:

- O1.028 includes unserved path/method error envelopes as required by the Examiner mandate. The spec supplies `404 not_found` for unknown IDs, and gives no specific status or code for a path or method with no route. Check that it returns a client error with the required envelope, and assert the named code for unknown IDs.
- O1.029 names the body before repeat recognition. O1.073's refused-response replay can be tested unambiguously with refusals after identity, path, body and key validation, such as `unknown_release` and `stale_time`.
- H1.13's current proof names rounds and preregistration. It should also cite the Specialist mandate's loss-by-cause breakdown, screening equivalence, real-interface confirmation and promotion rule. An elapsed pin time alone does not establish those requirements.

There is no earlier version to migrate or prior-stage quality count to compare. Stage 1 still requires a transfer round trip and a quality baseline. Arbitrary valid integer days, mutually disjoint ranges, high lexical ID punctuation, and paging from a cursor that names no existing exposure all need direct cases in addition to supplied generators.
