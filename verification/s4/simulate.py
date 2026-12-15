"""Run a supplied Stage 4 workload and its live and prior-knowledge audits."""

from __future__ import annotations

import argparse
import json
import runpy
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--test-materials", type=Path, required=True)
    parser.add_argument("--size", choices=("smoke", "default", "largest"), required=True)
    parser.add_argument("--configuration",
                        choices=("standard", "shared", "staggered", "interrupted"), required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.test_materials.resolve() / "challenges" / "exposure" / "test"))
    import world_4

    if args.size == "smoke" and args.configuration != "standard":
        parser.error("Use standard for smoke. The other profiles have fixed bundle days.")
    sizes = {
        "smoke": {"deployments": 12, "teams": 3, "packages": 12, "advisories": 24, "days": 12},
        "default": {}, "largest": world_4.largest(args.configuration),
    }[args.size]
    quarter = world_4.make_quarter(args.seed, profile=args.configuration, **sizes)
    client = world_4.Http(args.url)
    begin = time.monotonic()
    try:
        world = world_4.World(quarter, client, 4)
        world.play()
        played = time.monotonic()
        world_4.audit(world)
    except Exception as error:
        sanitizer = runpy.run_path(str(Path(__file__).resolve().parents[1] / "s1" / "simulate.py"))
        print(sanitizer["sanitized_error"](error, quarter), file=sys.stderr)
        return 1
    finally:
        client.close()
    end = time.monotonic()
    margin = client.slowest <= world_4.REQUEST_LIMIT / 2
    events = quarter["days"]
    stats = {
        "configuration": args.configuration, "size": args.size, "seed": args.seed,
        "requested_sizes": sizes, "audit": "passed",
        "days": world.result.days, "deployments": len(quarter["reset"]["deployments"]),
        "teams": len(quarter["reset"]["teams"]),
        **{key: sum(len(day.get(key, ())) for day in events)
           for key in ("releases", "advisories", "yanks", "freezes", "amendments", "withdrawals")},
        "interruption_days": sum(bool(day.get("unavailable_teams")) for day in events),
        "prior_snapshots": len(world.knew), "loss": world.result.loss, "requests": client.calls,
        "slowest_seconds": round(client.slowest, 6), "play_seconds": round(played - begin, 3),
        "audit_seconds": round(end - played, 3), "wall_seconds": round(end - begin, 3),
        "projected_180_day_seconds": round((end - begin) * 180 / world.result.days, 3),
        "half_limit_met": margin,
    }
    print(json.dumps(stats, sort_keys=True), flush=True)
    return 0 if margin else 1


if __name__ == "__main__":
    raise SystemExit(main())
