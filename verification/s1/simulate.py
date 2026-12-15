"""Run the supplied Stage 1 simulator and compare loss with §14."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path


class ReferenceReset:
    def reset(self, _body):
        pass


def starting_policy(world_module, quarter):
    class ReferenceWorld(world_module.World):
        def send(self, _path, _actor, body, *_status):
            self.accepted = body["day"]

        def compare(self):
            pass

        def plan(self, slots):
            self.accepted = self.day
            choices = []
            for deployment_id, advisory_id, exposure in self.pairs():
                if not self.windowed(deployment_id):
                    continue
                targets = self.closers(advisory_id, exposure)
                if targets:
                    due = self.due(advisory_id, exposure["opened_day"], self.day)
                    risk = self.risk(self.day, [(deployment_id, advisory_id, due)])
                    choices.append((-risk, deployment_id, advisory_id, exposure["package"],
                                    min(targets, key=world_module.version)))
            used = set()
            for _, deployment_id, _, package, version in sorted(choices):
                if len(used) == slots:
                    break
                pair = (deployment_id, package)
                if pair not in used:
                    used.add(pair)
                    self.truth[deployment_id][package] = version

    return ReferenceWorld(quarter, ReferenceReset(), 1).play().loss


def sanitized_error(error, quarter):
    reset = quarter["reset"]
    sensitive = [reset[f"{role}_token"] for role in ("feed", "scanner", "ops")]
    sensitive.extend(team["token"] for team in reset["teams"])
    sensitive.extend(event["token"] for day in quarter["days"] for event in day.get("tokens", ()))
    message = str(error)
    for value in sensitive:
        message = message.replace(value, "[redacted]")
    return f"{type(error).__name__}: {message[:500]}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--test-materials", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--profile", choices=("smoke", "default", "largest"), required=True)
    parser.add_argument("--margin", type=float, default=0.5)
    args = parser.parse_args()

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.test_materials.resolve() / "challenges/exposure/test"))
    import world_1

    sizes = {
        "smoke": {"deployments": 9, "teams": 3, "packages": 8, "advisories": 18, "days": 8},
        "default": {},
        "largest": world_1.largest(),
    }[args.profile]
    quarter = world_1.make_quarter(args.seed, **sizes)
    service = world_1.Http(args.url)
    started = time.monotonic()
    try:
        world = world_1.World(quarter, service, 1)
        world.play()
        world_1.audit(world)
    except Exception as error:
        print(sanitized_error(error, quarter), file=sys.stderr)
        return 1
    finally:
        service.close()
    elapsed = time.monotonic() - started

    baseline = starting_policy(world_1, quarter)
    dimensions = {
        "deployments": len(quarter["reset"]["deployments"]),
        "teams": len(quarter["reset"]["teams"]),
        "advisories": sum(len(day["advisories"]) for day in quarter["days"]),
        "releases": sum(len(day["releases"]) for day in quarter["days"]),
        "days": world.result.days,
    }
    print(json.dumps({
        "profile": args.profile,
        "seed": args.seed,
        "dimensions": dimensions,
        "requested_sizes": sizes,
        "audit": "passed",
        "loss": world.result.loss,
        "starting_policy_loss": baseline,
        "requests": service.calls,
        "slowest_seconds": round(service.slowest, 6),
        "wall_seconds": round(elapsed, 3),
        "projected_180_day_seconds": round(elapsed * 180 / world.result.days, 3),
        "half_limit_met": service.slowest <= args.margin,
    }, sort_keys=True))
    return 0 if service.slowest <= args.margin else 1


if __name__ == "__main__":
    raise SystemExit(main())
