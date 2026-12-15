"""Stage 3 HTTP, dependency, historical and migration acceptance tests."""

from __future__ import annotations

import argparse
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s2"))
from api_check import OPTIONAL_IN_SMOKE, PACKAGE, PROTOCOL_TESTS, Stage1Projection, Stage2, versioned
from acceptance import HEAVY_TESTS, Stage1, docker_restart
from http_check import Http, advisory, deployment, fleet, release
from replay_wire import post_wire

from plan_oracle import examples, spelling


STAGE3_TESTS = (
    "test_release_requirement_validation", "test_attribution_graphs",
    "test_end_of_day", "test_historical_paging_and_validation",
    "test_coordinated_upgrade", "test_cyclic_grouped_upgrades",
    "test_outgoing_missing_and_unrelated_broken_requirements", "test_exhaustive_plan_cases",
    "test_stage2_migration_and_floor",
)


def requirement(package, introduced=None, fixed=None):
    return {"package": package, "range": {"introduced": introduced, "fixed": fixed}}


def projection(value):
    if isinstance(value, list):
        return [projection(row) for row in value]
    if isinstance(value, dict):
        return {k: projection(v) for k, v in value.items() if k not in ("requires", "via")}
    return value


class Stage2Projection(Http):
    def request(self, method, path, **kwargs):
        reply = super().request(method, path, **kwargs)
        return reply if path.startswith("/_test/") else replace(reply, body=projection(reply.body))


class PlainProjection(Stage1Projection):
    def request(self, method, path, **kwargs):
        reply = super().request(method, path, **kwargs)
        return reply if path.startswith("/_test/") else replace(reply, body=projection(reply.body))


class Stage3Capacity(Stage1):
    def test_capacity_concurrency(self):
        super().test_capacity_concurrency()
        barrier = threading.Barrier(50)
        paths = ("/summary?as_of=0", "/summary?as_of=90",
                 "/exposures?as_of=0&limit=500", "/exposures?as_of=90&limit=500")

        def query(index):
            barrier.wait(timeout=5)
            return self.history_api.get(paths[index % len(paths)], "o0")

        with ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(query, range(50)))
        for index, reply in enumerate(replies):
            body = self.check(reply, 200)
            case = index % len(paths)
            if case < 2:
                self.assertEqual(body, {
                    "day": 0 if case == 0 else 90, "open_exposures": 54000,
                    "overdue": 0 if case == 0 else 54000, "exploited_open": 0,
                    "risk": 10800000 if case == 0 else 54000000,
                })
            else:
                self.assertEqual(len(body["exposures"]), 500)
                self.assertTrue(body["has_more"])
                for row in body["exposures"]:
                    self.assertEqual(row["via"], [row["package"]])
                    self.assertIs(row["overdue"], case == 3)
        slowest = max(reply.seconds for reply in replies)
        print(f"capacity historical reads 50 in flight, maximum response {slowest:.3f}s", flush=True)
        self.assertLessEqual(slowest, 0.5)


