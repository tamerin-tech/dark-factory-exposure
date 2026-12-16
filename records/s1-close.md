# Exposure Stage 1 close

**STAGE CLOSED rev `a5e4ca913962bc4280c0654771961c9c9392f069`**

Examiner accepted this revision at 11:51:35 UTC on 2026-12-16 from a separate fresh clone. Stage 1 opened at 11:16:53 UTC and closed after approximately 36 minutes of the 60-minute timebox. The accepted repository tree is `30905a578a9dcd4b5ceab3922c67ee2b6d9a5a04`. The frozen `stage-1/` product tree is `1bfbb3022ba3e064c0194577992456619ea36ae2`. Its tree matches the Builder's tested product and remains identical on main. The next stage starts from that tree.

## Named checks and verification

- **Builder host harness.** `stage 1: pass` and `highest contiguous stage: 1`. Eight checks passed out of eight, weighted file pass rate 1.0, in `/srv/df/b/band-work/checks/s1-builder-219/report.json`.
- **Examiner tier 1 host harness.** `stage 1: pass` and `highest contiguous stage: 1`. Eight checks passed out of eight, weighted file pass rate 1.0. The independent Docker smoke passed 13 applicable checks. [Tier 1 evidence](../verification/s1/tier-1-a5e4ca9.md)
- **Examiner tier 2 isolated harness.** The exact lines were:

  ```text
    stage 1: pass  (log: /srv/df/b/band-work/checks/s1-examiner-t2-a5e4ca9/stage-1.log)
  highest contiguous stage: 1
  report: /srv/df/b/band-work/checks/s1-examiner-t2-a5e4ca9/report.json
  ```

  Eight checks passed out of eight with a weighted file pass rate of 1.0 against the 0.5 gate. No skips, errors, leaks or fabrications were reported.
- **Examiner offline check.** The expected two lines were:

  ```text
  room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root
  1 problem(s)
  ```

- **Examiner independent battery and documented clean start.** The candidate passed 13 applicable checks, the starting-policy mode passed 10, and the literal documented test command passed 14/14. Ruff format, Ruff lint and mypy passed. At maximum density and 50 simultaneous requests, the slowest ordinary response was 0.270972 s, reset was 0.082919 s, import was 0.281709 s and hard recovery took 0.724764 s. [Exact-revision gate](../verification/s1/gate-a5e4ca9.md)
- **Examiner post-acceptance fault comparison.** The independent battery caught both deliberately seeded faults in disposable copies; the supplied checker caught neither. The comparison used 20.153 of 120 seconds. [Gate fault comparison](../verification/s1/gate-a5e4ca9.md#post-acceptance-fault-comparison)

## Scored workloads

The selected Round 1 planner maximizes net daily risk reduction and prefers the newer release at equal risk. Rounds 2 and 3 each gained under two points, meeting the early stop rule. [Paired development rounds](s1-rounds.md)

| Profile and size | Fresh seed | Starting loss | Candidate loss | Starting score | Candidate score |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stage 1 default | 1222236959201975838 | 63,297,629 | 29,214,264 | 0 | 53.8 |
| Stage 1 default | 7369827331548243900 | 59,456,891 | 32,507,090 | 0 | 45.3 |
| Stage 1 maximum | 3295144589634228760 | 294,818,223 | 125,492,831 | 0 | 57.4 |

The two fresh default quarters averaged **49.55** points. All six policy/instance runs passed the simulator audit. The Stage 1 weight is 1/10, and the local suite verifies the published shipped checks. The aggregate judge result requires the held checks and held quarters.

## Ledger, findings and carry-forward

The Examiner audited and accounted for all 128 specification rows and 14 house rows. H1.2 and H1.3's predecessor-copy check first apply in Stage 2. H1.13 applies at the final factory close. The supplied checkers added no requirement. [Audited ledger](s1-ledger.md) · [Coverage evidence](../verification/s1/gate-a5e4ca9.md#obligation-coverage)

No formal blocked verdict changed code. O1.1204's audit case added replay of an authenticated, valid-key early 404 after the advisory was published. Two O1.209 timing failures changed the approach to batched publication. Both 180-day Builder reruns passed, and the independent gate verified ordinary request timings. An H1.4 integration finding led to Specialist revision `57040a77cabe1924fd4cc955f3882249e8b81c1b`, which cleared formatter and type findings while retaining the pinned policy.

No carry-forward gaps. For the continuing stages, preserve the accepted Stage 1 folder and its state-transfer behavior. The independent gate record merged at evidence commit `411f9e42c49a1b503af713d1f72594a589833588`.
