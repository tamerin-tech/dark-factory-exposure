"""Play and audit independent paired Stage 3 workloads through HTTP."""

import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path


def seed_group(text):
    parts = text.split(":")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("expected PROFILE:DEFAULT_A:DEFAULT_B:MAXIMUM")
    try:
        return parts[0], tuple(int(item) for item in parts[1:])
    except ValueError:
        raise argparse.ArgumentTypeError("seeds must be integers") from None


def play(simulation, url, seed, size, profile, policy):
    class TimedHttp(simulation.Http):
        reset_seconds = 0.0

        def reset(self, body):
            started = time.monotonic()
            super().reset(body)
            self.reset_seconds = time.monotonic() - started
            if self.reset_seconds > 5:
                raise simulation.WorldError(f"reset exceeded 5s: {self.reset_seconds:.3f}s")

    config = simulation.largest(profile) if size == "maximum" else {}
    quarter = simulation.make_quarter(seed, profile=profile, **config)
    http = TimedHttp(url, limit=0.5)
    started = time.monotonic()
    try:
        world = simulation.World(quarter, http, 3)
        result = world.play()
        played = time.monotonic()
        simulation.audit(world)
        checked = time.monotonic()
    except Exception as error:
        message = re.sub(r"\b[0-9a-fA-F]{24,}\b", "[redacted]", str(error))
        raise RuntimeError(
            f"{profile} {size} {policy} seed {seed}: {type(error).__name__}: {message[:1600]}"
        ) from None
    finally:
        http.close()
    releases = [row for day in quarter["days"] for row in day["releases"]]
    return {
        "profile": profile, "size": size, "policy": policy, "seed": seed,
        "loss": result.loss, "days": result.days, "deployments": len(quarter["reset"]["deployments"]),
        "teams": len(quarter["reset"]["teams"]), "releases": len(releases),
        "packages": len({(row.get("ecosystem", "plain"), row["package"]) for row in releases}),
        "requirements": sum(len(row.get("requires", [])) for row in releases),
        "advisories": sum(len(day["advisories"]) for day in quarter["days"]),
        "audit": "passed", "calls": http.calls, "slowest": round(http.slowest, 6),
        "reset_seconds": round(http.reset_seconds, 6), "play_seconds": round(played - started, 6),
        "audit_seconds": round(checked - played, 6), "total_seconds": round(checked - started, 6),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator-directory", type=Path, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--seed-group", type=seed_group, action="append", required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.simulator_directory))
    simulation = importlib.import_module("world_3")
    held = importlib.import_module("held")
    groups = dict(args.seed_group)
    all_seeds = [seed for _, seeds in args.seed_group for seed in seeds]
    if (tuple(sorted(groups)) != tuple(sorted(simulation.PROFILES))
            or len(args.seed_group) != len(groups) or len(set(all_seeds)) != len(all_seeds)):
        parser.error("supply one distinct three-seed group for each simulator profile")

    started = time.monotonic()
    outcomes = {}
    standard_order = (("baseline", args.baseline), ("candidate", args.candidate))
    for profile in simulation.PROFILES:
        for index, seed in enumerate(groups[profile]):
            size = "default" if index < 2 else "maximum"
            rows = {}
            for policy, url in standard_order if index % 2 == 0 else standard_order[::-1]:
                row = play(simulation, url, seed, size, profile, policy)
                print(json.dumps(row, sort_keys=True), flush=True)
                rows[policy] = row
            starting, selected = rows["baseline"]["loss"], rows["candidate"]["loss"]
            outcomes.setdefault((profile, size), []).append((starting, selected))
            print(json.dumps({
                "profile": profile, "size": size, "seed": seed,
                "start_loss": starting, "candidate_loss": selected,
                "score": held.quarter_score(selected, starting), "loss_delta": selected - starting,
            }, sort_keys=True), flush=True)
    print(f"Paired simulator total wall seconds: {time.monotonic() - started:.3f}", flush=True)
    failures = [
        (profile, size) for (profile, size), pairs in outcomes.items()
        if sum(selected for _, selected in pairs) > sum(starting for starting, _ in pairs)
    ]
    for profile, size in failures:
        print(f"Candidate exceeded starting-policy loss in {profile} {size}", file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
