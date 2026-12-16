"""Run fresh Stage 4 starting and candidate policies through HTTP."""

import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path


def seed_group(value):
    profile, *values = value.split(":")
    if len(values) != 3:
        raise argparse.ArgumentTypeError("expected PROFILE:DEFAULT_A:DEFAULT_B:MAXIMUM")
    try:
        return profile, tuple(int(item) for item in values)
    except ValueError:
        raise argparse.ArgumentTypeError("seeds must be integers") from None


def print_row(row):
    print(json.dumps(row, sort_keys=True), flush=True)


def play(simulator, url, profile, size, policy, seed):
    class TimedHttp(simulator.Http):
        reset_seconds = 0.0

        def reset(self, body):
            started = time.monotonic()
            super().reset(body)
            self.reset_seconds = time.monotonic() - started
            if self.reset_seconds > 5:
                raise simulator.WorldError(
                    f"reset exceeded 5s: {self.reset_seconds:.3f}s"
                )

    http = TimedHttp(url, limit=0.5)
    row = {"policy": policy, "profile": profile, "size": size, "seed": seed}
    started = time.monotonic()
    try:
        options = simulator.largest(profile) if size == "maximum" else {}
        quarter = simulator.make_quarter(seed, profile=profile, **options)
        world = simulator.World(quarter, http, 4)
        result = world.play()
        played = time.monotonic()
        simulator.audit(world)
        checked = time.monotonic()
        releases = [release for day in quarter["days"] for release in day["releases"]]
        row.update(
            audit="passed",
            loss=result.loss,
            days=result.days,
            teams=len(quarter["reset"]["teams"]),
            deployments=len(quarter["reset"]["deployments"]),
            packages=len(
                {
                    (release.get("ecosystem", "plain"), release["package"])
                    for release in releases
                }
            ),
            releases=len(releases),
            advisories=sum(len(day["advisories"]) for day in quarter["days"]),
            calls=http.calls,
            slowest=round(http.slowest, 6),
            reset_seconds=round(http.reset_seconds, 6),
            audit_seconds=round(checked - played, 6),
            play_seconds=round(played - started, 6),
            total_seconds=round(checked - started, 6),
        )
    except Exception as error:
        safe = re.sub(r"\b[0-9a-fA-F]{24,}\b", "[redacted]", str(error))
        row.update(
            audit="failed",
            error=f"{type(error).__name__}: {safe[:1200]}",
            total_seconds=round(time.monotonic() - started, 6),
        )
    finally:
        http.close()
    print_row(row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator-directory", type=Path, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--seed-group", type=seed_group, action="append", required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.simulator_directory))
    simulator = importlib.import_module("world_4")
    held = importlib.import_module("held")
    groups = dict(args.seed_group)
    seeds = [seed for _, values in args.seed_group for seed in values]
    if (
        set(groups) != set(simulator.PROFILES)
        or len(args.seed_group) != len(groups)
        or len(seeds) != len(set(seeds))
    ):
        parser.error("supply one unique three-seed group for each Stage 4 profile")

    started = time.monotonic()
    order = (("baseline", args.baseline), ("candidate", args.candidate))
    comparisons = {}
    failures = 0
    for profile in simulator.PROFILES:
        for index, seed in enumerate(groups[profile]):
            size = "default" if index < 2 else "maximum"
            rows = {
                policy: play(simulator, url, profile, size, policy, seed)
                for policy, url in (order if index % 2 == 0 else order[::-1])
            }
            if any(row["audit"] != "passed" for row in rows.values()):
                failures += 1
                continue
            start_loss, candidate_loss = (rows[policy]["loss"] for policy, _ in order)
            delta = candidate_loss - start_loss
            comparisons.setdefault((profile, size), []).append(delta)
            print_row(
                {
                    "profile": profile,
                    "size": size,
                    "seed": seed,
                    "start_loss": start_loss,
                    "candidate_loss": candidate_loss,
                    "loss_delta": delta,
                    "score": held.quarter_score(candidate_loss, start_loss),
                }
            )
    for (profile, size), deltas in comparisons.items():
        if sum(deltas) > 0:
            failures += 1
            print(f"Candidate exceeded starting loss in {profile} {size}", flush=True)
    print(
        f"Stage 4 paired simulator wall seconds: {time.monotonic() - started:.3f}",
        flush=True,
    )
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
