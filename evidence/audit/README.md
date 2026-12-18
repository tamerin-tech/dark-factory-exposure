# The operator's spec audits of this run, and its two known defects

After each stage folder was frozen, three independent audits compared it with the four specs, outside the
band: about 210 clauses read against the code, the kit's shipped suites for every stage, several hundred
simulated quarters through the kit's own `world_N` checks (including quarters with events the kit's generator
never makes), tens of thousands of random plans checked against the legality rules by enumeration, export and
import between stages, and hard kills under load. The band's code was not changed: the stage folders are as
the band delivered them.

The audits found two defects. Neither is reached by the kit's simulator, so neither changes a score measured
here; a hidden check built for it would fail.

| Defect | Where | What happens | What the spec asks |
|---|---|---|---|
| Version order when a part is only zeros | `stage-2/versioning.py`, `_crane_part` (unchanged in stages 3 and 4) | `0~rc1` sorts after `0`, and `1.0-0~1` after `1.0`; an advisory range from `0~rc1` to `0` is refused with 422 | `~` is older than the end of a run, so `0~rc1` is older than `0` |
| No step bound in one plan search | `stage-3/planner.py` and `dependency_solver.py` (also stage 4) | on a requirement chain that cannot be satisfied, with several newer versions per package, `POST /plans` takes 1.5 to 2 s for 10 packages and far longer beyond; the plan returned is correct (empty) | every request answers within 1 s |

How narrow the second one is: with one newer version per package, a chain of 40 packages answers in 0.2 s; with
two, 12 packages take 0.4 s and 16 take 4.5 s; with three, 10 packages take about 2 s.

## Reproduce both

Start any of stages 2 to 4 in a throwaway container as its RUN.md says, then:

```sh
python3 repro.py http://localhost:8080        # resets the service first
```

Output on stage 4 of this run (18 Dec 2026):

```
1. Version order when a part is only zeros (stage-2 spec, crane: '~ is older than the end of a run')
   advisory with range introduced 0~rc1, fixed 0: spec 201 (0~rc1 is older than 0); service 422 ...
2. A plan over an unsatisfiable chain of 10 packages, three newer versions each (limit 1 s)
   POST /plans: 201 in 1.55 s; upgrades [] (the empty plan is right; the time is the defect)
```

## Why the factory missed them

The kit's generator and sample checks never produce either input: no generated version has a part of only
zeros followed by `~`, and no generated quarter has such a chain. The band's own load fixtures used the largest
volumes the spec allows, not an input built to make one search as long as possible. Both defects are named in
FACTORY.md under known limits.
