"""Run the Stage 1 black-box checks against a resource-limited Docker image."""

import argparse
from contextlib import contextmanager
import importlib
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

from contract import (
    FULL,
    KNOWN_BEARERS,
    SMOKE,
    Http,
    follow_history,
    make_history,
    plan_fixture,
    redacted,
    require,
    run_groups,
    state_transfer,
)


def docker(*args, check=True):
    result = subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=35,
    )
    if check:
        require(result.returncode == 0, f"docker {args[0]} exited {result.returncode}")
    return result


def startup(name, started, *, port):
    published = docker("port", name, f"{port}/tcp", check=False).stdout.strip()
    addresses = [f"http://{entry}" for entry in published.splitlines() if entry.startswith("127.0.0.1:")]
    ip = docker(
        "inspect",
        "--format",
        "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
        name,
    ).stdout.strip()
    if ip:
        addresses.append(f"http://{ip}:{port}")
    require(addresses, "container has no usable local HTTP address")
    clients = [Http(address) for address in addresses]
    while monotonic() - started < 30:
        for client in clients:
            try:
                if client.get("/health", None).status == 200:
                    elapsed = monotonic() - started
                    require(elapsed <= 30, f"healthy after {elapsed:.3f}s")
                    print(f"PASS container healthy after {elapsed:.3f}s", flush=True)
                    return client
            except AssertionError:
                pass
        sleep(0.05)
    raise AssertionError("container did not return healthy HTTP within 30s")


@contextmanager
def service(image, variant):
    name = f"examiner-s1-{uuid4().hex[:12]}"
    net = f"{name}-isolated"
    port = 18283
    docker("network", "create", "--internal", net)
    try:
        require(
            docker("network", "inspect", "--format", "{{.Internal}}", net).stdout.strip() == "true",
            "container network is not internal",
        )
        started = monotonic()
        docker(
            "run", "--detach", "--name", name, "--network", net,
            "--cpus", "2", "--memory", "3g", "--memory-swap", "3g",
            "-p", f"127.0.0.1::{port}", "-e", f"PORT={port}",
            "-e", f"EXPOSURE_POLICY={variant}", image,
        )
        joined = docker(
            "inspect",
            "--format",
            "{{range $key, $value := .NetworkSettings.Networks}}{{$key}} {{end}}",
            name,
        ).stdout.split()
        require(joined == [net], "runtime joined a network with egress")
        print("PASS isolated runtime network, 2 vCPU and 3 GiB memory", flush=True)
        yield name, port, startup(name, started, port=port)
    finally:
        docker("rm", "-f", name, check=False)
        docker("network", "rm", net, check=False)


def check_logs(name):
    result = docker("logs", name)
    log = result.stdout + result.stderr
    leaked_count = sum(value in log for value in KNOWN_BEARERS)
    require(leaked_count == 0, f"container logs disclose {leaked_count} submitted credential values")
    require(
        not re.search(r"authorization\s*[\x22\x27]?\s*:\s*[\x22\x27]?bearer\s", log, re.I),
        "container logs contain an authorization header",
    )
    print("PASS log scan for submitted credential values and authorization headers", flush=True)


def hard_restart(name, port, http):
    original = make_history(http)
    follow_history(http, original)
    docker("kill", "--signal", "KILL", name)
    exit_code = docker("inspect", "--format", "{{.State.ExitCode}}", name).stdout.strip()
    require(exit_code == "137", f"hard shutdown Docker exit was {exit_code}")
    started = monotonic()
    docker("start", name)
    restored = startup(name, started, port=port)
    follow_history(restored, original)
    print("PASS same-container hard restart and successful/refused replay", flush=True)


