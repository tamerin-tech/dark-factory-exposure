"""Run the supplied Stage 2 simulator with default, largest, or smoke parameters."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path


def load_sanitizer():
    source = Path(__file__).resolve().parents[1] / "s1" / "simulate.py"
    spec = importlib.util.spec_from_file_location("stage1_simulator_runner", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.sanitized_error


def starting_policy(world_module, quarter):
    class ReferenceWorld(world_module.World):
        def send(self, _path, _actor, body, *_expected):
            self.accepted = body["day"]

        def compare(self):
            pass

        def plan(self, slots):
            self.accepted = self.day
            ranked = []
            for deployment, advisory, exposure in self.pairs():
                if self.windowed(deployment):
                    due = self.due(advisory, exposure["opened_day"], self.day)
                    weight = self.risk(self.day, [(deployment, advisory, due)])
                    ranked.append((-weight, deployment, advisory, exposure))
            pairs = set()
            groups = set()
            taken = 0
            for _, deployment, advisory, exposure in sorted(ranked):
                key = exposure["package"]
                pair = deployment, key
                if pair in pairs:
                    continue
                targets = sorted(self.closers(advisory, exposure),
                                 key=lambda value: world_module.order(key.split("/")[0], value))
                for target in targets:
                    ecosystem = key.split("/")[0]
                    group = (key, world_module.order(ecosystem, target))
                    added_cost = int(ecosystem == "plain" or group not in groups)
                    if taken + added_cost > slots:
                        continue
                    taken += added_cost
                    groups.add(group)
                    pairs.add(pair)
                    self.truth[deployment][key] = target
                    break

    class NoService:
        def reset(self, _body):
            pass

    return ReferenceWorld(quarter, NoService(), 2).play().loss


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--test-materials", type=Path, required=True)
    parser.add_argument("--profile", choices=("smoke", "default", "largest"), required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.test_materials.resolve() / "challenges" / "exposure" / "test"))
    import world_2

    profiles = {"smoke": {"deployments": 12, "teams": 3, "packages": 10, "advisories": 24, "days": 10},
                "default": {}, "largest": world_2.largest()}
    sizes = profiles[args.profile]
    quarter = world_2.make_quarter(args.seed, **sizes)
    service = world_2.Http(args.url)
    started = time.monotonic()
    try:
        world = world_2.World(quarter, service, 2)
        world.play()
        world_2.audit(world)
    except Exception as error:
        print(load_sanitizer()(error, quarter), file=sys.stderr)
        return 1
    finally:
        service.close()
    elapsed = time.monotonic() - started
    events = quarter["days"]
    baseline = starting_policy(world_2, quarter)
    margin_met = service.slowest <= world_2.REQUEST_LIMIT / 2
    print(json.dumps({
        "profile": args.profile, "seed": args.seed, "requested_sizes": sizes, "audit": "passed",
        "days": world.result.days, "deployments": len(quarter["reset"]["deployments"]),
        "teams": len(quarter["reset"]["teams"]),
        **{kind: sum(len(day.get(kind, ())) for day in events)
           for kind in ("releases", "advisories", "yanks", "freezes")},
        "loss": world.result.loss, "starting_policy_loss": baseline,
        "requests": service.calls, "slowest_seconds": round(service.slowest, 6),
        "wall_seconds": round(elapsed, 3),
        "projected_180_day_seconds": round(elapsed * 180 / world.result.days, 3),
        "half_limit_met": margin_met,
    }, sort_keys=True), flush=True)
    return 0 if margin_met else 1


if __name__ == "__main__":
    raise SystemExit(main())
