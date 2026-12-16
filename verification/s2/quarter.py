"""Play paired Stage 2 HTTP workloads with the supplied simulator and audit."""

import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path


def play(simulator, url, seed, size, policy):
    class TimedHttp(simulator.Http):
        reset_seconds = 0.0

        def reset(self, body):
            started = time.monotonic()
            super().reset(body)
            self.reset_seconds = time.monotonic() - started
            if self.reset_seconds > 5:
                raise simulator.WorldError(f"reset exceeded 5s: {self.reset_seconds:.3f}s")

    configuration = simulator.largest() if size == "maximum" else {}
    quarter = simulator.make_quarter(seed, **configuration)
    client = TimedHttp(url, limit=0.5)
    started = time.monotonic()
    try:
        world = simulator.World(quarter, client, 2)
        result = world.play()
        played = time.monotonic()
        simulator.audit(world)
        checked = time.monotonic()
    except Exception as error:
        message = re.sub(r"\b[0-9a-fA-F]{24,}\b", "[redacted]", str(error))
        raise RuntimeError(f"{size} {policy} seed {seed} {type(error).__name__}: {message[:1200]}") from None
    finally:
        client.close()
    return {
        "profile": "stage-2", "policy": policy, "size": size, "seed": seed,
        "days": result.days, "loss": result.loss, "audit": "passed",
        "deployments": len(quarter["reset"]["deployments"]), "teams": len(quarter["reset"]["teams"]),
        "advisories": sum(len(day["advisories"]) for day in quarter["days"]),
        "releases": sum(len(day["releases"]) for day in quarter["days"]),
        "yanks": sum(len(day.get("yanks", [])) for day in quarter["days"]),
        "freezes": sum(len(day.get("freezes", [])) for day in quarter["days"]),
        "calls": client.calls, "slowest": round(client.slowest, 6),
        "reset_seconds": round(client.reset_seconds, 6),
        "play_seconds": round(played - started, 6),
        "audit_seconds": round(checked - played, 6),
        "total_seconds": round(checked - started, 6),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator-directory", required=True, type=Path)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--seed", action="append", required=True, type=int)
    parser.add_argument("--maximum-seed", required=True, type=int)
    args = parser.parse_args()
    if len(args.seed) != 2 or len(set(args.seed + [args.maximum_seed])) != 3:
        parser.error("use two distinct default seeds and a distinct maximum seed")
    sys.path.insert(0, str(args.simulator_directory))
    simulator = importlib.import_module("world_2")
    held = importlib.import_module("held")
    roles = [("baseline", args.baseline), ("candidate", args.candidate)]
    paired_losses = {"default": [], "maximum": []}
    started = time.monotonic()
    for ordinal, seed in enumerate([*args.seed, args.maximum_seed]):
        size = "default" if ordinal < 2 else "maximum"
        values = {}
        for policy, url in (roles if ordinal == 0 else roles[::-1]):
            row = play(simulator, url, seed, size, policy)
            print(json.dumps(row, sort_keys=True), flush=True)
            values[policy] = row["loss"]
        baseline, candidate = values["baseline"], values["candidate"]
        score = held.quarter_score(candidate, baseline)
        print(json.dumps({
            "size": size, "seed": seed, "start_loss": baseline, "candidate_loss": candidate,
            "score": score, "loss_delta": candidate - baseline,
        }, sort_keys=True), flush=True)
        paired_losses[size].append((baseline, candidate))
    print(f"Paired simulator total wall seconds: {time.monotonic() - started:.3f}", flush=True)
    for size, losses in paired_losses.items():
        baseline, candidate = map(sum, zip(*losses, strict=True))
        if candidate > baseline:
            print(f"Candidate loss exceeded starting-policy loss at {size} size", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
