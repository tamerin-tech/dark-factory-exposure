#!/usr/bin/env python3
"""Play one seeded quarter of the kit's simulator against a running Exposure service.

Prints one JSON line: loss, audit result, the slowest request and the five slowest request kinds.
Run with the kit's Python (needs httpx). Operator measurement; reads the kit in place.
"""
import argparse
import importlib
import json
import re
import sys
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--kit", required=True)
parser.add_argument("--url", required=True)
parser.add_argument("--stage", type=int, required=True)
parser.add_argument("--profile", default="standard")
parser.add_argument("--size", choices=("default", "largest"), default="default")
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--tag", default="")
args = parser.parse_args()

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(args.kit) / "challenges" / "exposure" / "test"))
world_1 = importlib.import_module("world_1")
sim = importlib.import_module(f"world_{args.stage}")

keywords = {}
if args.stage >= 3:
    keywords["profile"] = args.profile
if args.size == "largest":
    largest = getattr(sim, "largest", world_1.largest)
    keywords.update(largest(args.profile) if args.stage >= 3 else largest())
quarter = sim.make_quarter(args.seed, **keywords)


class Timed(sim.Http):
    """The kit's client, also remembering how long each kind of request took."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.kinds = {}
        self.over = {0.25: 0, 0.5: 0, 0.75: 0}

    def _timed(self, method, path, **kwargs):
        started = time.monotonic()
        try:
            return super()._timed(method, path, **kwargs)
        finally:
            took = time.monotonic() - started
            kind = method + " " + re.sub(r"/[^/]*[0-9][^/]*", "/{id}", path)
            count, total, worst = self.kinds.get(kind, (0, 0.0, 0.0))
            self.kinds[kind] = (count + 1, total + took, max(worst, took))
            for bound in self.over:
                if took > bound:
                    self.over[bound] += 1


client = Timed(args.url)
out = {"tag": args.tag, "stage": args.stage, "profile": args.profile, "size": args.size,
       "seed": args.seed}
begin = time.monotonic()
try:
    world = sim.World(quarter, client, args.stage)
    world.play()
    played = time.monotonic()
    sim.audit(world)
    out.update(loss=world.result.loss, days=world.result.days, audit="passed",
               play_s=round(played - begin, 2))
except Exception as error:  # one quarter fails, the others still run
    out.update(loss=None, audit="FAILED", error=f"{type(error).__name__}: {error}"[:300])
out.update(calls=client.calls, slowest=round(client.slowest, 4),
           wall_s=round(time.monotonic() - begin, 2),
           over={str(k): v for k, v in client.over.items()},
           slow_kinds=[{"kind": k, "n": n, "mean_ms": round(1000 * t / n, 1),
                        "max_ms": round(1000 * m, 1)}
                       for k, (n, t, m) in sorted(client.kinds.items(),
                                                  key=lambda item: -item[1][2])[:5]])
client.close()
print(json.dumps(out), flush=True)
