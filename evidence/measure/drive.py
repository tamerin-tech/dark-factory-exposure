#!/usr/bin/env python3
"""Run a queue of simulator measurements against throwaway containers of our own stage folders.

Each job: one container (dfm-<queue>-<n>, localhost port only, CPU and memory capped), a list of
quarters played one after another, results appended to <out>.jsonl. Containers and images made here
are removed again; nothing else on the host is touched.

usage: [DOCKER="sudo -n docker"] [BASELINE_ENV="NAME=value"] [TMPFS=/data] drive.py <repo> <kit> <queue.json> <out.jsonl> <base port>
queue.json: [{"stage": 4, "variant": "shipped"|"baseline", "cpus": "2", "size": "default",
              "profiles": ["standard"], "seeds": [1, 2, 3]}, ...]
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

repo, kit, queue_path, out_path, base_port = sys.argv[1:6]
here = Path(__file__).resolve().parent
python = str(Path(kit) / ".venv" / "bin" / "python")
queue = json.loads(Path(queue_path).read_text())
name = Path(queue_path).stem
BASELINE = ("import planner, server; planner.select_upgrades = planner.select_baseline_upgrades; "
            "server.main()")


DOCKER = os.environ.get("DOCKER", "docker").split()  # e.g. DOCKER="sudo -n docker"
# Run A has no start option for the starting policy, so it is selected in the start command (BASELINE).
# A service that documents one is switched with it instead: BASELINE_ENV="EXPOSURE_POLICY=baseline".
BASELINE_ENV = os.environ.get("BASELINE_ENV", "")
# TMPFS=/data keeps the service's data folder in RAM: losses do not depend on the disk, and a small cloud
# disk out of burst credits no longer turns a disk sync into a 1 s stall. Latency is measured without it.
TMPFS = os.environ.get("TMPFS", "")


def docker(*args, check=True):
    return subprocess.run([*DOCKER, *args], check=check, capture_output=True, text=True)


def log(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


built = set()
for index, job in enumerate(queue):
    stage = job["stage"]
    image = f"dfm-{name}-stage-{stage}"  # one image per queue, so queues can overlap
    if image not in built:
        docker("build", "-q", "-t", image, str(Path(repo) / f"stage-{stage}"))
        built.add(image)
    container = f"dfm-{name}-{index}"
    port = int(base_port) + index
    docker("rm", "-f", container, check=False)
    command = ["run", "-d", "--name", container, "--cpus", str(job["cpus"]), "--memory", "3g",
               "-p", f"127.0.0.1:{port}:8080"]
    if TMPFS:
        command += ["--tmpfs", f"{TMPFS}:rw,size=1g,mode=1777"]
    if job["variant"] == "baseline" and BASELINE_ENV:
        command += ["-e", BASELINE_ENV, image]          # the service's own documented switch
    elif job["variant"] == "baseline":
        command += ["--entrypoint", "python", image, "-B", "-c", BASELINE]
    else:
        command += [image]
    docker(*command)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if urllib.request.urlopen(url + "/health", timeout=2).status == 200:
                break
        except OSError:
            time.sleep(0.2)
    else:
        log(f"{container}: never healthy")
        docker("rm", "-f", container, check=False)
        continue
    for profile in job["profiles"]:
        for seed in job["seeds"]:
            tag = f"{job['variant']}/cpus={job['cpus']}"
            run = subprocess.run(
                [python, "-B", str(here / "measure.py"), "--kit", kit, "--url", url, "--stage",
                 str(stage), "--profile", profile, "--size", job["size"], "--seed", str(seed),
                 "--tag", tag], capture_output=True, text=True)
            line = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else json.dumps(
                {"tag": tag, "stage": stage, "profile": profile, "size": job["size"],
                 "seed": seed, "audit": "CRASHED", "error": run.stderr[-300:]})
            with open(out_path, "a", encoding="utf-8") as out:
                out.write(line + "\n")
            row = json.loads(line)
            log(f"s{stage} {tag} {profile} {job['size']} seed {seed}: loss {row.get('loss')} "
                f"slowest {row.get('slowest')} audit {row.get('audit')}")
    docker("rm", "-f", container, check=False)
for image in built:
    docker("rmi", image, check=False)
log("QUEUE DONE")
