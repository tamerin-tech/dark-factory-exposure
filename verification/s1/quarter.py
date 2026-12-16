"""Run and audit fresh Stage 1 quarters through the supplied simulator."""

import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path


def run(simulation, url, seed, size, policy):
    class TimedHttp(simulation.Http):
        reset_seconds = 0.0

        def reset(self, body):
            started = time.monotonic()
            super().reset(body)
            self.reset_seconds = time.monotonic() - started
            if self.reset_seconds > 5:
                raise simulation.WorldError(f"reset took {self.reset_seconds:.3f}s, limit 5s")

    arguments = simulation.largest() if size == "maximum" else {}
    quarter = simulation.make_quarter(seed, **arguments)
    http = TimedHttp(url, limit=0.5)
    started = time.monotonic()
    try:
        world = simulation.World(quarter, http, 1)
        outcome = world.play()
        played = time.monotonic()
        simulation.audit(world)
        checked = time.monotonic()
    except Exception as exc:
        message = re.sub(r"\b[0-9a-fA-F]{24,}\b", "[redacted]", str(exc))
        for field in ("feed_token", "scanner_token", "ops_token"):
            message = message.replace(quarter["reset"][field], "[redacted]")
        for team in quarter["reset"]["teams"]:
            message = message.replace(team["token"], "[redacted]")
        for day in quarter["days"]:
            for rotation in day["tokens"]:
                message = message.replace(rotation["token"], "[redacted]")
        raise RuntimeError(
            f"{policy} {size} quarter seed {seed}: {type(exc).__name__}: {message[:1500]}"
        ) from None
    finally:
        http.close()
    return {
        "profile": "stage-1",
        "policy": policy,
        "size": size,
        "seed": seed,
        "days": outcome.days,
        "deployments": len(quarter["reset"]["deployments"]),
        "teams": len(quarter["reset"]["teams"]),
        "advisories": sum(len(day["advisories"]) for day in quarter["days"]),
        "packages": len({row["package"] for day in quarter["days"] for row in day["releases"]}),
        "releases": sum(len(day["releases"]) for day in quarter["days"]),
        "loss": outcome.loss,
        "calls": http.calls,
        "slowest": round(http.slowest, 6),
        "reset_seconds": round(http.reset_seconds, 6),
        "play_seconds": round(played - started, 6),
        "audit_seconds": round(checked - played, 6),
        "total_seconds": round(checked - started, 6),
        "audit": "passed",
    }


def pair(simulation, held, candidate_url, baseline_url, seed, size, candidate_first=False):
    endpoints = [("baseline", baseline_url), ("candidate", candidate_url)]
    if candidate_first:
        endpoints.reverse()
    rows = {}
    for policy, url in endpoints:
        row = run(simulation, url, seed, size, policy)
        print(json.dumps(row, sort_keys=True), flush=True)
        rows[policy] = row
    baseline, candidate = rows["baseline"]["loss"], rows["candidate"]["loss"]
    score = held.quarter_score(candidate, baseline)
    print(json.dumps({
        "size": size, "seed": seed, "start_loss": baseline, "candidate_loss": candidate,
        "score": score, "loss_delta": candidate - baseline,
    }, sort_keys=True), flush=True)
    return baseline, candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator-directory", type=Path, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--seed", action="append", required=True, type=int)
    parser.add_argument("--maximum-seed", required=True, type=int)
    parser.add_argument("--wall-budget", type=float)
    options = parser.parse_args()
    if len(options.seed) != 2 or len(set(options.seed + [options.maximum_seed])) != 3:
        parser.error("provide two distinct default seeds and a distinct maximum seed")
    sys.path.insert(0, str(options.simulator_directory))
    simulation = importlib.import_module("world_1")
    held = importlib.import_module("held")
    started = time.monotonic()
    default_losses = []
    for index, seed in enumerate(options.seed):
        default_losses.append(pair(simulation, held, options.candidate, options.baseline,
                                   seed, "default", candidate_first=index % 2 == 1))
    maximum = pair(simulation, held, options.candidate, options.baseline, options.maximum_seed,
                   "maximum", candidate_first=True)
    elapsed = time.monotonic() - started
    print(f"Paired simulator total wall seconds: {elapsed:.3f}", flush=True)
    if options.wall_budget is not None and elapsed > options.wall_budget:
        print(f"Paired simulator exceeded its wall budget of {options.wall_budget:g}s", flush=True)
        return 1
    start, candidate = map(sum, zip(*default_losses, strict=True))
    if candidate > start or maximum[1] > maximum[0]:
        print("Candidate loss exceeded starting-policy loss in a measured configuration", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
