# Exposure Stage 2 obligation ledger

Source `/srv/df/b/starfield-buildathon-2026/challenges/exposure/spec/stage-2.md` (10,527 bytes, SHA-256 `c0277bb12795da99c34d5fd32dcb031e8478813f4a75371895b247207788e5f8`). Stage 1 continues from its [audited ledger](s1-ledger.md) and [accepted revision](s1-close.md). Stage 2 started at 11:54:49 UTC on 2026-12-16 with no carry-forward gaps.

The timebox ends at 13:14:49 UTC. Pin at 12:48:09 UTC or after two successive rounds gain under 2 points. Lead's ledger is due at 12:02:49 UTC and Examiner's audit at 12:09:49 UTC. Reply within 15 minutes. The gate allows one 10-minute fix window. The targets are 30 s to first health, 0.5 s for ordinary requests and 5 s for reset/import. Examiner selects two fresh default-size paired quarters per profile after the pin, checks maximum size per profile and has two minutes of disposable fault-seeding work after acceptance.

## Work split and integration

| Work item | Owner | Files and interface |
| --- | --- | --- |
| W2.1 (#6) | Builder | Pure copy of accepted `stage-1/` to `stage-2/`. Merge first and prove exact tree equality with `1bfbb3022ba3e064c0194577992456619ea36ae2`. |
| W2.2 (#7) | Builder | `stage-2/core.py`, `server.py`, `storage.py`, `validation.py`, `versions.py`, `Dockerfile`, `RUN.md`, `tests/test_service.py`, `tests/test_versions.py`. Own API, storage, transfer and packaging. `versions.parse_version(ecosystem, text)` gives a sortable hashable key or raises `ValueError`. |
| W2.3 (#8) | Specialist | `stage-2/policy.py` and `tests/test_policy.py`. Keep the Stage 1 function signature, return ecosystem on upgrades and use version keys. Core passes unyanked releases and deployments eligible under freezes. The planner checks windows and slot rules. |
| W2.4 (#9) | Specialist | `stage-2/dashboard.html`, `dashboard.css`, `dashboard.js`, `sample.py`, `tests/test_dashboard.py` if needed. Builder serves the assets on the service origin and makes `/app/sample.py` available for `docker exec`. Dashboard uses `/summary` and `/exposures?limit=50` with optional ecosystem. |
| W2.5 (#10) | Examiner | `verification/s2/`. Commit independent tests before product inspection, audit ledger, then verify an exact fresh-clone revision. |
| W2.6 (#5) | Lead | `records/`. Verify copy, maintain ledger and objective decisions, and record exact-revision gate and close. |

The copy merges before other Stage 2 branches. Builder then integrates core changes, planner and dashboard/sample, runs integrated verification and merges. Examiner and Lead evidence may merge separately under the merge lock.

## Stage 1 continuation

The following rows are amended for Stage 2. All other O1 rows continue unchanged with their accepted Stage 1 interpretation. Re-run the previous suite against Stage 2 and preserve historical responses when importing Stage 1 state.

| Earlier IDs | Stage 2 status and proving link |
| --- | --- |
| O1.1–2, O1.6–7, O1.10 | Unchanged invariant, applied to package identity within an ecosystem by O2.101–108. |
| O1.3–4 | Amended by O2.301–305, O2.406 and O2.506. Count grouped and plain slots as specified, and exclude yanked releases and frozen deployments. |
| O1.8 | Superseded as the scope boundary. The HTTP API continues and O2.701–717 add the browser interface. |
| O1.306–308 | Amended by O2.201–211 and the comparator rows. The Stage 1 version grammar and numeric order apply to `plain`; use ecosystem-specific orders where appropriate. |
| O1.309–311 | Range structure and lower-inclusive/upper-exclusive semantics continue using the advisory ecosystem's order by O2.203–206. |
| O1.312 and O1.314 | Name and ID rules continue; O2.102 and O2.108 add ecosystem identity and scan sorting. |
| O1.402–404 and O1.406 | Earlier precedence and strict validation continue, recognizing the new fields, query parameter and routes. O2.401–506 detail the new endpoints. |
| O1.501, O1.504, O1.506–507 | Amended for public dashboard assets, feed yanks, and own-deployment team/ops freezes by O2.401–407, O2.501–506, O2.701–703. Other authorization continues. |
| O1.601–603, O1.701–706 and O1.708 | Amended for ecosystem-bearing release/advisory records and canonical comparison. Releasing equal versions spelled differently in the same ecosystem is a duplicate by O2.202–206. |
| O1.801–806, O1.808 and O1.810 | Deployment record fields and scan identity use ecosystem-aware packages and ordering. Scans recognize equal release spellings and may report a yanked release by O2.407. |
| O1.901–902, O1.904 and O1.908–912 | Exposure identity, membership and records use ecosystem-aware packages and versions. O2.109–110 add the ecosystem filter. The old compound cursor and concealment remain. |
| O1.1001–1003 and O1.1005 | Plan records add ecosystem, legality uses the Stage 2 slot count, and closure uses the corresponding advisory version order. |
| O1.1201 | Amended for `POST /yanks` and `POST /freezes`; all existing retry behavior continues. |
| O1.1301–1305 | Amended by O2.601–603 to accept a Stage 1 export as plain, preserve recorded answers byte-for-byte and continue at the exported day. Stage 2 transfer continues too. |
| O1.1401–1404 | Amended by O2.801–804. The Stage 2 baseline keeps the exposure rank, groups nonplain slots, walks the entire list when needed and uses original release spellings. O1.1405's loss comparison continues. |
| H1.1–14 | Standalone packaging, tests, migrations, baseline, recorded comparisons, independent gate and records continue. The sample and predecessor copy now apply. See H2.1–12 for Stage 2 proof. |

## Ecosystems

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O2.1 | The stage-1 requirements continue to apply, with the changes below. | Builder | Run the previous suite in the required mode and exercise each amended contract beside the old valid input. |
| O2.101 | Every package belongs to an **ecosystem**: `plain`, `wren`, `heron` or `crane`. | Builder | Exercise all four values and reject a fifth. |
| O2.102 | A package is its ecosystem and its name together: `libz` in `wren` and `libz` in `crane` are two packages, each with its own releases and advisories. | Builder | Publish and read same-name packages across ecosystems with independent releases and ranges. |
| O2.103 | A deployment may run both. | Builder | Scan two entries with the same name in different ecosystems and verify both records. |
| O2.104 | A release, an advisory and each entry of a scan's `packages` may carry `"ecosystem"`. | Builder | Supply the optional field in each endpoint, including each nested scan item. |
| O2.105 | Without it, the package is in `plain`. | Builder | Omit it in each request family and verify plain identity, including explicit-plain equivalents. |
| O2.106 | Any other value is `422 validation_failed`. | Builder | Reject unknown, wrong-case, null, invalid type and trailing newline values. |
| O2.107 | Every record that names a package carries its ecosystem beside it: | Builder | Assert exact release, advisory, deployment, exposure and plan shapes and their ecosystem data. |
| O2.108 | A deployment's `packages` are in order of ecosystem name, then package name, each compared as a string (§3). | Builder | Scan mixed order and compare response keys, including same-name packages. |
| O2.109 | `GET /exposures` takes one more optional query parameter, `ecosystem`: only the exposures of packages in that ecosystem. | Builder | Check the ecosystem filter, result order, page edge and combinations with deployment filter/cursor. |
| O2.110 | Any other value is `422 validation_failed`. | Builder | Send the invalid ecosystem query with and without authorized deployment filtering. |
| O2.111 | Wherever §1-§14 speak of a package, they mean a package in its ecosystem. | Builder | Use same-name packages in exposure calculation, duplicate keys, migration and grouped plan legality. |

## Versions

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O2.201 | Each ecosystem has its own version text and its own order, below. | Builder | Build a parser and comparator table for all ecosystems, with accepted and rejected neighboring examples. |
| O2.202 | Where a version is expected (a release, a range, a scan), text that is not a version of the package's ecosystem, or is longer than 64 characters, is `422 validation_failed`. | Builder | Reject mismatched grammar and length 65 where length 64 is valid in each family. |
| O2.203 | A range's bounds are in its advisory's ecosystem. | Builder | Test range parsing, order and membership with ecosystem-specific bounds. |
| O2.204 | Two versions are **the same version** when neither is older than the other, even when they are written differently. | Builder | Check equality with ignored build metadata, zero-padded release arguments and equivalent crane runs. |
| O2.205 | Every rule that compares versions uses this order, and every rule about a released version means the same version, not the same text. | Builder | Compare equivalent spellings in releases, yanks, scans and ranges, and exercise planner strict upgrades. |
| O2.206 | Records keep a version as the request that gave it wrote it: a release as released, ranges as published, a deployment's `packages` and an exposure's `version` as the latest scan wrote them, and an upgrade as the plan wrote it. | Builder | Use differently spelled equivalent versions and assert each endpoint's original text. |
| O2.207 | Below, a **number** is a non-negative integer written in decimal with at most 9 digits and no leading zero (`0` itself is allowed). | Builder | Verify zero, 9-digit limits, leading zeros and invalid characters wherever a number is specified. |
| O2.208 | Strings compare character by character as in §3. | Builder | Check mixed-case and punctuation order in applicable version components. |
| O2.209 | As §3: `MAJOR.MINOR.PATCH`, three numbers separated by dots, compared component by component. | Builder | Run the previous plain grammar and comparator fixtures. |
| O2.211 | `MAJOR.MINOR.PATCH`, optionally followed by `-` and a pre-release, optionally followed by `+` and build metadata: `1.4.0`, `1.4.0-rc.2`, `1.4.0+exp.7`, `1.4.0-rc.2+exp.7`. | Builder | Exercise the four valid wren shapes and mismatched delimiters. |
| O2.212 | `MAJOR`, `MINOR` and `PATCH` are numbers. | Builder | Check each numeric component at its bounds. |
| O2.213 | A pre-release and build metadata are each one or more identifiers separated by dots. | Builder | Reject empty metadata, missing identifiers and trailing separators. |
| O2.214 | An identifier is one or more of the characters `0-9`, `A-Z`, `a-z` and `-`. | Builder | Accept allowed identifier punctuation and reject unusual characters. |
| O2.215 | A pre-release identifier made only of digits is numeric and must be a number. Any other identifier is alphanumeric. | Builder | Compare valid numeric and alphanumeric identifiers; reject invalid numeric forms and leave build metadata uninterpreted by order. |
| O2.216 | `MAJOR.MINOR.PATCH`, as in `plain`. | Builder | Check numeric base components dominate pre-release differences. |
| O2.217 | A version without a pre-release is newer than one with a pre-release. | Builder | Compare identical base release with and without pre-release. |
| O2.218 | Two pre-releases compare identifier by identifier from the left, at the first pair that differs: two numeric identifiers as numbers, two alphanumeric identifiers as strings, and a numeric identifier is newer than an alphanumeric one. | Builder | Compare first differences, numeric vs alphanumeric and asymmetric multi-identifier sequences. |
| O2.219 | A pre-release whose identifiers are all equal to the first identifiers of a longer one is older than it. | Builder | Compare shared prefixes with extra identifiers and different metadata. |
| O2.220 | Build metadata is ignored. | Builder | Publish one spelling and test matching alternate metadata for scan, yank and release duplicate. |
| O2.221 | An optional epoch and `!`, then a release, then at most one suffix: `2.0`, `1.4.2`, `1!0.3`, `2.0rc1`, `2.0.post3`, `3.1.dev0`. | Builder | Accept examples and reject combined suffixes, malformed epochs and trailing text. |
| O2.222 | The epoch is a number. A version without one has epoch 0. | Builder | Compare omitted and explicit zero epochs; reject invalid epoch numbers. |
| O2.223 | The release is one to five numbers separated by dots. | Builder | Try one, five, zero and six release components. |
| O2.224 | The suffix is one of `a`, `b` or `rc` followed by a number, or `.post` or `.dev` followed by a number. Nothing else may follow the release. | Builder | Exercise each suffix grammar and reject near misses. |
| O2.225 | The epoch, as a number. | Builder | Compare epochs with reversed release numbers. |
| O2.226 | The release, component by component as numbers, the shorter one taken as followed by zeros. | Builder | Check right-zero padding for equality, and component order against suffix differences. |
| O2.227 | The suffix: `.dev` is older than `a`, which is older than `b`, then `rc`, then no suffix, then `.post`. | Builder | Verify the whole suffix order at the same release. |
| O2.228 | Two suffixes of the same kind, by their number. | Builder | Verify numeric suffix order across 9 and 10. |
| O2.231 | An optional epoch and `:`, then an upstream part, then optionally `-` and a revision: `1.2`, `1.2-3`, `2:0.9~rc1-1`, `1.10+dfsg.1`. | Builder | Accept examples and reject malformed delimiters. |
| O2.232 | The epoch is a number. A version without one has epoch 0. | Builder | Check numeric epoch ordering and explicit zero equivalence. |
| O2.233 | The upstream part starts with a digit. | Builder | Reject initial punctuation or letter in upstream text. |
| O2.234 | The upstream part and the revision are each one or more of the characters `0-9`, `A-Z`, `a-z`, `.`, `+` and `~`. | Builder | Cover each permitted character and reject empty or unsupported segments. |
| O2.235 | A run of digits in either is at most 9 digits long and may have leading zeros. | Builder | Accept leading zeros; independently reject ten-digit runs in upstream and revision. |
| O2.236 | A version without a revision has revision `0`. | Builder | Compare omitted revision to 0 and zero-padded equivalent. |
| O2.237 | Two `crane` versions compare by the epoch, as a number, then the upstream parts, then the revisions. | Builder | Verify the field ordering with conflicting later components. |
| O2.238 | Two parts compare by splitting each, from the left, into alternating runs: a run of characters that are not digits (perhaps empty), then a run of digits (perhaps empty), and so on to the end. | Builder | Compare a matrix with absent/trailing runs, alphanumeric alternation and equivalent padded digits. |
| O2.239 | Two digit runs compare as numbers; an empty run is 0. | Builder | Compare 9 vs 10 and empty vs zero. |
| O2.240 | Two non-digit runs compare character by character. | Builder | Compare equal prefixes and first differences in non-digit runs. |
| O2.241 | In this order, `~` is older than the end of a run, which is older than any letter; letters are older than `.`, which is older than `+`. Letters compare as strings. | Builder | Verify the complete ordering, including repeated tilde, missing chars and mixed-case letters. |


## Plans, yanks, freezes and transfer

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O2.301 | In a plan, the upgrades of one `wren`, `heron` or `crane` package to the same version take one slot together, on however many deployments. | Specialist | Recompute slot count with canonical equality across deployments and each grouped ecosystem. |
| O2.302 | Each upgrade of a `plain` package takes a slot of its own. | Specialist | Compare identical package/version upgrades on different deployments in plain and nonplain ecosystems. |
| O2.303 | A plan's upgrades take at most `slots` slots, with at most one upgrade per deployment and package. | Specialist | Check slot cap, 0 slots and pair uniqueness in plain and grouped plans. |
| O2.304 | A plan's upgrades take fewer than `slots` slots only when no further upgrade allowed by 3 would close an open exposure. | Specialist | For underfilled plans, enumerate eligible unused deployment/package pairs and released targets. |
| O2.305 | Upgrades of `heron libz` to `2.0` on `d1`, `d2` and `d3` take one slot; an upgrade of `heron libz` to `2.1` on `d4` takes a second, and one of `crane libz` to `2.0` a third. | Specialist | Add a fixture matching the example and independently count the three slots. |
| O2.401 | `POST /yanks` | Builder | Exercise the §Yanks request and 200 response using the feed role. |
| O2.402 | `ecosystem` is optional, as for a release; `version` names a released version, and the answer names that release as it was released. | Builder | Yank with another spelling of an equal version and prove the response uses the release record's text, including plain default. |
| O2.403 | A version that has not been released is `409 unknown_release`; a release already yanked is `409 already_yanked`. | Builder | Yank an unknown exact ecosystem/version, then repeat a known release under a distinct valid key. |
| O2.404 | A yank takes an `Idempotency-Key` as in §12. | Builder | Check header validation, duplicates, conflicting bodies and persistence through import and restart. |
| O2.405 | The feed yanks a release that should no longer be installed. | Builder | Enforce feed authorization and update eligibility starting on the accepted day. |
| O2.406 | From the yank on, no plan upgrades to the yanked release: rule 3 of §1 allows only released versions that are not yanked. | Builder | Create a plan before and after the yank, with an alternate released upgrade and an equivalent alternate spelling. |
| O2.407 | A scan may still report a yanked release. | Builder | Accept a valid scan of a yanked release spelling and check exposure membership. |
| O2.501 | `POST /freezes` | Builder | Check the 201 request and response as an owning team and as ops. |
| O2.502 | `from` is a day, at least `day`; `until` is a day, at least `from`. | Builder | Check equality at endpoints and reject reversed, negative, noninteger or missing days. |
| O2.503 | An unknown deployment, or another team's to a team, is `404 not_found`. | Builder | Exercise unknown IDs, same-team/other-team requests and status shape. |
| O2.504 | A freeze takes an `Idempotency-Key` as in §12. | Builder | Check caller-scoped key restrictions, conflict handling and durable repeats. |
| O2.505 | A deployment is frozen on every day from `from` to `until` of each of its freezes. | Builder | Test both inclusive boundaries, adjacent and overlapping freezes, and the day before and after. |
| O2.506 | On a day it is frozen, a plan has no upgrade of it, whatever its windows (rule 3 of §1). | Builder | Use open maintenance windows and a readily fixable exposure across a freeze. |
| O2.601 | `POST /_test/import` also accepts a document exported by the stage-1 service. | Builder | Produce the export from the frozen Stage 1 tree and import in Stage 2. |
| O2.602 | Every package in it is in `plain`, and the quarter continues from where the export left it. | Builder | Verify plain conversion, unchanged exposure ages, day, callers, plans and edits, then continue simulator actions. |
| O2.603 | A response completed before the export is repeated exactly as it was. | Builder | Compare status and body bytes of previously completed successes and refusals after Stage 2 import and restart. |

## Dashboard

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O2.701 | `GET /dashboard` serves a page for the operations team and needs no token. | Builder | Open the unauthed page on a clean running service, before entering a token. |
| O2.702 | It is served by the service itself and loads nothing from any other host. | Builder | Start the service in isolation and monitor browser requests for external origins. |
| O2.703 | Server-side and client-side rendering are both permitted. | Builder | Verify the chosen same-origin rendering works with the packaged assets. |
| O2.704 | The page must expose the `data-testid` attributes below. | Specialist | Inspect rendered browser DOM for the complete named contract. |
| O2.705 | Text input for the ops token | Specialist | Enter the operator credential from the keyboard into `dashboard-token`. |
| O2.706 | Button. Reads the fleet with the token in `dashboard-token` and shows it | Specialist | Activate `dashboard-open` and compare loaded fleet data to same-origin API data. |
| O2.707 | Button. Reads the fleet again, keeping the token and the ecosystem filter | Specialist | Change API data, activate `dashboard-refresh`, and verify both inputs and new fleet readings. |
| O2.708 | Visible, with a message, when the token is not the ops token. No part of the fleet is shown with it. Absent or hidden otherwise | Specialist | Observe `dashboard-error` for missing, invalid and non-ops callers, including a failure after a good read. |
| O2.709 | The five fields of `GET /summary`, each as a plain decimal integer | Specialist | Compare literal text of `summary-day`, `summary-open-exposures`, `summary-overdue`, `summary-exploited-open` and `summary-risk`. |
| O2.710 | `select` with five options, whose values are the empty string (every ecosystem) and the four ecosystems. Choosing one shows the matching exposures | Specialist | Read exact `exposures-ecosystem` option values and keyboard-select each filter. |
| O2.711 | Container. Its children are the exposure rows: the first 50 exposures of `GET /exposures` in the chosen ecosystem, in that order | Specialist | Compare direct row children of `exposures` for a fleet with more than 50 risks and across filters. |
| O2.712 | One exposure's row | Specialist | Assert exact `exposure-{deployment_id}/{advisory_id}` identity on each row. |
| O2.713 | The ecosystem and the package, as `heron libz` | Specialist | Assert literal `exposure-{deployment_id}/{advisory_id}-package` text. |
| O2.714 | The exposure's `version` | Specialist | Assert literal `exposure-{deployment_id}/{advisory_id}-version` text. |
| O2.715 | The exposure's `fix_by`, as a plain decimal integer | Specialist | Assert literal `exposure-{deployment_id}/{advisory_id}-due` text, including a deadline beyond normal dates. |
| O2.716 | `exploited` when the exposure is exploited, else `overdue` when it is overdue, else `open` | Specialist | Assert literal `exposure-{deployment_id}/{advisory_id}-state` for all states and both flags true. |
| O2.717 | Before `dashboard-open` succeeds, no `summary-*` or `exposure-*` element is visible. | Specialist | Verify empty initial state, invalid startup, and slow first request. |

## Starting policy

| ID | Verbatim clause | Owner | Proving check |
| --- | --- | --- | --- |
| O2.801 | The policy of §14 applies, with every package in its ecosystem, every version compared in that ecosystem's order, slots counted as in "Plans", no deployment frozen on the plan's day and no yanked release. | Specialist | Compare baseline output to an independent ordered reference across all ecosystems, freeze windows and yanked versions. |
| O2.802 | The version an upgrade moves to is the oldest that closes the exposure and leaves the plan's upgrades taking at most `slots` slots; | Specialist | Use cases where an older closing release opens a new slot, and a newer closing release reuses an existing slot. |
| O2.803 | an exposure that no such version closes is passed over, and the walk goes on to the end of the list. | Specialist | Keep processing at the cap for free grouped additions and preserve the starting rank and per-pair uniqueness. |
| O2.804 | The upgrade it adds names the release as it was released. | Specialist | Use requested, compared and original release spellings that differ, and check the upgrade text. |

## Factory requirements

| ID | Requirement | Owner | Proving check |
| --- | --- | --- | --- |
| H2.1 | First merge a pure copy of the closed Stage 1 product into Stage 2. Preserve the old folder and protected root files. | Builder | Verify the first stage-2 tree matches the accepted stage-1 tree and the copy commit changes only the new folder. |
| H2.2 | Ship a standalone Docker stage with pinned dependencies and base digest. RUN.md gives clean-run, full-test, baseline selection and Docker-only sample loading and page opening instructions. | Builder | Follow the Docker documentation from the clean fresh-clone folder and check the code map. |
| H2.3 | Commit tests beside implementation, keep formatter, linter and type results at least as clean as Stage 1, and meet capacity, timing and logging requirements. | Builder | Run documented tests, quality, full-volume workloads, hard restart and runtime isolation and inspect logs. Each producer owns their test surface. |
| H2.4 | Ship a selectable Stage 2 starting policy and fall back after checking all candidate invariants. Bound its work by counts. | Specialist | Exercise both modes, invalid-output fallback and deterministic execution. |
| H2.5 | Exercise named dashboard states using keyboard alone at representative widths, with visible focus, loading, recoverable errors and no superseded responses. | Specialist | Browser verification for unopened, loading, wrong token, loaded, filtered, empty, refresh and error recovery at several widths. |
| H2.6 | Load representative sample data through public routes with one Docker-only command, then show how to open the dashboard and obtain access. | Specialist | Run the documented load and verify each relevant visual state against the API. |
| H2.7 | Pre-register paired policy rounds against baseline and prior winner, use all profiles and both sizes, and stop at pin time or the early stop condition. | Specialist | Review exact configuration, losses, scores and latency for every round and its promotion rule. |
| H2.8 | Commit independent contract, migration, browser and failure checks before implementation review. Rerun prior checks and exercise newly amended behavior. | Examiner | Verify commit chronology and capture passing evidence plus disposable post-gate fault comparison. |
| H2.9 | Use current-stage named checks and allowed materials, take exact logs, and require every isolated suite's weighted file pass rate at least 0.5. Verify the expected offline result. | Examiner | Run isolated suites 1 and 2 together against stage-2 with previous build stage-1 from the pinned clone. Compare reports and exact offline result. |
| H2.10 | Audit default and maximum workloads in every profile, with at least two fresh paired default quarters per profile on the exact gate candidate. | Examiner | Preserve raw losses, scores, audit result, request peaks and wall time, and compare to the starting policy. |
| H2.11 | Maintain a committed ledger with continued rows, checker-printed requirements, evidence and gaps. | Lead | Reconcile source clauses and the independent audit by ID. |
| H2.12 | Record the pin, exact accepted revision, stage tree, named checks, scores, decisions, carry-forward and elapsed time before opening the next stage. | Lead | Compare Git tree and Examiner gate evidence to the committed close and room post. |

No supplied-checker obligations or verdicts at opening. Add any observed requirements by stable ID and record outcomes at close.


## Examiner audit amendments

Examiner audited 92 new specification rows and 12 house rows in [verification/s2/ledger-audit.md](../verification/s2/ledger-audit.md) at commit `f73b6a648a79f07115687570c47e5adcc1ca3226`. The independent suite was committed before product inspection in `369a4ebff5a4b5a77277f51a272a56ba37b3a1e8`. The pure-copy and frozen-tree checks passed at opening and repeat at the gate.

- O2.1 and O2.101–111 retain the earlier HTTP behavior, accounting for the new ecosystem field in applicable plain response records, and the new public dashboard route.
- O2.202–206, O2.215, O2.218 and O2.235–241 exercise length 64 and 65 independently where the ecosystem grammar permits, numeric wren prerelease versus alphanumeric, long numeric build metadata, crane leading zeros and absent numeric runs equal to zero. Check that record spellings remain original even for versions that compare equal.
- O2.301–305 and O2.801–804 include free additions to an already-paid group after the current slot cap is reached and independent enumeration of underfill. Both planner modes use the version as released under the handoff contract.
- O2.401–407 and O2.501–506 use the original caller-scoped retry rules. The freeze target is a body ID, with validation and state lookup distinguished from path ID validation. Check replay, exact body conflicts including comparator-equal version aliases, caller separation and hard restart at concurrency.
- O2.601–603 use raw bytes exported by accepted Stage 1. Compare byte-for-byte replay for prior accepted and refused bodies, including an early path refusal, after import and hard restart. Also check native Stage 2 transfer, changed body under old key, corrupted import, and fresh plain reads with unchanged fix-by days.
- O2.709 and O2.715 verify decimal values beyond JavaScript's safe integer range as required by O1.6. H2.5 covers missing, non-ops and unknown credentials, keyboard recovery, visible focus and loading, superseded responses and screenshots at representative widths.
- H2.6 follows the documented sample command from a cold image and verifies the access instructions. Shared logs and screenshots contain no credential values.
- H2.7–10 cover the one Stage 2 profile at default and maximum sizes, with distinct fresh pairs chosen after pin for the close evidence. Record raw losses, score, audit, peak request time, wall time and the exact two-suite harness and offline outputs.
