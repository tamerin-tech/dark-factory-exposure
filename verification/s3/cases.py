"""Independent Stage 3 release requirements, history and migration checks."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s2"))
import api as s2  # noqa: E402

s1 = s2.s1


def requirement(package, introduced=None, fixed=None):
    return {"package": package, "range": {"introduced": introduced, "fixed": fixed}}


def release(http, ecosystem, package, version, requires=s1.MISSING, *, day=0, key=None):
    body = s2.release(package, version, ecosystem, day)
    if requires is not s1.MISSING:
        body["requires"] = requires
    expected = {
        "release": {
            **body,
            "ecosystem": ecosystem or "plain",
            "requires": [] if requires is s1.MISSING else requires,
        }
    }
    return s1.good(
        http.post(s1.RELEASE, "feed", body, key=key),
        201,
        "dependency release",
        expected,
    )


def requirement_schema(http):
    http.reset()
    future = [requirement("future", "1rc1", "0!2.0")]
    release(http, "heron", "source", "1", future)
    release(http, "heron", "empty", "1", [])
    release(http, "heron", "defaults", "1")
    release(http, None, "plain-default", "0.0.0")
    release(
        http,
        "wren",
        "upper",
        "1.0.0",
        [requirement(f"target-{index}") for index in range(10)],
    )
    release(http, "heron", "future", "1rc1")
    release(http, "crane", "source", "1", [requirement("later", "01~", "1+")])
    form = {
        "ecosystem": "heron",
        "package": "tested",
        "version": "1.0",
        "day": 0,
        "requires": [requirement("future", "1rc1", "2")],
    }
    for field, kind, bad in s1.shape_cases(form):
        if not (field and field[0] == "requires"):
            continue
        if field == ("requires",) and kind == "missing":
            continue
        if field[-1] in ("introduced", "fixed") and kind == "null for string":
            continue
        s1.reject(
            http.post(s1.RELEASE, "feed", s1.replaced(form, field, bad)),
            f"requirement {field} {kind}",
        )
    for members, issue in (
        ([requirement("tested")], "release requires itself"),
        ([requirement("future"), requirement("future", "1", "3")], "duplicate target"),
        ([requirement(f"target-{index}") for index in range(11)], "too many targets"),
        ([requirement("future", "0!1.0.0", "1")], "equal canonical range"),
        ([requirement("future", "2.0", "1")], "backward range"),
        ([requirement("no\n")], "terminal newline in name"),
        ([requirement("x" * 65)], "overlong dependency package"),
        ([requirement("future", "1\n", "2")], "terminal newline in version"),
        ([requirement("future", "1.0.0-alpha", "2")], "version from another ecosystem"),
        ([requirement("future", "1" + "0" * 64)], "overlong bound"),
        (
            [{**requirement("future"), "ecosystem": "heron"}],
            "ecosystem is inherited and cannot be supplied",
        ),
        ([requirement("future", [], "2")], "array in bound"),
        ([requirement("future", "1", True)], "boolean in bound"),
        ([None], "null requirement member"),
    ):
        s1.reject(http.post(s1.RELEASE, "feed", {**form, "requires": members}), issue)
    release(http, "heron", "tested", "1.0", [requirement("future", None, "2")])
    s1.read_summary(http, 0)


def ancestry(http):
    http.reset()
    graph = {
        "root-a": ("left", "right"),
        "root-b": ("right",),
        "left": ("bottom",),
        "right": ("bottom",),
        "bottom": (),
        "free": (),
        "cycle-a": ("cycle-b",),
        "cycle-b": ("cycle-a",),
        "cycle-root": ("rooted-a",),
        "rooted-a": ("rooted-b",),
        "rooted-b": ("rooted-a", "rooted-leaf"),
        "rooted-leaf": (),
    }
    for name, successors in graph.items():
        # The installed children are below this bound. Edges still count for via.
        release(
            http, "heron", name, "1.0", [requirement(dep, "9") for dep in successors]
        )
    release(http, "plain", "root-a", "1.0.0", [requirement("free")])
    release(http, "plain", "free", "1.0.0")
    s2.yank(http, "heron", "0!1", "1.0", package="root-a")
    s2.scan(
        http,
        "D1",
        [s2.installed(name, "0!1.0.0", "heron") for name in graph]
        + [
            s2.installed("root-a", "1.0.0", "plain"),
            s2.installed("free", "1.0.0", "plain"),
        ],
    )
    cases = (
        ("D-bottom", "heron", "bottom", ["root-a", "root-b"]),
        ("D-free", "heron", "free", ["free"]),
        ("D-unrooted", "heron", "cycle-a", []),
        ("D-cycle", "heron", "rooted-b", ["cycle-root"]),
        ("D-leaf", "heron", "rooted-leaf", ["cycle-root"]),
        ("D-root", "heron", "root-a", ["root-a"]),
        ("P-free", "plain", "free", ["root-a"]),
    )
    for identity, eco, package, _via in cases:
        s2.disclose(http, s2.publication(identity, eco, None, None, package=package))
    rows = s2.exposures(http)
    for row, (identity, eco, package, via) in zip(rows, sorted(cases), strict=True):
        s1.named(
            row,
            {"advisory_id": identity, "ecosystem": eco, "package": package, "via": via},
            "dependency ancestry",
        )
    # An unsupported historical spec interpretation would make the legacy scope leak here.
    s1.equal(s2.exposures(http, "team2", as_of=0), [], "team history isolation")


@dataclass(frozen=True)
class Historical:
    day: int
    criticality: int
    windows: list[int]
    packages: list[dict]
    scan_day: int | None
    rows: tuple[dict, ...]


def exposure(deploy, package, version, via, opened, day):
    return {
        "deployment_id": deploy,
        "advisory_id": "H",
        "ecosystem": "heron",
        "package": package,
        "version": version,
        "opened_day": opened,
        "fix_by": opened + 7,
        "exploited": day >= 4,
        "overdue": day > opened + 7,
        "via": via,
    }


def history_expectations():
    packages = {
        1: [
            s2.installed("app", "0!1", "heron"),
            s2.installed("libz", "1.0", "heron"),
            s2.installed("worker", "1", "heron"),
        ],
        2: [s2.installed("app", "2", "heron"), s2.installed("libz", "1.1.0", "heron")],
        5: [s2.installed("libz", "2", "heron")],
        6: [s2.installed("app", "1.0", "heron"), s2.installed("libz", "1", "heron")],
    }
    first_windows = list(range(7))
    changed = [2, 4]
    states = []
    for day in range(10):
        most_recent = max((time for time in packages if time <= day), default=None)
        rows = []
        if day == 1:
            rows.append(exposure("D1", "libz", "1.0", ["app", "worker"], 1, day))
        if 2 <= day <= 4:
            rows.append(exposure("D1", "libz", "1.1.0", ["libz"], 1, day))
        if day >= 6:
            rows.append(exposure("D1", "libz", "1", ["app"], 6, day))
        if day >= 1:
            rows.append(exposure("D2", "libz", "1", ["libz"], 1, day))
        states.append(
            Historical(
                day,
                3 if day < 2 else 5,
                first_windows if day < 2 else changed,
                packages.get(most_recent, []),
                most_recent,
                tuple(rows),
            )
        )
    return states


def seed_history(http):
    http.reset()
    for package, version, needs in (
        ("app", "1", [requirement("libz", "9")]),
        ("app", "2", []),
        ("worker", "1", [requirement("libz", "0", "2")]),
        ("libz", "1", []),
        ("libz", "1.1.0", []),
        ("libz", "2", []),
    ):
        release(http, "heron", package, version, needs)
    s2.disclose(http, s2.publication("H", "heron", None, "2", package="libz", day=1))
    expectations = history_expectations()
    s2.scan(http, "D1", list(reversed(expectations[1].packages)), 1)
    s2.scan(http, "D2", [s2.installed("libz", "1", "heron")], 1)
    s1.good(
        http.post(
            s1.CHANGE,
            "ops",
            {"day": 2, "criticality": 2, "windows": [1]},
            key="before-change",
        ),
        200,
        "first same-day history setting",
    )
    s1.good(
        http.post(
            s1.CHANGE,
            "ops",
            {"day": 2, "criticality": 5, "windows": [2, 4]},
            key="after-change",
        ),
        200,
        "second same-day history setting",
    )
    s2.scan(
        http, "D1", [s2.installed("worker", "1", "heron"), *expectations[2].packages], 2
    )
    s2.scan(http, "D1", expectations[2].packages, 2)
    s1.good(
        http.post("/advisories/H/exploited", "feed", {"day": 4}),
        200,
        "later exploited flag",
    )
    s2.scan(http, "D1", expectations[5].packages, 5)
    s2.scan(http, "D1", expectations[6].packages, 6)
    release(http, None, "advance", "0.0.0", day=8)
    release(http, None, "advance", "1.0.0", day=9)
    s1.error(
        http.post(
            s1.RELEASE, "feed", s1.release("advance", "1.0.0", 10), key="future-refusal"
        ),
        409,
        "already_released",
        "refused future write cannot advance history",
    )
    replay = http.post(
        s1.CHANGE,
        "ops",
        {"day": 2, "criticality": 2, "windows": [1]},
        key="before-change",
    )
    s1.good(replay, 200, "late retry does not replace later committed same-day values")
    return expectations


def historical_read(http, expectations):
    for state in expectations:
        day = state.day
        shown = s2.exposures(http, as_of=day)
        s1.named(shown, list(state.rows), f"end-of-day exposures {day}")
        expected_risk = 0
        for row in state.rows:
            criticality = state.criticality if row["deployment_id"] == "D1" else 3
            expected_risk += (
                criticality
                * 90
                * (10 if row["exploited"] else 1)
                * (5 if row["overdue"] else 1)
            )
        s1.good(
            http.get(s1.query(s1.SUMMARY, as_of=day), "ops"),
            200,
            f"historical summary {day}",
            {
                "day": day,
                "open_exposures": len(state.rows),
                "overdue": sum(row["overdue"] for row in state.rows),
                "exploited_open": sum(row["exploited"] for row in state.rows),
                "risk": expected_risk,
            },
        )
        for who in ("ops", "team1"):
            s1.good(
                http.get(s1.query(s1.DEPLOYMENT, as_of=day), who),
                200,
                f"historical deployment {day}",
                {
                    "deployment": {
                        "criticality": state.criticality,
                        "packages": state.packages,
                        "windows": state.windows,
                        "last_scan_day": state.scan_day,
                    }
                },
            )
    for endpoint in (s1.EXPOSURES, s1.SUMMARY, s1.DEPLOYMENT):
        current = s1.good(http.get(endpoint, "ops"), 200, "current history read")
        s1.good(
            http.get(s1.query(endpoint, as_of=expectations[-1].day), "ops"),
            200,
            f"highest day agrees with current {endpoint}",
            current,
        )


def history(http):
    expected = seed_history(http)
    historical_read(http, expected)
    for raw in ("-1", "1.5", "1e0", "10", "", "forever", "9\n", "0&as_of=1"):
        for endpoint in (s1.EXPOSURES, s1.SUMMARY, s1.DEPLOYMENT):
            target = (
                f"{endpoint}?as_of={raw}"
                if "&as_of=" in raw
                else s1.query(endpoint, as_of=raw)
            )
            s1.reject(http.get(target, "ops"), "invalid as_of integer or duplicate")
    for bad in ({"limit": "0"}, {"after": "no-cursor"}):
        alone = http.get(s1.query(s1.EXPOSURES, **bad), "ops")
        combined = http.get(s1.query(s1.EXPOSURES, **bad, as_of=10), "ops")
        s1.reject(alone, "invalid pagination")
        s1.equal(
            combined.answer(),
            alone.answer(),
            "pagination failure precedes invalid as_of",
        )
    s1.error(
        http.get(s1.query(s1.DEPLOYMENT, as_of=10), "team2"),
        404,
        "not_found",
        "historical deployment scope precedes date",
    )
    s1.error(
        http.get(s1.query(s1.EXPOSURES, deployment_id="D2", as_of=1), "team1"),
        404,
        "not_found",
        "historical exposure query preserves team scope",
    )
    s1.named(
        s2.exposures(http, "team1", as_of=1, ecosystem="heron"),
        [expected[1].rows[0]],
        "team filter of former exposure",
    )
    s1.equal(
        s2.exposures(http, as_of=1, ecosystem="wren"),
        [],
        "historical ecosystem partition",
    )
    s1.named(
        s1.good(
            http.get(s1.query(s1.EXPOSURES, as_of=1, limit=1), "ops"),
            200,
            "historical first page",
        ),
        {"exposures": [expected[1].rows[0]], "has_more": True},
        "historical first page boundary",
    )
    s1.named(
        s1.good(
            http.get(s1.query(s1.EXPOSURES, as_of=1, limit=1, after="D1/H"), "ops"),
            200,
            "historical last page",
        ),
        {"exposures": [expected[1].rows[1]], "has_more": False},
        "historical exclusive cursor boundary",
    )
    state = s1.good(http.get(s1.EXPORT, None), 200, "historical native export")
    http.reset()
    s1.good(
        http.request("POST", s1.IMPORT, body=state), 204, "historical native import"
    )
    historical_read(http, expected)


GROUPS = (requirement_schema, ancestry, history)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--group", choices=[check.__name__ for check in GROUPS])
    args = parser.parse_args()
    chosen = [check for check in GROUPS if args.group in (None, check.__name__)]
    return int(bool(s1.run_groups(s1.Http(args.url), chosen)))


if __name__ == "__main__":
    sys.exit(main())
