"""Exercise dense dependencies and historical reads at the Stage 3 data limits."""

from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier

from cases import release, requirement, s1, s2


def dense(http, *, restart=None, compare_baseline=None):
    http.reset(s1.reset_body(deployments=300, teams=20))
    active = [f"p{index:03d}" for index in range(30)]
    for index in range(100):
        package = f"p{index:03d}"
        successors = active[index + 1 : index + 11] if index < 30 else []
        for version in (f"0.{number}" for number in range(28)):
            release(http, "heron", package, version)
        release(
            http,
            "heron",
            package,
            "1",
            [requirement(name, None, "2") for name in successors],
        )
        release(
            http,
            "heron",
            package,
            "2.0",
            [requirement(name, "2") for name in successors],
        )
    installed = [s2.installed(package, "0!1.0", "heron") for package in active]
    for index in range(1, 301):
        s2.scan(http, f"D{index}", installed)
    for index in range(600):
        advisory = s2.publication(
            f"A{index:03d}", "heron", None, "2", package=active[index % 30]
        )
        s2.disclose(http, advisory)
    s1.read_summary(http, 0, 180_000, risk=48_600_000)
    if compare_baseline is not None:
        snapshot = s1.good(
            http.get(s1.EXPORT, None), 200, "dense starting-policy fixture export"
        )
        compare_baseline(snapshot, active)
    plan = dependency_waves(http, active, "optimized")
    s2.scan(
        http, "D1", [s2.installed(package, "2.0", "heron") for package in active], 3
    )
    s1.read_summary(http, 3, 179_400, risk=48_438_000)
    s2.plan(http, 179, 0)
    for day, count, risk, overdue in (
        (0, 180_000, 48_600_000, 0),
        (1, 180_000, 48_600_000, 0),
        (2, 180_000, 48_600_000, 0),
        (3, 179_400, 48_438_000, 0),
        (179, 179_400, 242_190_000, 179_400),
    ):
        s1.good(
            http.get(s1.query(s1.SUMMARY, as_of=day), "ops"),
            200,
            "dense historical summary",
            {"day": day, "open_exposures": count, "risk": risk, "overdue": overdue},
        )
    path = s1.query(
        s1.EXPOSURES, as_of=1, ecosystem="heron", deployment_id="D1", limit=500
    )
    start = Barrier(50)

    def read(_index):
        start.wait(timeout=5)
        return s2.raw(http, "GET", path, "ops", with_timing=True)

    with ThreadPoolExecutor(max_workers=50) as workers:
        replies = list(workers.map(read, range(50)))
    sample = replies[0][:2]
    s1.equal(sample[0], 200, "dense historical GET")
    s1.require(
        all(reply[:2] == sample for reply in replies),
        "simultaneous historical views differ",
    )
    rows = json.loads(sample[1])
    s1.equal(len(rows["exposures"]), 500, "dense historical page length")
    s1.equal(rows["has_more"], True, "dense historical page has another page")
    s1.require(
        all(row["via"] == ["p000"] for row in rows["exposures"]),
        "historical full graph ancestry wrong",
    )
    print(
        f"PASS 50 simultaneous historical pages, peak {max(reply[2] for reply in replies):.3f}s",
        flush=True,
    )

    archive = s1.good(http.get(s1.EXPORT, None), 200, "dense history export")
    s1.good(http.request("POST", s1.IMPORT, body=archive), 204, "dense history import")
    if restart is not None:
        restart()
    s1.require(
        s2.raw(http, "GET", path, "ops") == sample,
        "dense history differs after import and restart",
    )
    s1.require(
        s2.raw(
            http,
            "POST",
            s1.PLAN,
            "ops",
            {"day": 2, "slots": 30},
            key="dense-dependency-plan",
        )
        == plan,
        "dense plan replay differs after import and restart",
    )
    print(
        f"PASS dense historical recovery; request peak {http.slowest:.3f}s, transfer peak {http.slowest_transfer:.3f}s",
        flush=True,
    )


def dependency_waves(http, active, policy):
    under, peak = s2.raw_plan_race(http, {"day": 1, "slots": 29}, "too-few-dense-slots")
    s1.equal(
        json.loads(under[1])["plan"]["upgrades"],
        [],
        "29 slots cannot close any dense exposure",
    )
    print(
        f"PASS {policy} 29-slot empty plan with 50 identical replies, peak {peak:.3f}s",
        flush=True,
    )
    plan, peak = s2.raw_plan_race(
        http, {"day": 2, "slots": 30}, "dense-dependency-plan"
    )
    result = json.loads(plan[1])["plan"]["upgrades"]
    pairs = {(f"D{index}", package) for index in range(1, 301) for package in active}
    shown = {(item["deployment_id"], item["package"]) for item in result}
    s1.require(
        shown == pairs and len(result) == len(pairs),
        "full dense repair omitted or repeated an upgrade pair",
    )
    s1.require(
        all(
            item["version"] == "2.0" and item["ecosystem"] == "heron" for item in result
        ),
        "dense plan selected unexpected target",
    )
    print(
        f"PASS {policy} 30-slot dense plan 9,000 upgrades and 50 identical replies, peak {peak:.3f}s",
        flush=True,
    )
    return plan
