# Stage 2 candidate verification

Candidate `afb5aeb78fd4c9375cf5d796fb3f0e89c4e23036`, repository tree `8bd828493bd7992b63e46f026ab7855b9c07481d`, Stage 2 tree `d30d525d8cb2ec07390e1123067038b71590800e`. The Stage 1 tree is still `c24a705181879127c734bb65a1bf25f97e51982f`. The exact candidate contains objective pin `ac675675d65be6f04743688c8dacc4ac0d3b32c7`. Independent metadata verification confirmed the opening commit `24ac000e019a3230bb81d42b639afed3fb6cc656` added only `stage-2/` with the same tree as the accepted Stage 1 service.

**Verdict ACCEPTED.** The last tier-2 reruns were verified at 09:55:54 UTC, inside the stage timebox.

The tier-1 and tier-2 code under test came from separate clean detached clones at `/srv/df/c/band-work/scratch/examiner/s2-tier1-afb5aeb` and `/srv/df/c/band-work/scratch/examiner/s2-tier2-afb5aeb`. The verification-only commits after delivery extend the independently frozen suite with the requested 9,000-upgrade boundary and an asynchronous sample filter assertion.

## Supplied checkers

- Host checker printed `stage 1: pass`, `stage 2: pass` and `highest contiguous stage: 2`. It passed 8/8 and 12/12. [Tier 1 report](/srv/df/c/band-work/checks/s2-examiner-1/report.json)
- Fresh-clone isolated checker printed the same three lines. Each suite reported one file and all its tests passed, so the weighted file pass rate is 1.0 for Stage 1 and 1.0 for Stage 2, each above 0.5. [Tier 2 report](/srv/df/c/band-work/checks/s2-examiner-2/report.json)
- Offline checker exited 1 with the prescribed missing-room notice and exactly `1 problem(s)`.

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

  [Tier 2 runner log](/srv/df/c/band-work/scratch/examiner/s2-tier2-afb5aeb.log)

## Continued contract, transfer and quality

The carried-forward Stage 1 battery passed 12/12, including its plain-package full-capacity fixture in 55.110 s. The Stage 2 core API groups passed 6/6. The ordinary peak reported by those groups was 0.311 s and the reset/import peak was 2.279 s, under the 0.5 s and 5 s limits. The same-origin dashboard smoke checks passed at 390×844, 768×1024 and 1440×900, and at 1440×900 with dark mode and reduced motion.

Under 2 vCPU and 3 GiB on internal Docker networks, the exact-capacity fixture accepted 600 advisory publications with 300 fully scanned deployments, creating 180,000 exposures. The 50-way bursts returned byte-identical plans with 9,000 upgrades in 30 grouped slots. The peak was 0.376 s for the starting policy and 0.310 s for the optimized policy. The additional optimized burst with yanks and freezes peaked at 0.364 s. Distinct keys yielded one plan effect and exact conflicts. The joint maximum replay kept identical bytes after SIGKILL and after native import. First isolated readiness was 0.707 s and the full-volume same-disk restart was 0.466 s. A second SIGKILL check recovered in 0.402 s and retained the freeze, yank and their historical responses.

Migration restored the closed Stage 1 export and replayed seven original successful responses and seven original refusals byte for byte after rotation. Fresh reads included the Stage 2 ecosystem and the old advisory, exposure opening day and scan spelling. New same-name releases in the additional ecosystem worked without changing the migrated plain package.

The no-cache build succeeded and the literal documented build and startup commands returned a healthy service. The documented unit command collected 34 cases, passed 31 and skipped the three requiring host Chromium. All four cases in the host browser test module passed, including those three. Ruff 0.15.7 formatting and lint passed. Mypy 1.19.1 reported zero issues. The delivery uses a digest-pinned base and no nonlocal project imports or assets. No symlink or submodule appears in the service tree. [Host browser tests](/srv/df/c/band-work/scratch/examiner/s2-host-browser-afb5aeb.log)

## Dashboard evidence

The browser matched all five summary values and each first-page row field against the HTTP API, exercised all ecosystem options by keyboard, and saw empty, invalid and wrong-role, initial loading, populated, refreshing, stale and recovered views at all named sizes. The race probe retained the newer filter when the earlier response arrived. The visible field hid the credential by default and supported keyboard show and hide. The browser requested only service-origin resources, and its request URLs and console did not disclose submitted values. Screenshot review checked text contrast, aligned controls and table labels, keyboard focus, the pre-data note, figure explanations, reporting day, time read, list counts and remaining due time. The stylesheet also disables the loading animation under reduced motion.

Representative screenshots from the exact clone include [mobile keyboard focus](/srv/df/c/band-work/scratch/examiner/s2-tier2-screens-afb5aeb/390-initial.png), [tablet stale with retry](/srv/df/c/band-work/scratch/examiner/s2-tier2-screens-afb5aeb/768-stale.png), [dark loading](/srv/df/c/band-work/scratch/examiner/s2-tier2-screens-afb5aeb/1440-loading-dark-reduced.png) and [dark fleet with due context and count](/srv/df/c/band-work/scratch/examiner/s2-tier2-screens-afb5aeb/1440-fleet-dark-reduced.png).