def run_contract(image, full):
    failures = 0
    with service(image, "optimized") as (name, port, http):
        failures += run_groups(http, FULL if full else SMOKE)
        try:
            if full:
                hard_restart(name, port, http)
                with service(image, "optimized") as (receiver_name, _, receiver):
                    state_transfer(http, receiver)
                    check_logs(receiver_name)
                    print("PASS transfer into an independent service", flush=True)
            check_logs(name)
        except (AssertionError, TypeError, KeyError, ValueError) as error:
            print(redacted(f"FAIL durability, transfer or logs: {error}"), flush=True)
            failures += 1
    with service(image, "baseline") as (name, _, http):
        try:
            plan_fixture(http, baseline=True)
            check_logs(name)
            print("PASS section 14 baseline through HTTP", flush=True)
        except (AssertionError, TypeError, KeyError, ValueError) as error:
            print(redacted(f"FAIL baseline: {error}"), flush=True)
            failures += 1
    return bool(failures)


def sim_bearers(value):
    if isinstance(value, dict):
        for field, item in value.items():
            if (field == "token" or field.endswith("_token")) and isinstance(item, str):
                yield item
            else:
                yield from sim_bearers(item)
    elif isinstance(value, list):
        for item in value:
            yield from sim_bearers(item)


def play_quarter(world, quarter, client):
    class MeasuredHttp(world.Http):
        def reset(self, body):
            started = monotonic()
            super().reset(body)
            require(monotonic() - started <= 5, "simulator reset exceeded 5s")

    started = monotonic()
    endpoint = f"http://{client.hostname}:{client.port}"
    http = MeasuredHttp(endpoint, limit=0.5)
    try:
        sim = world.World(quarter, http, 1)
        result = sim.play()
        world.audit(sim)
        require(http.slowest <= 0.5, "simulator request exceeded 0.5s")
        return result.loss, result.days, http.calls, http.slowest, monotonic() - started
    finally:
        http.close()


def run_scores(image, simulator_dir, workload, seeds):
    sys.path.insert(0, str(Path(simulator_dir).resolve(strict=True)))
    world = importlib.import_module("world_1")
    scorer = importlib.import_module("held")
    settings = world.largest() if workload == "largest" else {}
    print("size seed baseline_loss candidate_loss score days baseline_calls candidate_calls baseline_peak_s candidate_peak_s baseline_wall_s candidate_wall_s", flush=True)
    baseline_total = 0
    candidate_total = 0
    for seed in seeds:
        quarter = world.make_quarter(seed, **settings)
        KNOWN_BEARERS.update(sim_bearers(quarter))
        with service(image, "baseline") as (name, _, http):
            baseline = play_quarter(world, quarter, http)
            check_logs(name)
        with service(image, "optimized") as (name, _, http):
            candidate = play_quarter(world, quarter, http)
            check_logs(name)
        baseline_loss, days, base_calls, base_peak, base_time = baseline
        candidate_loss, candidate_days, cand_calls, cand_peak, cand_time = candidate
        require(days == candidate_days, "paired run lengths differ")
        require(baseline_loss > 0, "zero baseline loss cannot be scored by held.quarter_score")
        score = scorer.quarter_score(candidate_loss, baseline_loss)
        print(
            f"{workload} {seed} {baseline_loss} {candidate_loss} {score:.1f} {days} "
            f"{base_calls} {cand_calls} {base_peak:.4f} {cand_peak:.4f} "
            f"{base_time:.2f} {cand_time:.2f}",
            flush=True,
        )
        baseline_total += baseline_loss
        candidate_total += candidate_loss
    require(
        candidate_total <= baseline_total,
        f"{workload} paired total loss {candidate_total} exceeded baseline {baseline_total}",
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--mode", choices=("smoke", "full", "score"), required=True)
    parser.add_argument("--simulator-dir")
    parser.add_argument("--workload", choices=("default", "largest"), default="default")
    parser.add_argument("--seed", type=int, action="append")
    args = parser.parse_args()
    if args.mode == "score":
        if not args.simulator_dir or not args.seed:
            parser.error("score mode requires --simulator-dir and at least one --seed")
        return run_scores(args.image, args.simulator_dir, args.workload, args.seed)
    return run_contract(args.image, full=args.mode == "full")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(redacted(f"FAIL gate: {error}"), flush=True)
        sys.exit(1)
