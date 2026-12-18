# The operator's measurements, and how to repeat them

Made outside the band, on the unmodified stage folders: stages 1 to 3 on copies of the closed folders while
later stages were still being built, stage 4 and the latency runs after the final report. Nothing here is part of the
delivered services.

| File | What it is |
|---|---|
| `results-run-c.md` | The tables: score per stage on two seed sets, the earlier run B on the same fresh seeds, largest-size latency at three CPU caps, totals |
| `raw/run-c-*.jsonl` | One JSON line per simulator quarter played against this repository's stage folders (527 in all) |
| `raw/run-b-fresh.jsonl` | The earlier run B (branch `run-b`) on the same fresh seeds |
| `measure.py` | Plays one seeded quarter of the kit's simulator against a running service and prints the loss, the audit result and the slowest requests |
| `drive.py` | Runs a queue of quarters against throwaway containers, with the shipped planner or the spec's starting policy |
| `fresh.json`, `score.json`, `xcheck.json`, `latency.json` | The queues: fresh seeds per stage and profile; the fixed set every run was measured on; cross-check seeds; largest-size quarters at 2, 1 and 0.5 CPUs |
| `fresh_summary.py`, `summarize.py` | Turn the JSON lines into per-stage scores |
| `shots.py` | Screenshots of the dashboard in every state, at three widths (`../screens/`) |

## What was measured

1. **Score.** For each stage folder, seeded quarters of that stage's simulator (`world_N`), every profile,
   default size, played against the folder as shipped and against the same image started with the starting
   policy (`-e EXPOSURE_POLICY=baseline`, the switch each stage's RUN.md documents). Score per quarter as the
   kit's `held.quarter_score`: 100 x (start loss - loss) / start loss. Two seed sets: fresh seeds chosen on
   18 Dec before this run's result existed (`fresh.json`), and the fixed set used for every run of this factory
   (`score.json`, `xcheck.json`).
2. **Slower machines.** Largest-size quarters (180 days, 300 deployments) with the container capped at 2, 1
   and 0.5 CPUs (the judges allow 2): the slowest request, and whether the loss changes with the cap.
3. **Broken quarters.** 357 further default-size quarters with the shipped planner, to look for a failed
   audit or a slow request.

## Repeat it

Needs Linux, Docker, Python 3.12 and the kickoff kit with its venv. `<kit>` is the kit checkout, `<repo>` a
normal clone of this repository (umask 022).

```sh
export BASELINE_ENV="EXPOSURE_POLICY=baseline"     # the documented switch for the starting policy
python3 drive.py <repo> <kit> fresh.json   out/fresh.jsonl   19110
python3 drive.py <repo> <kit> score.json   out/score.jsonl   19210
python3 drive.py <repo> <kit> xcheck.json  out/xcheck.jsonl  19310
python3 drive.py <repo> <kit> latency.json out/latency.jsonl 19410
python3 fresh_summary.py "run C" out/fresh.jsonl
python3 summarize.py out/score.jsonl out/xcheck.jsonl out/latency.jsonl

# one quarter by hand, against a service started as stage-4/RUN.md says
<kit>/.venv/bin/python measure.py --kit <kit> --url http://localhost:8080 --stage 4 \
    --profile interrupted --size largest --seed 1216011
```

Prefix `DOCKER="sudo -n docker"` if your user is not in the docker group. Each queue builds its own images,
uses localhost ports from the number given, and removes its containers. A default-size quarter takes 20 to
60 s, a largest one two to three minutes.

`TMPFS=/data` keeps a service's data folder in memory. The score queues here ran with it, the latency queue
without it. Reason: on a small cloud disk, two queues at once made single requests of 5 to 12 ms wait up to a
second for a disk sync, which the simulator counts as a late answer. The services sync to disk on every commit
(SQLite, write-ahead log, `synchronous = FULL`). Losses do not depend on the disk; latency is reported from the
real disk, measured alone.

Screenshots: start stage 4 and load the sample fleet as its RUN.md says (one command), then, with the kit's
runner image:

```sh
docker run --rm --network host -v "$PWD/shots.py:/work/shots.py:ro" -v "$PWD/shots:/out" \
    df-harness-runner python3 /work/shots.py http://127.0.0.1:8080 <ops token> /out --mask
```
