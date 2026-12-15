"""Compare two pinned planner callables on the same freshly seeded quarters."""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import random
import sys
import time
from pathlib import Path

from simulate import starting_policy


def play(world_module, quarter, select):
    class LocalPlannerWorld(world_module.World):
        slowest = 0.0

        def send(self, _path, _actor, body, *_status):
            self.accepted = body["day"]

        def compare(self):
            pass

        def plan(self, slots):
            self.accepted = self.day
            exposures = []
            for deployment, advisory, row in self.pairs():
                due = self.due(advisory, row["opened_day"], self.day)
                exposures.append({
                    "deployment_id": deployment, "advisory_id": advisory,
                    "package": row["package"], "version": row["version"],
                    "ranges": self.advisories[advisory]["ranges"],
                    "weight": self.risk(self.day, [(deployment, advisory, due)]),
                })
            request = {
                "day": self.day,
                "slots": slots,
                "deployments": {name: {"windows": row["windows"]} for name, row in self.deployments.items()},
                "releases": {name: sorted(versions, reverse=True)
                             for name, versions in self.releases.items()},
                "exposures": list(reversed(exposures)),
            }
            before = copy.deepcopy(request)
            started = time.monotonic()
            upgrades = select(**request)
            self.slowest = max(self.slowest, time.monotonic() - started)
            if request != before:
                raise AssertionError(f"day {self.day}: planner mutated its inputs")
            if not isinstance(upgrades, list) or len(upgrades) > slots:
                raise AssertionError(f"day {self.day}: invalid plan list or slot use")
            seen = set()
            for row in upgrades:
                if not isinstance(row, dict) or set(row) != {"deployment_id", "package", "version"}:
                    raise AssertionError(f"day {self.day}: unexpected upgrade shape")
                self.allowed(row, seen)
            if len(upgrades) < slots:
                for deployment, advisory, row in self.pairs():
                    if (deployment, row["package"]) not in seen and self.windowed(deployment):
                        if self.closers(advisory, row):
                            raise AssertionError(f"day {self.day}: slots remain with an eligible upgrade")
            for row in upgrades:
                self.truth[row["deployment_id"]][row["package"]] = row["version"]

    class NoService:
        def reset(self, _body):
            pass

    world = LocalPlannerWorld(quarter, NoService(), 1)
    started = time.monotonic()
    result = world.play()
    return result.loss, world.slowest, time.monotonic() - started


def load_planner(path):
    sys.path.insert(0, str(path.parent.resolve()))
    spec = importlib.util.spec_from_file_location("pinned_planner", path)
    if spec is None or spec.loader is None:
        raise ValueError("The recorded planner revision has no importable planner")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--planner", type=Path, required=True)
    parser.add_argument("--test-materials", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.test_materials.resolve() / "challenges/exposure/test"))
    import world_1

    planner = load_planner(args.planner)
    rng = random.Random(args.seed)
    wins = 0
    timings_met = True
    profiles = ("default", "largest", "default", "largest", "default")
    for profile in profiles:
        seed = rng.randrange(2 ** 32, 2 ** 64)
        sizes = {} if profile == "default" else world_1.largest()
        quarter = world_1.make_quarter(seed, **sizes)
        baseline, baseline_max, baseline_wall = play(world_1, quarter, planner.select_upgrades)
        independent = starting_policy(world_1, quarter)
        if baseline != independent:
            raise AssertionError(f"seed {seed}: pinned §14 loss {baseline} vs independent {independent}")
        candidate, candidate_max, candidate_wall = play(
            world_1, quarter, planner.select_weighted_upgrades)
        wins += candidate < baseline
        timings_met = timings_met and max(baseline_max, candidate_max) <= 0.5
        print(json.dumps({
            "profile": profile,
            "seed": seed,
            "baseline_loss": baseline,
            "candidate_loss": candidate,
            "baseline_max_seconds": round(baseline_max, 6),
            "candidate_max_seconds": round(candidate_max, 6),
            "baseline_world_seconds": round(baseline_wall, 3),
            "candidate_world_seconds": round(candidate_wall, 3),
        }, sort_keys=True), flush=True)
    print(json.dumps({
        "master_seed": args.seed, "pairs": len(profiles), "wins": wins,
        "planner_half_limit_met": timings_met,
        "qualification": timings_met and wins > len(profiles) // 2,
    }, sort_keys=True), flush=True)
    return 0 if timings_met else 1


if __name__ == "__main__":
    raise SystemExit(main())
