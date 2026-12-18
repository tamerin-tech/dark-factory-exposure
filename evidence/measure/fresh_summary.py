"""Paired score per stage from drive.py output (shipped vs baseline on the same quarters).
usage: python -I fresh_summary.py <label> <file.jsonl> [...]   later lines replace earlier failed ones"""
import collections, json, sys
label, paths = sys.argv[1], sys.argv[2:]
res = {}
for p in paths:
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        k = (r["tag"].split("/")[0], r["stage"], r.get("profile") or "standard", r["seed"], r["size"])
        if r.get("loss") is not None or k not in res:
            res[k] = r.get("loss")
per = collections.defaultdict(list); missing = []
for (v, st, pr, sd, sz), loss in res.items():
    if v != "shipped": continue
    base = res.get(("baseline", st, pr, sd, sz))
    if loss is None or base is None: missing.append((st, pr, sd)); continue
    per[st].append((pr, sd, 100.0 * (base - loss) / base))
w = {1: .1, 2: .2, 3: .3, 4: .4}; tot = 0
print(f"{label}: stage, quarters, mean score, min, max, per profile")
for st in sorted(per):
    xs = [s for _, _, s in per[st]]; m = sum(xs) / len(xs); tot += w[st] * m
    prof = collections.defaultdict(list)
    for pr, _, s in per[st]: prof[pr].append(s)
    print(f"  stage {st}: {len(xs)} quarters, mean {m:.1f} (min {min(xs):.1f}, max {max(xs):.1f}); "
          + ", ".join(f"{p} {sum(v)/len(v):.1f}" for p, v in sorted(prof.items())))
print(f"  weighted (N/10): {tot:.1f}; missing pairs: {missing}")
