#!/usr/bin/env python3
"""Turn the measurement queues' JSON lines into the tables of the review.

usage: summarize.py <results.jsonl> [more.jsonl ...]
Pairs every "shipped" quarter with the "baseline" quarter of the same stage, profile, size and seed
and scores it as the kit's held.quarter_score does: 100 * (start_loss - loss) / start_loss, within
0..100, and 0 when the quarter failed its audit. Stdlib only.
"""
import json
import sys
from collections import defaultdict

rows = []
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as lines:
        rows += [json.loads(line) for line in lines if line.strip()]


def variant(row):
    return row["tag"].split("/")[0]


def cpus(row):
    return row["tag"].split("cpus=")[1]


def score(loss, start):
    if loss is None or start is None or start == 0:
        return 0.0
    return round(100 * min(1.0, max(0.0, (start - loss) / start)), 1)


baseline = {(r["stage"], r["profile"], r["size"], r["seed"]): r for r in rows
            if variant(r) == "baseline"}
pairs = defaultdict(list)
for r in rows:
    key = (r["stage"], r["profile"], r["size"], r["seed"])
    if variant(r) == "shipped" and cpus(r) == "2" and key in baseline:
        pairs[(r["stage"], r["profile"])].append((r["seed"], baseline[key], r))

print("## Estimated score per quarter (shipped planner against the starting policy)\n")
print("| Stage | Profile | Seed | Starting-policy loss | Shipped loss | Score | Audit |")
print("|---|---|---:|---:|---:|---:|---|")
stage_scores = defaultdict(list)
for (stage, profile), items in sorted(pairs.items()):
    for seed, start, shipped in sorted(items, key=lambda item: item[0]):
        value = score(shipped.get("loss"), start.get("loss"))
        stage_scores[stage].append(value)
        print(f"| {stage} | {profile} | {seed} | {start.get('loss'):,} | "
              f"{shipped.get('loss') if shipped.get('loss') is None else format(shipped['loss'], ',')}"
              f" | {value} | {shipped['audit']} |")

print("\n## Estimated score per stage\n")
print("| Stage | Quarters | Mean | Lowest | Highest | Weight |")
print("|---|---:|---:|---:|---:|---:|")
total = weight_sum = 0.0
for stage, values in sorted(stage_scores.items()):
    mean = sum(values) / len(values)
    total += stage * mean
    weight_sum += stage
    print(f"| {stage} | {len(values)} | {mean:.1f} | {min(values)} | {max(values)} | {stage}/10 |")
if weight_sum:
    print(f"\nWeighted over the stages measured (stage N counts N): {total / weight_sum:.1f} of 100, "
          "before the organizers' full-mark cap and the hidden-check scaling.")

print("\n## Slowest request (limit 1 s)\n")
print("| Stage | Size | CPUs allowed | Profile | Seed | Requests | Slowest (s) | Over 0.5 s | Audit |")
print("|---|---|---:|---|---:|---:|---:|---:|---|")
for r in sorted((r for r in rows if variant(r) == "shipped"),
                key=lambda r: (r["stage"], r["size"], -float(cpus(r)), r["profile"], r["seed"])):
    if r["size"] == "largest" or float(cpus(r)) < 2:
        print(f"| {r['stage']} | {r['size']} | {cpus(r)} | {r['profile']} | {r['seed']} | "
              f"{r.get('calls')} | {r.get('slowest')} | {r.get('over', {}).get('0.5')} | "
              f"{r['audit']}{' ' + r.get('error', '') if r['audit'] != 'passed' else ''} |")
default = [r for r in rows if variant(r) == "shipped" and r["size"] == "default"]
if default:
    worst = max(default, key=lambda r: r.get("slowest") or 0)
    print(f"\nDefault-size quarters: {len(default)} played, slowest request {worst.get('slowest')} s "
          f"(stage {worst['stage']}, {worst['profile']}, seed {worst['seed']}).")
failed = [r for r in rows if r["audit"] != "passed"]
print(f"\nQuarters played: {len(rows)}; failed audit or broke a rule: {len(failed)}.")
