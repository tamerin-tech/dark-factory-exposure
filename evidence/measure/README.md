# The operator's measurements, and how to repeat them

Made after the run, outside the band, on the unmodified stage folders. Nothing here is part of the
delivered services.

| File | What it is |
|---|---|
| `results-run-b.md`, `results-run-a.md` | Score per quarter and per stage, slowest requests: this repository's run and the earlier run A (branch `run-a`) |
| `raw/*.jsonl` | One JSON line per simulator quarter played (196 in all) |
| `measure.py` | Plays one seeded quarter of the kit's simulator against a running service and prints the loss, the audit result and the slowest requests |
| `drive.py` | Runs a queue of quarters against throwaway containers, with the shipped planner or the spec's starting policy |
| `score.json`, `latency.json`, `xcheck.json` | The queues: fresh seeds per stage and profile; largest-size quarters at 2, 1 and 0.5 CPUs; seeds other entries publish |
| `summarize.py` | Turns the JSON lines into the tables |
| `shots.py` | Screenshots of the dashboard in every state, at three widths (`../screens/`) |

## What was measured

1. **Score.** For each stage folder, fresh seeded quarters of that stage's simulator (`world_N`), every profile,
   default size, played against the folder as shipped and against the same image with the starting policy.
   Score per quarter as the kit's `held.quarter_score`: 100 x (start loss - loss) / start loss.
2. **The zero mark.** The same starting policy on ten quarters for which other public entries publish their
   starting-policy loss: identical on 10 of 10 for this run.
3. **Slower machines.** Largest-size quarters (180 days, 300 deployments) with the container capped at 2, 1
   and 0.5 CPUs (the judges allow 2): the slowest request, and whether the loss changes with the cap.

## Repeat it

Needs Linux, Docker, Python 3.12 and the kickoff kit with its venv. `<kit>` is the kit checkout, `<repo>` a
normal clone of this repository (umask 022).

```sh
export BASELINE_ENV="EXPOSURE_POLICY=baseline"     # this run's documented switch (leave unset for branch run-a)
python3 drive.py <repo> <kit> score.json   out/score.jsonl   19110
python3 drive.py <repo> <kit> latency.json out/latency.jsonl 19210
python3 drive.py <repo> <kit> xcheck.json  out/xcheck.jsonl  19150
python3 summarize.py out/score.jsonl out/latency.jsonl out/xcheck.jsonl

# one quarter by hand, against a service started as stage-4/RUN.md says
<kit>/.venv/bin/python measure.py --kit <kit> --url http://localhost:8080 --stage 4 \
    --profile interrupted --size largest --seed 1216011
```

Prefix `DOCKER="sudo -n docker"` if your user is not in the docker group. Each queue builds its own images,
uses localhost ports from the number given, and removes its containers. A default-size quarter takes 20 to
60 s, a largest one about two minutes; the three queues took about 75 minutes on a 4-vCPU and an 8-vCPU VM.

Screenshots: start stage 4 and load data as its RUN.md says (or with `../see_it_with_data.py` for 30 simulated
days), then, with the kit's runner image:

```sh
docker run --rm --network host -v "$PWD/shots.py:/work/shots.py:ro" -v "$PWD/shots:/out" \
    df-harness-runner python3 /work/shots.py http://127.0.0.1:8080 <ops token> /out --mask
```