The literal one-command sample load from a fresh running container produced a local dashboard URL and working demo credential. The browser opened all ecosystems, a shortened list and all three exposure states. The first probe could inspect the previous filter's rows before the asynchronous replacement, which produced the original wrapper's nonzero status. Verification commit `1750e79b2552ffbd4b9a9ce66dcc00ea6183a59c` waits for the rendered filter rows. The clean rerun on the same unmodified candidate passed, including the service log scan. Command output remained in memory and no credential was persisted. [Sample rerun](/srv/df/c/band-work/scratch/examiner/s2-sample-recheck-afb5aeb.log)

## Objective

The Examiner drew three distinct seeds at 09:38:31 UTC after the 09:37:55 UTC pin. The supplied `world_2` ran in place with its final audit on both policies for each pair. The score is `held.quarter_score(optimized_loss, baseline_loss)`. The workload used the same 2 vCPU, 3 GiB, isolated networking and half margins as the functional battery.

| Workload | Seed | Baseline loss | Optimized loss | Score | Baseline wall / peak request | Optimized wall / peak request |
|---|---:|---:|---:|---:|---:|---:|
| Default, 90 days | 1330349845 | 71,493,179 | 23,187,996 | 67.6 | 32.00 s / 0.0542 s | 35.31 s / 0.0639 s |
| Default, 90 days | 1204593628 | 68,431,175 | 22,918,451 | 66.5 | 31.58 s / 0.0714 s | 34.80 s / 0.0701 s |
| Largest, 180 days | 261888324 | 153,633,790 | 56,187,610 | 63.4 | 67.06 s / 0.1701 s | 75.30 s / 0.2156 s |

The two default quarters averaged 67.05. Doubling just the 90-day default dimension projects 63–71 s per run. The largest audit measured the broader 180-day workload directly with 11,999 baseline calls and 13,709 optimized calls. Each optimized loss was below its paired baseline. [Tier 2 runner log](/srv/df/c/band-work/scratch/examiner/s2-tier2-afb5aeb.log)

## Obligation evidence

| Ledger rows | Checks |
|---|---|
| O2.001 and continuing O1 rows | Stage 1 API and full failure battery against Stage 2, mainline tree identity, and suite 1 against the Stage 2 service. |
| O2.002–O2.012 | Four-ecosystem identity fixture, sorted packages, release/advisory/scan/exposure/plan fields, filtering, invalid and mixed shapes, and original versus equivalent version spelling. |
| O2.013–O2.036 | Numeric and string boundary fixtures, per-ecosystem invalid values, adjacent bounded intervals and equivalent released/scanned spellings. |
| O2.037–O2.040, O2.063–O2.064 | Independent grouped-cost and eligibility oracle, full-volume 50-way races, starting policy continuing through full slot cost, and supplied simulator legality. |
| O2.041–O2.046 | Yank and freeze role matrix, yanked release scan, overlapping inclusive freezes, keyed conflicts, exact replay after recovery, and new-format transfer. |
| O2.047 | Closed Stage 1 export, byte-exact statuses and bodies for historical successes and refusals, old-token retirement, fresh plain reads, continued writes and invalid import isolation. |
| O2.048–O2.062 | Same-origin browser network, API oracle for summary and row fields, all ecosystem options, row ordering and limit, loading, refresh, invalid credentials and recovery. |
| H2.01–H2.04 | Exact pure copy and retained Stage 1 tree, literal documented build and tests, sample load, separately activated baseline and planner validation. |
| H2.05–H2.09 | Paired scores, post-acceptance faults, volume and half-margin evidence, exact toolchain comparison, pinned image and credential-safe log checks. |
| H2.10–H2.12 | Two isolated file pass rates, prescribed offline lines, and exact-tree and changed-path review. |
| H2.13–H2.15 | Lead's round and pin record, exact clean clone, screenshot review and browser-state checks. |

## Post-acceptance faults

Each fault ran after acceptance in a separate copy of the exact Stage 2 tree. The supplied isolated comparison ran both suites against each copy. The test finished with exit 0 and the accepted service tree stayed unchanged.

| Seeded fault | Independent assertion | Supplied suite 1 | Supplied suite 2 |
|---|---|---:|---:|
| Drop zero padding from heron release comparison | An equivalent release returned 201 instead of 409. | 8/8 | 10/12 |
| Echo the yank request's alias spelling | The response returned `0!2.0.0` instead of the released `2.0`. | 8/8 | 12/12 |
| Make the freeze's final day exclusive | The plan upgraded D3 on its final frozen day. | 8/8 | 12/12 |
| Render 49 exposure rows rather than 50 | The visible exposure list failed the exact row count. | 8/8 | 12/12 |

The independent checks caught 4/4. The supplied checks caught 1/4. Two suite 2 tests detected the heron comparison fault. [Fault evidence](/srv/df/c/band-work/scratch/examiner/s2-fault-afb5aeb.log)