class Stage3(Stage2):
    def publish(self, ecosystem, version, day=0, package=PACKAGE, requires=None):
        body = {**versioned(ecosystem, version, package), "day": day}
        if requires is not None:
            body["requires"] = requires
        expected = {"release": {**body, "requires": requires or []}}
        self.assertEqual(self.check(self.api.post("/releases", "f0", body), 201), expected)

    def test_release_requirement_validation(self):
        self.publish("heron", "1.0", package="lib")
        self.publish("heron", "1.0", package="other", requires=[])
        self.publish("heron", "1.0", package="client",
                     requires=[requirement("unreleased", introduced="0!2.0.0", fixed="3.0")])
        self.publish("crane", "1", package="ten",
                     requires=[requirement(f"unseen-{i}", fixed="1~") for i in range(10)])
        good = {**versioned("heron", "2.0", "lib"), "day": 0}
        ranges = {"introduced": None, "fixed": "2"}
        bad = [
            None, {}, False, "", [{"package": "other"}], [{"range": ranges}], [None],
            [requirement("lib")], [requirement("other"), requirement("other", fixed="3")],
            [requirement(f"unseen-{i}") for i in range(11)],
            [{"package": "other", "range": ranges, "ecosystem": "heron"}],
            [{"package": "other", "range": None}], [{"package": "other", "range": []}],
            [{"package": "other", "range": {"introduced": None}}],
            [{"package": "other", "range": {"fixed": None}}],
            [{"package": "other", "range": {**ranges, "extra": False}}],
            [requirement("other", introduced="0!1.0", fixed="1")],
            [requirement("other", introduced="2", fixed="1")],
            [requirement("other", introduced=False)], [requirement("other", fixed=1)],
            [requirement("other", fixed="1\n")], [requirement("other", fixed="1:0")],
            [requirement("other", fixed="2" * 65)],
            [requirement("Other")], [requirement("other\n")], [requirement("")],
            [requirement("a" * 65)], [requirement(1)], [requirement(False)],
        ]
        for index, missing_or_bad in enumerate(bad):
            with self.subTest(case=index):
                self.error(self.api.post("/releases", "f0", {**good, "requires": missing_or_bad}),
                           422, "validation_failed")
        saved = self.api.post("/releases", "f0", good, key="saved")
        self.assertEqual(self.check(saved, 201), {"release": {**good, "requires": []}})
        self.error(self.api.post("/releases", "f0", {**good, "requires": []}, key="saved"),
                   409, "idempotency_key_reuse")
        self.error(self.api.post("/releases", "f0", {**good, "requires": None}, key="saved"),
                   422, "validation_failed")
        self.error(self.api.post("/releases", "s0", {**good, "requires": None}), 403, "forbidden")

    def test_attribution_graphs(self):
        rows = {
            "common": [], "left": [requirement("common", "9")], "right": [requirement("common")],
            "entry": [requirement("left"), requirement("right"), requirement("ghost")],
            "runner": [requirement("right")], "cycle-a": [requirement("cycle-b")],
            "cycle-b": [requirement("cycle-a")],
        }
        for package, requires in rows.items():
            self.publish("heron", "1", package=package, requires=requires)
        self.publish("heron", "2", package="entry", requires=rows["entry"] + [requirement("cycle-a")])
        self.publish("plain", "1.0.0", package="common")
        self.publish("plain", "1.0.0", package="ghost")
        installed = [versioned("heron", "0!1.0.0", p) for p in rows]
        installed += [versioned("plain", "1.0.0", p) for p in ("common", "ghost")]
        self.scan_rows("D:a", 0, installed)
        for key, ecosystem, package in (("A:h", "heron", "common"), ("A:p", "plain", "common"),
                                        ("A:a", "heron", "cycle-a"), ("A:b", "heron", "cycle-b"),
                                        ("A:g", "plain", "ghost"), ("A:e", "heron", "entry")):
            self.notify(ecosystem, key, package=package)

        def mapping(**filters):
            return {row["advisory_id"]: row["via"] for row in self.exposures(**filters)["exposures"]}

        before = {"A:h": ["entry", "runner"], "A:p": ["common"], "A:a": [], "A:b": [],
                  "A:e": ["entry"], "A:g": ["ghost"]}
        self.assertEqual(mapping(), before)
        updated = [versioned("heron", "2.0", "entry") if row["package"] == "entry" else row
                   for row in installed]
        self.scan_rows("D:a", 1, updated)
        self.assertEqual(mapping(), {**before, "A:a": ["entry"], "A:b": ["entry"]})
        self.assertEqual(mapping(as_of=0), before)

    def past_summary(self, day):
        result = self.get(f"/summary?as_of={day}")
        self.assertTrue(all(type(value) is int for value in result.values()))
        return result

    def past_deployment(self, name, day, actor="o0"):
        return self.get(f"/deployments/{name}?as_of={day}", actor)["deployment"]

    def test_end_of_day(self):
        for version in ("1", "1.5", "2"):
            self.publish("heron", version)
        self.publish("heron", "1", package="shell", requires=[requirement("shared-lib")])
        self.notify("heron", "A", fixed="2", day=1)
        shell = versioned("heron", "0!1.0", "shell")
        first = versioned("heron", "0!1.0.0")
        reopened = versioned("heron", "0!1.5.0")
        self.scan_rows("D:a", 1, [shell, first])
        self.check(self.api.post("/deployments/D:a/changes", "o0",
                                 {"day": 2, "criticality": 4, "windows": [0]}), 200)
        self.scan_rows("D:a", 2, [shell, versioned("heron", "2.0")])
        self.scan_rows("D:a", 2, [shell, reopened])
        self.check(self.api.post("/deployments/D:a/changes", "o0",
                                 {"day": 2, "criticality": 3, "windows": [2, 5]}), 200)
        self.check(self.api.post("/advisories/A/exploited", "f0", {"day": 4}), 200)
        self.scan_rows("D:a", 5, [reopened])
        self.notify("heron", "B", fixed="2", day=6, severity=70)
        self.publish("plain", "9.0.0", day=9, package="clock")
        self.check(self.api.post("/deployments/D:a/changes", "o0", {"day": 10, "criticality": 5}), 200)
        self.scan_rows("D:a", 11, [])
        self.summary(11)

        original = {**first, "deployment_id": "D:a", "advisory_id": "A", "opened_day": 1,
                    "fix_by": 8, "exploited": False, "overdue": False, "via": ["shell"]}
        later = {**original, "version": reopened["version"], "opened_day": 2, "fix_by": 9}
        detached = {**later, "exploited": True, "via": ["shared-lib"]}
        added = {**detached, "advisory_id": "B", "opened_day": 6, "fix_by": 36, "exploited": False}
        cases = [
            (0, [], 0), (1, [original], 180), (2, [later], 270), (3, [later], 270),
            (4, [{**later, "exploited": True}], 2700), (5, [detached], 2700),
            (6, [detached, added], 2910), (9, [detached, added], 2910),
            (10, [{**detached, "overdue": True}, added], 22850), (11, [], 0),
        ]
        for day, rows, risk in cases:
            with self.subTest(day=day):
                self.assertEqual(self.exposures(as_of=day), {"exposures": rows, "has_more": False})
                self.assertEqual(self.past_summary(day), {
                    "day": day, "open_exposures": len(rows), "risk": risk,
                    "exploited_open": sum(row["exploited"] for row in rows),
                    "overdue": sum(row["overdue"] for row in rows),
                })
        day0 = {**deployment("D:a"), "packages": [], "last_scan_day": None}
        self.assertEqual(self.past_deployment("D:a", 0, "u0"), day0)
        day2 = {**day0, "criticality": 3, "windows": [2, 5], "packages": [reopened, shell], "last_scan_day": 2}
        self.assertEqual(self.past_deployment("D:a", 2, "u0"), day2)
        self.assertEqual(self.past_deployment("D:a", 3), day2)
        self.assertEqual(self.past_deployment("D:a", 10),
                         {**day2, "criticality": 5, "packages": [reopened], "last_scan_day": 5})

    def test_historical_paging_and_validation(self):
        for ecosystem, version in (("heron", "1"), ("plain", "1.0.0")):
            self.publish(ecosystem, version, package="shared-lib")
        for name in ("D:a", "D.b"):
            self.scan_rows(name, 1, [versioned("heron", "1"), versioned("plain", "1.0.0")])
        self.notify("heron", "A:0", day=1)
        self.notify("plain", "A:1", day=1)
        self.notify("heron", "A:2", day=1)
        self.scan_rows("D:a", 2, [])
        first = self.exposures("u0", deployment_id="D:a", ecosystem="heron", as_of=1, limit=1)
        self.assertTrue(first["has_more"])
        self.assertEqual(first["exposures"][0]["advisory_id"], "A:0")
        next_page = self.exposures("u0", deployment_id="D:a", ecosystem="heron", as_of=1, limit=1,
                                   after="D:a/A:1")
        self.assertIs(next_page["has_more"], False)
        self.assertEqual(next_page["exposures"][0]["advisory_id"], "A:2")
        historical_own = self.exposures("u0", as_of=1)
        self.assertEqual(len(historical_own["exposures"]), 3)
        self.assertEqual(self.exposures("u0", as_of=2)["exposures"], [])
        self.assertEqual(len(self.exposures("u1", as_of=1)["exposures"]), 3)
        self.assertEqual(self.exposures("o0", as_of=1, after="zz/zz")["exposures"], [])
        for path in ("/summary", "/deployments/D:a", "/exposures"):
            for value in ("", "-1", "3", "1.0", "true", "1\n"):
                self.error(self.api.get(path + "?" + urlencode({"as_of": value}), "o0"),
                           422, "validation_failed")
            self.error(self.api.get(path + "?as_of=9", None), 401, "unauthenticated")
        self.error(self.api.get("/deployments/D:a?as_of=99", "u1"), 404, "not_found")
        self.error(self.api.get("/exposures?deployment_id=D:a&as_of=99&limit=0", "u1"), 404, "not_found")
        self.error(self.api.get("/summary?as_of=99", "u0"), 403, "forbidden")
        for suffix in ("limit=0&as_of=9", "after=broken&as_of=9", "limit=1&after=broken&as_of=9"):
            self.error(self.api.get("/exposures?" + suffix, "o0"), 422, "validation_failed")

        huge = 10 ** 20
        self.publish("plain", "1.0.0", day=huge, package="calendar")
        self.assertEqual(self.past_summary(huge - 1)["day"], huge - 1)
        self.assertEqual(self.past_summary(huge)["day"], huge)
        self.assertEqual(self.exposures("u0", as_of=1), historical_own)
        self.error(self.api.get(f"/summary?as_of={huge + 1}", "o0"), 422, "validation_failed")

    def test_coordinated_upgrade(self):
        package = "lib"
        for version in ("2.0.0", "1.0.0", "1.1.0"):
            self.publish("plain", version, package=package)
        for name, upper in (("api", None), ("worker", "2.0.0")):
            self.publish("plain", "1.0.0", package=name,
                         requires=[requirement(package, fixed="1.1.0")])
            self.publish("plain", "2.0.0", package=name,
                         requires=[requirement(package, "1.1.0", upper)])
        self.notify("plain", "A", fixed="1.1.0", package=package)
        packages = [versioned("plain", "1.0.0", name) for name in ("api", "lib", "worker")]
        self.scan_rows("D:a", 0, packages)
        self.assertEqual(self.plan(1, 2), [])
        result = self.plan(2, 3)
        self.assert_upgrades(result, [("D:a", "plain", name, version) for name, version in (
            ("api", "2.0.0"), ("lib", "1.1.0"), ("worker", "2.0.0"),
        )])
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["packages"], packages)
        self.assertEqual(len(self.exposures()["exposures"]), 1)

    def test_cyclic_grouped_upgrades(self):
        for package, target in (("a", "b"), ("b", "a")):
            self.publish("heron", "1", package=package, requires=[requirement(target, fixed="2")])
            self.publish("heron", "2.0", package=package, requires=[requirement(target, "2")])
        self.notify("heron", "A", fixed="2.0", severity=0, package="a")
        for name in ("D:a", "D.b"):
            self.scan_rows(name, 0, [versioned("heron", "0!1.0", key) for key in ("a", "b")])
        self.assertEqual(self.plan(1, 1), [])
        result = self.plan(2, 3)
        self.assert_upgrades(result, [(name, "heron", key, "2.0")
                                     for name in ("D:a", "D.b") for key in ("a", "b")])

    def test_outgoing_missing_and_unrelated_broken_requirements(self):
        self.publish("heron", "1", package="app")
        self.publish("heron", "2", package="app", requires=[requirement("missing")])
        self.publish("heron", "3", package="app", requires=[requirement("driver", fixed="2")])
        self.publish("heron", "1", package="driver")
        self.publish("heron", "1", package="unused", requires=[requirement("missing")])
        self.notify("heron", "A", fixed="2", package="app")
        self.check(self.api.post("/yanks", "f0", {**versioned("heron", "0!1.0", "driver"), "day": 0}), 200)
        self.scan_rows("D:a", 0, [versioned("heron", "0!1.0", key)
                                   for key in ("app", "driver", "unused")])
        self.assert_upgrades(self.plan(1, 3), [("D:a", "heron", "app", "3")])

    def test_exhaustive_plan_cases(self):
        for serial, problem in enumerate(examples()):
            ecosystem = problem.ecosystem
            with self.subTest(serial=serial, ecosystem=ecosystem, budget=problem.slots):
                self.reset(fleet([deployment(name) for name in sorted(problem.installed)]))
                for (package, level), requirements in problem.requirements.items():
                    self.publish(ecosystem, spelling(ecosystem, level), package=package, requires=[
                        requirement(target, spelling(ecosystem, lower), spelling(ecosystem, upper))
                        for target, lower, upper in requirements
                    ])
                for package, level in sorted(problem.yanked):
                    self.check(self.api.post("/yanks", "f0", {
                        **versioned(ecosystem, spelling(ecosystem, level), package), "day": 0,
                    }), 200)
                for dep, installed in problem.installed.items():
                    self.scan_rows(dep, 0, [versioned(ecosystem, spelling(ecosystem, level), name)
                                             for name, level in installed.items()])
                    if dep in problem.blocked:
                        self.freeze(dep, 1, 1, 0)
                for package, level in problem.fixes.items():
                    self.notify(ecosystem, f"A:{package}", fixed=spelling(ecosystem, level), package=package)
                returned = self.plan(1, problem.slots)
                levels = {spelling(ecosystem, level): level for level in (1, 2, 3)}
                for row in returned:
                    self.assertEqual(row["ecosystem"], ecosystem)
                    self.assertIn(row["version"], levels)
                upgrades = [(row["deployment_id"], row["package"], levels[row["version"]])
                            for row in returned]
                self.assertTrue(problem.legal(upgrades), f"Illegal simultaneous set: {upgrades}")
                if problem.cost(upgrades) < problem.slots:
                    self.assertIsNone(problem.extra_closer(upgrades))

    def test_stage2_migration_and_floor(self):
        previous = self.previous2
        self.check(previous.post("/_test/reset", body=fleet()), 204)
        install = {"day": 1, "packages": [versioned("heron", "0!1.0.0")]}
        events = [
            ("/releases", "f0", "lib1", {**versioned("heron", "1"), "day": 0}, 201),
            ("/releases", "f0", "lib2", {**versioned("heron", "2"), "day": 0}, 201),
            ("/advisories", "f0", "adv", {**advisory("A:old", "shared-lib", day=1,
                ranges=[{"introduced": None, "fixed": "2"}]), "ecosystem": "heron"}, 201),
            ("/deployments/D:a/scans", "s0", "scan1", install, 200),
            ("/deployments/D.b/scans", "s0", "scan2", install, 200),
            ("/yanks", "f0", "yank", {**versioned("heron", "0!2.0"), "day": 3}, 200),
            ("/freezes", "u0", "freeze", {"deployment_id": "D:a", "day": 4, "from": 8, "until": 8}, 201),
            ("/advisories/A:old/exploited", "f0", "flag", {"day": 5}, 200),
            ("/deployments/D:a/changes", "o0", "change", {"day": 6, "criticality": 3}, 200),
            ("/tokens", "o0", "rotate", {"role": "feed", "token": "f1", "day": 7}, 200),
            ("/plans", "o0", "plan", {"day": 7, "slots": 2}, 201),
            ("/deployments/D:a/scans", "s0", "refusal",
             {"day": 8, "packages": [versioned("heron", "1", "missing")]}, 409),
            ("/releases", "f1", "stale", {**versioned("heron", "1", "earlier"), "day": 2}, 409),
        ]
        saved = [post_wire(previous, path, role, key, body) for path, role, key, body, _ in events]
        self.assertEqual([result[0] for result in saved], [event[-1] for event in events])
        exported = self.check(previous.get("/_test/export"), 200)
        self.check(self.api.post("/_test/import", body=exported), 204)

        def compare(api):
            for (path, role, key, body, _), expected in zip(events, saved):
                replay = post_wire(api, path, "f1" if role == "f0" else role, key, body)
                self.assertTrue(replay == expected, f"Changed cached Stage 2 status/body for {key}")

        for path in ("/summary", "/deployments/D:a", "/exposures"):
            self.error(self.api.get(path + "?as_of=6", "o0"), 422, "validation_failed")
        self.summary(7, count=2, exploited=2, risk=4500)
        self.assertEqual(self.past_summary(7), self.get("/summary"))
        self.assertEqual(self.past_deployment("D:a", 7)["packages"], install["packages"])
        self.assertEqual({tuple(row["via"]) for row in self.exposures(as_of=7)["exposures"]},
                         {("shared-lib",)})
        self.error(self.api.post("/yanks", "f1", {**versioned("heron", "2.0"), "day": 7}),
                   409, "already_yanked")
        for version, package in (("1", "missing"), ("3", "shared-lib")):
            body = {**versioned("heron", version, package), "day": 8}
            self.assertEqual(self.check(self.api.post("/releases", "f1", body), 201),
                             {"release": {**body, "requires": []}})
        self.assert_upgrades(self.plan(8, 2), [("D.b", "heron", "shared-lib", "3")])
        self.assert_upgrades(self.plan(9, 2), [(dep, "heron", "shared-lib", "3") for dep in ("D:a", "D.b")])
        self.scan_rows("D:a", 9, [versioned("heron", "3")])
        compare(self.api)
        native = self.check(self.api.get("/_test/export"), 200)
        self.check(self.peer.post("/_test/import", body=native), 204)
        self.peer_restart()
        compare(self.peer)
        for day in (7, 8, 9):
            for path in ("/summary", "/deployments/D:a", "/exposures"):
                url = f"{path}?as_of={day}"
                self.assertEqual(self.check(self.peer.get(url, "o0"), 200), self.get(url))
        self.error(self.peer.get("/summary?as_of=6", "o0"), 422, "validation_failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--previous1-url")
    parser.add_argument("--previous2-url")
    parser.add_argument("--peer-url")
    parser.add_argument("--container-id")
    parser.add_argument("--peer-container-id")
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--test", action="append", choices=STAGE3_TESTS)
    args = parser.parse_args()
    selected = args.test or [name for name in STAGE3_TESTS if args.mode == "full"
                             or name != "test_stage2_migration_and_floor"]
    if "test_stage2_migration_and_floor" in selected and not (
            args.previous2_url and args.peer_url and args.peer_container_id):
        parser.error("Stage 2 migration requires --previous2-url, --peer-url and --peer-container-id")
    if args.mode == "full" and not args.test and not (args.previous1_url and args.container_id):
        parser.error("Full inherited tests require --previous1-url and --container-id")

    Stage3.api = Http(args.url)
    Stage3.previous2 = Http(args.previous2_url) if args.previous2_url else None
    Stage3.peer = Http(args.peer_url) if args.peer_url else None
    Stage3.peer_restart = lambda self: docker_restart(self.peer, args.peer_container_id)
    suite = unittest.TestSuite(Stage3(name) for name in selected)
    if not args.test:
        Stage2.api = Stage2Projection(args.url)
        Stage2.previous = Http(args.previous1_url) if args.previous1_url else None
        Stage2.peer = Stage2Projection(args.peer_url) if args.peer_url else None
        Stage2.restart = lambda self: docker_restart(self.api, args.container_id)
        suite.addTests(Stage2(name) for name in PROTOCOL_TESTS
                       if args.mode == "full" or name not in OPTIONAL_IN_SMOKE)
        Stage1.api = PlainProjection(args.url)
        Stage1.peer = PlainProjection(args.peer_url) if args.peer_url else None
        Stage1.restart = lambda self: docker_restart(self.api, args.container_id)
        Stage3Capacity.history_api = Stage3.api
        names = unittest.defaultTestLoader.getTestCaseNames(Stage1)
        suite.addTests((Stage3Capacity if name == "test_capacity_concurrency" else Stage1)(name)
                       for name in names if args.mode == "full" or name not in HEAVY_TESTS)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
