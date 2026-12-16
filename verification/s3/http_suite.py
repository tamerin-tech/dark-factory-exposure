"""Independent Stage 3 requirements, history, planning and transfer checks."""

import argparse
import concurrent.futures
import importlib.util
import itertools
import json
import sys
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

_previous = Path(__file__).resolve().parents[1] / "s2" / "http_suite.py"
_spec = importlib.util.spec_from_file_location("stage2_http", _previous)
s2 = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = s2
_spec.loader.exec_module(s2)
s1 = s2.s1


def requirement(package, introduced=None, fixed=None):
    return {"package": package, "range": s1.ranged(introduced, fixed)}


def plain_reading(day, *pairs):
    return s2.reading(day, *(("plain", package, version) for package, version in pairs))


def plan_items(plan):
    return {(item["deployment_id"], item["ecosystem"], item["package"], item["version"])
            for item in plan["upgrades"]}


class Contract(s1.StageCase):
    def release(self, package, version="1.0.0", *, ecosystem="plain", day=0, requires=None):
        body = s2.artifact(ecosystem, package, version, day)
        if requires is not None:
            body["requires"] = requires
        reply = self.post("/releases", "feed", body, 201)
        self.assertEqual({"release": {**body, "requires": [] if requires is None else requires}}, reply)
        return body

    def test_01_requires_shape_order_boundaries_and_precedence(self):
        requires = [
            requirement("missing", "1.0.0-rc.1+first", "1.0.0+final"),
            *[requirement(f"option-{n}", "1.0.0+" + "x" * 58) for n in range(9)],
        ]
        self.release("service", "1.0.0+original", ecosystem="wren", requires=requires)
        self.release("empty-implicit", ecosystem="wren")
        self.release("empty-explicit", ecosystem="wren", requires=[])
        self.denied("/releases", "feed", {**s2.artifact("wren", "service", "1.0.0+alias"),
                    "requires": []}, 409, "already_released")

        good = requirement("library", "1.0.0-rc.2", "1.0.0")
        cases = [
            None, {}, 4, "", [None], [False], [[]],
            [requirement(f"optional-{n}") for n in range(11)],
            [requirement("service")], [good, requirement("library", "2.0.0")],
            [{**good, "ecosystem": "wren"}], [{**good, "unexpected": 1}],
            [{"package": "library"}], [{"range": s1.ranged()}],
            *[[{**good, "package": name}] for name in
              (None, 1, {}, "", "a" * 65, "A", "under_score", "foo\n")],
            *[[{**good, "range": value}] for value in
              (None, 0, [], "", {"introduced": None}, {"fixed": None},
               {**s1.ranged(), "extra": None})],
            *[[requirement("library", value)] for value in
              (4, [], "", "2.0", "1.0.0-a.01", "1.0.0-rc.1\n", "1.0.0+" + "x" * 59)],
            *[[requirement("library", fixed=value)] for value in
              (4, [], "", "2.0", "1.0.0-a.01", "1.0.0-rc.1\n", "1.0.0+" + "x" * 59)],
            [requirement("library", "1.0.0+first", "1.0.0+equal")],
            [requirement("library", "2.0.0", "1.0.0")],
        ]
        for index, value in enumerate(cases):
            with self.subTest(invalid_case=index):
                self.denied("/releases", "feed", {
                    **s2.artifact("wren", "service", "2.0.0", 100), "requires": value,
                }, 422, "validation_failed")
        self.assertEqual(0, self.get("/summary")["day"])
        key = s1.fresh()
        body = {**s2.artifact("heron", "entry", "1", 6),
                "requires": [requirement("future", "0!2.0.0rc1", "2.post0")]}
        first = self.ask("POST", "/releases", "feed", body, key=key)
        self.decoded(first, 201)
        self.denied("/releases", "feed", {**body, "requires": [requirement("future", "2", "2.0")]},
                    422, "validation_failed", key=key)
        self.denied("/releases", "feed", {**body, "requires": []}, 409,
                    "idempotency_key_reuse", key=key)
        self.release("later", day=8)
        self.assertEqual(first, self.ask("POST", "/releases", "feed", body, key=key))

    def test_02_via_uses_installed_edges_and_versions_even_when_unsatisfied(self):
        for name in ("leaf", "middle", "api", "worker", "island"):
            edges = {
                "leaf": [requirement("island", "1.0.0")],
                "middle": [requirement("leaf", "1.0.0")],
                "api": [requirement("middle"), requirement("leaf")],
                "worker": [requirement("leaf", "9.0.0")],
                "island": [requirement("leaf")],
            }[name]
            self.release(name, "1.0.0+feed", ecosystem="wren", requires=edges)
        self.release("worker", "2.0.0", ecosystem="wren")
        self.release("leaf")
        self.post("/advisories", "feed", s2.alert("wren", "leaf", "a.wren", fixed="2.0.0"), 201)
        self.post("/advisories", "feed", s2.alert("plain", "leaf", "b.plain"), 201)
        self.post("/yanks", "feed", s2.artifact("wren", "api", "1.0.0+yanked"))
        installed = [("wren", name, "1.0.0+scan") for name in
                     ("worker", "middle", "leaf", "island", "api")]
        self.post("/deployments/D.z/scans", "scanner",
                  s2.reading(1, *installed, ("plain", "leaf", "1.0.0")))
        rows = self.exposures()
        self.assertEqual([["api", "worker"], ["leaf"]], [row["via"] for row in rows])
        self.assertEqual("1.0.0+scan", rows[0]["version"])
        self.assertEqual(["api", "worker"], self.exposures("A", ecosystem="wren")[0]["via"])
        self.assertEqual([], self.exposures("B"))

        self.post("/deployments/D.z/scans", "scanner", s2.reading(2,
                  ("wren", "leaf", "1.0.0+different"), ("wren", "island", "1.0.0"),
                  ("wren", "worker", "2.0.0")))
        row = self.exposures()[0]
        self.assertEqual([], row["via"])
        self.assertEqual(rows[0]["fix_by"], row["fix_by"])
        self.assertEqual("1.0.0+different", row["version"])
        self.post("/deployments/D.z/scans", "scanner", s2.reading(3, ("wren", "leaf", "1.0.0")))
        self.assertEqual(["leaf"], self.exposures()[0]["via"])
        self.assertEqual(rows, self.exposures(as_of=1))
        self.assertEqual([], self.exposures(as_of=2)[0]["via"])

    def test_03_simultaneous_bundle_respects_incoming_and_outgoing_requirements(self):
        for package in ("api", "worker"):
            self.release(package, requires=[requirement("lib", fixed="1.1.0")])
        self.release("api", "2.0.0", requires=[requirement("lib", "1.1.0")])
        self.release("worker", "2.0.0", requires=[requirement("lib", "1.1.0", "2.0.0")])
        for version in ("1.0.0", "1.1.0", "2.0.0"):
            self.release("lib", version)
        self.post("/advisories", "feed", s2.alert("plain", "lib", "fix", fixed="1.1.0"), 201)
        self.post("/deployments/D.z/scans", "scanner", plain_reading(
            0, ("api", "1.0.0"), ("worker", "1.0.0"), ("lib", "1.0.0")))
        self.post("/yanks", "feed", s1.release("api", "1.0.0"))
        self.assertEqual([], self.post("/plans", "ops", {"day": 1, "slots": 2}, 201)["plan"]["upgrades"])
        plan = self.post("/plans", "ops", {"day": 2, "slots": 3}, 201)["plan"]
        self.assertEqual({
            ("D.z", "plain", "api", "2.0.0"), ("D.z", "plain", "worker", "2.0.0"),
            ("D.z", "plain", "lib", "1.1.0"),
        }, plan_items(plan))
        self.assertEqual(3, len(plan["upgrades"]))
        self.assertEqual(["api", "worker"], self.exposures()[0]["via"])
        self.post("/deployments/D.z/scans", "scanner", plain_reading(
            2, ("api", "2.0.0"), ("worker", "2.0.0"), ("lib", "1.1.0")))
        self.assertEqual([], self.exposures())
        self.assertEqual(["api", "worker"], self.exposures(as_of=1)[0]["via"])

    def test_04_missing_dependencies_and_unrelated_broken_requirements(self):
        self.release("target")
        self.release("target", "2.0.0", requires=[requirement("ghost")])
        self.release("target", "3.0.0")
        self.release("ghost")
        self.release("ghost", ecosystem="wren")
        self.release("unrelated", requires=[requirement("absent", "1.0.0")])
        self.release("watcher", requires=[requirement("target", "3.0.0")])
        self.post("/advisories", "feed", s2.alert("plain", "target", "fix", fixed="2.0.0"), 201)
        self.post("/deployments/D.z/scans", "scanner", s2.reading(
            0, ("plain", "target", "1.0.0"), ("plain", "unrelated", "1.0.0"),
            ("plain", "watcher", "1.0.0"), ("wren", "ghost", "1.0.0")))
        self.post("/yanks", "feed", s1.release("target", "3.0.0"))
        self.assertEqual([], self.post("/plans", "ops", {"day": 1, "slots": 3}, 201)["plan"]["upgrades"])
        self.release("target", "3.0.1", day=2)
        plan = self.post("/plans", "ops", {"day": 2, "slots": 3}, 201)["plan"]
        self.assertEqual({("D.z", "plain", "target", "3.0.1")}, plan_items(plan))

    def test_05_shared_bundle_fills_remaining_legal_closures(self):
        self.reset(self.reset_body([s1.deployment("aa"), s1.deployment("bb"), s1.deployment("cc")]))
        for name, other in (("a", "b"), ("b", "a")):
            self.release(name, "1.0", ecosystem="heron",
                         requires=[requirement(other, "1", "2")])
            self.release(name, "2.0", ecosystem="heron",
                         requires=[requirement(other, "2", "3")])
        self.post("/advisories", "feed", s2.alert("heron", "a", "cycle", fixed="2"), 201)
        for name in ("aa", "bb", "cc"):
            self.post(f"/deployments/{name}/scans", "scanner",
                      s2.reading(0, ("heron", "a", "1.0.0"), ("heron", "b", "0!1")))
        self.post("/freezes", "A", {"deployment_id": "cc", "day": 0, "from": 1, "until": 1}, 201)
        self.assertEqual([], self.post("/plans", "ops", {"day": 0, "slots": 1}, 201)["plan"]["upgrades"])
        result = self.post("/plans", "ops", {"day": 1, "slots": 3}, 201)["plan"]
        self.assertEqual({(d, "heron", p, "2.0") for d in ("aa", "bb") for p in ("a", "b")},
                         plan_items(result))
        self.assertEqual(4, len(result["upgrades"]))
        self.assertTrue(all(row["via"] == [] for row in self.exposures()))

    def test_06_starting_policy_prefers_fewest_upgrades_in_bundle(self):
        if not s1.OPTIONS.baseline:
            self.skipTest("requires the documented starting policy")
        for package in ("target", "comp-a", "comp-b"):
            self.release(package)
        for package in ("comp-a", "comp-b"):
            self.release(package, "2.0.0")
        self.release("target", "1.1.0", requires=[
            requirement("comp-a", "2.0.0"), requirement("comp-b", "2.0.0"),
        ])
        self.release("target", "2.0.0", requires=[requirement("comp-a", "2.0.0")])
        self.post("/advisories", "feed", s2.alert("plain", "target", "urgent", fixed="1.1.0"), 201)
        self.post("/deployments/D.z/scans", "scanner", plain_reading(0,
                  ("target", "1.0.0"), ("comp-a", "1.0.0"), ("comp-b", "1.0.0")))
        result = self.post("/plans", "ops", {"day": 0, "slots": 3}, 201)["plan"]
        self.assertEqual({("D.z", "plain", "target", "2.0.0"), ("D.z", "plain", "comp-a", "2.0.0")},
                         plan_items(result))

    def history(self):
        for version in ("1.0.0", "1.1.0", "2.0.0"):
            self.release("leaf", version, day=1)
        for name in ("parent-a", "parent-b"):
            self.release(name, day=1, requires=[requirement("leaf")])
        self.post("/advisories", "feed", s2.alert("plain", "leaf", "risk", "1.0.0", "2.0.0",
                                                 severity=95, day=2), 201)
        self.post("/deployments/D.z/scans", "scanner", plain_reading(
            3, ("leaf", "1.0.0"), ("parent-b", "1.0.0")))
        self.post("/deployments/D.z/scans", "scanner", plain_reading(
            3, ("parent-a", "1.0.0"), ("leaf", "1.1.0")))
        self.post("/deployments/D.z/changes", "ops", {"day": 4, "criticality": 4})
        self.post("/deployments/D.z/changes", "ops", {"day": 4, "criticality": 2, "windows": [3, 4]})
        self.post("/advisories/risk/exploited", "feed", {"day": 5})
        self.post("/plans", "ops", {"day": 10, "slots": 0}, 201)
        self.post("/plans", "ops", {"day": 11, "slots": 0}, 201)
        self.post("/deployments/D.z/scans", "scanner", plain_reading(12, ("leaf", "2.0.0")))
        self.post("/deployments/D.z/scans", "scanner", plain_reading(14, ("leaf", "1.0.0")))

    def test_07_end_of_day_history_is_exact(self):
        self.history()
        expected = {
            0: (0, 0, 0, 0), 2: (0, 0, 0, 0), 3: (1, 0, 0, 285),
            4: (1, 0, 0, 190), 5: (1, 0, 1, 1900), 8: (1, 0, 1, 1900),
            10: (1, 0, 1, 1900), 11: (1, 1, 1, 9500),
            12: (0, 0, 0, 0), 13: (0, 0, 0, 0), 14: (1, 0, 1, 1900),
        }
        for day, (count, overdue, exploited, risk) in expected.items():
            with self.subTest(day=day):
                self.assertEqual({"day": day, "open_exposures": count, "overdue": overdue,
                                  "exploited_open": exploited, "risk": risk},
                                 self.get("/summary", as_of=day))
                rows = self.exposures("A", as_of=day, limit=1, deployment_id="D.z", ecosystem="plain")
                self.assertEqual(count, len(rows))
                if count:
                    before_reopen = day < 14
                    self.assertEqual({
                        "deployment_id": "D.z", "advisory_id": "risk", "ecosystem": "plain",
                        "package": "leaf", "version": "1.1.0" if before_reopen else "1.0.0",
                        "via": ["parent-a"] if before_reopen else ["leaf"],
                        "opened_day": 3 if before_reopen else 14, "fix_by": 10 if before_reopen else 21,
                        "overdue": bool(overdue), "exploited": bool(exploited),
                    }, rows[0])
        early = self.get("/deployments/D.z", "A", as_of=1)["deployment"]
        self.assertIsNone(early["last_scan_day"])
        self.assertEqual([], early["packages"])
        third = self.get("/deployments/D.z", as_of=3)["deployment"]
        self.assertEqual((3, 3, list(range(7))), (third["criticality"], third["last_scan_day"], third["windows"]))
        self.assertEqual(["1.1.0", "1.0.0"], [row["version"] for row in third["packages"]])
        fourth = self.get("/deployments/D.z", as_of=4)["deployment"]
        self.assertEqual((2, 3, [3, 4]), (fourth["criticality"], fourth["last_scan_day"], fourth["windows"]))
        self.assertEqual(self.get("/summary"), self.get("/summary", as_of=14))
        self.assertEqual(self.get("/exposures"), self.get("/exposures", as_of=14))
        self.assertEqual(self.state(), self.get("/deployments/D.z", as_of=14)["deployment"])

    def test_08_history_validation_access_paging_and_large_days(self):
        self.history()
        for path in ("/summary", "/exposures", "/deployments/D.z"):
            for text in ("", "-1", "1.0", "15", "true", "1\n", "١"):
                with self.subTest(path=path, value=text):
                    self.error(self.ask("GET", path + "?" + urlencode({"as_of": text}), "ops"),
                               422, "validation_failed")
        self.error(self.ask("GET", "/summary?as_of=no", None), 401, "unauthenticated")
        self.error(self.ask("GET", "/summary?as_of=no", "A"), 403, "forbidden")
        self.error(self.ask("GET", "/deployments/D.z?as_of=no", "B"), 404, "not_found")
        self.error(self.ask("GET", "/exposures?deployment_id=D.z&as_of=no", "B"), 404, "not_found")
        for query in ("limit=0&as_of=bad", "after=bad&as_of=bad", "limit=501&as_of=4"):
            self.error(self.ask("GET", f"/exposures?{query}", "ops"), 422, "validation_failed")
        self.assertEqual({"exposures": [], "has_more": False},
                         self.get("/exposures", as_of=10, after="D.z/risk", limit=1))
        self.assertEqual(1, len(self.exposures(as_of=10, after="D.z/a", limit=1)))
        huge = 10**36 + 7
        self.post("/plans", "ops", {"day": huge, "slots": 0}, 201)
        self.assertEqual(huge - 1, self.get("/summary", as_of=huge - 1)["day"])
        self.assertEqual(9500, self.get("/summary", as_of=huge)["risk"])
        self.assertEqual(285, self.get("/summary", as_of=3)["risk"])
        old, new = self.roles["A"], s1.fresh()
        self.post("/tokens", "ops", {"team_id": "A", "token": new, "day": huge})
        self.roles["A"], self.roles["old"] = new, old
        self.assertEqual(["parent-a"], self.exposures("A", as_of=3)[0]["via"])
        self.error(self.ask("GET", "/exposures?as_of=3", "old"), 401, "unauthenticated")

    def test_09_native_archive_keeps_full_history_and_remembered_replies(self):
        self.history()
        path = "/deployments/D.z/scans"
        key = s1.fresh()
        request = plain_reading(14, ("leaf", "1.0.0"))
        first = self.ask("POST", path, "scanner", request, key=key)
        self.decoded(first, 200)
        refusal_key = s1.fresh()
        refused = plain_reading(15, ("missing", "1.0.0"))
        refused_reply = self.ask("POST", path, "scanner", refused, key=refusal_key)
        self.error(refused_reply, 409, "unknown_release")
        self.release("missing", day=16)
        original = {endpoint: self.get(endpoint) for endpoint in (
            "/summary?as_of=0", "/summary?as_of=11", "/exposures?as_of=3",
            "/exposures?as_of=12", "/deployments/D.z?as_of=4",
        )}
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])

        def verify():
            for endpoint, value in original.items():
                self.assertEqual(value, self.get(endpoint))
            self.assertEqual(first, self.ask("POST", path, "scanner", request, key=key))
            self.assertEqual(refused_reply, self.ask("POST", path, "scanner", refused, key=refusal_key))

        self.error(self.ask("POST", "/_test/import", raw=b"{"), 422, "validation_failed")
        verify()
        self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        verify()
        if s1.OPTIONS.import_url:
            self.service = s1.Service(s1.OPTIONS.import_url)
            self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
            verify()

    def test_10_stage1_and_stage2_archive_bytes_and_history_floor(self):
        if not all((s1.OPTIONS.stage1_url, s1.OPTIONS.stage2_url)):
            self.skipTest("requires both earlier closed services")
        target = self.service
        for stage, donor, ecosystem, old, fixed in (
            (1, s1.OPTIONS.stage1_url, "plain", "1.0.0", "2.0.0"),
            (2, s1.OPTIONS.stage2_url, "heron", "1.9", "2.0"),
        ):
            with self.subTest(previous_stage=stage):
                self.service = s1.Service(donor)
                self.reset(self.fixture)
                self.roles["feed"] = self.fixture["feed_token"]
                naming = {} if stage == 1 else {"ecosystem": ecosystem}
                package = "lib"
                new_feed = s1.fresh()
                released = {**s1.release(package, old), **naming}
                reported = {**s1.scan([(package, old)], 2),
                            "packages": [{**naming, "package": package, "version": old}]}
                entries = [
                    ("/releases", "feed", released, 201),
                    ("/releases", "feed", {**s1.release(package, fixed), **naming}, 201),
                    ("/advisories/future/exploited", "feed", {"day": 0}, 404),
                    ("/advisories", "feed", {**s1.advisory("future", package=package, day=1,
                                                           ranges=[s1.ranged(fixed=fixed)]), **naming}, 201),
                    ("/deployments/D.z/scans", "scanner", reported, 200),
                    ("/plans", "ops", {"day": 3, "slots": 1}, 201),
                    ("/advisories/future/exploited", "feed", {"day": 4}, 200),
                    ("/deployments/D.z/changes", "ops", {"criticality": 4, "day": 4}, 200),
                    ("/tokens", "ops", {"role": "feed", "token": new_feed, "day": 7}, 200),
                ]
                if stage == 2:
                    entries[8:8] = [
                        ("/yanks", "feed", s2.artifact("heron", package, "2", 5), 200),
                        ("/freezes", "A", {"deployment_id": "D.z", "from": 8, "until": 9, "day": 6}, 201),
                    ]
                recorded = []
                for path, role, request, status in entries:
                    key = s1.fresh()
                    reply = self.ask("POST", path, role, request, key=key)
                    self.decoded(reply, status)
                    recorded.append((path, role, request, key, reply))
                self.roles["feed"] = new_feed
                original_summary = self.get("/summary")
                archive = self.ask("GET", "/_test/export")
                self.assertEqual(200, archive[0])
                self.service = target
                self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
                if s1.OPTIONS.container:
                    s1.FailureBattery.hard_restart(self)
                for path, role, request, key, reply in recorded:
                    self.assertEqual(reply, self.ask("POST", path, role, request, key=key))
                self.assertEqual(original_summary, self.get("/summary", as_of=7))
                previous = self.exposures(as_of=7)
                self.assertEqual((ecosystem, old, ["lib"], 2, 9),
                                 (previous[0]["ecosystem"], previous[0]["version"], previous[0]["via"],
                                  previous[0]["opened_day"], previous[0]["fix_by"]))
                for endpoint in ("/summary", "/exposures", "/deployments/D.z"):
                    self.error(self.ask("GET", endpoint + "?as_of=8", "ops"), 422, "validation_failed")
                    if stage == 2:
                        self.error(self.ask("GET", endpoint + "?as_of=6", "ops"), 422, "validation_failed")
                self.release("root", "1.0.0" if stage == 1 else "1", ecosystem=ecosystem, day=8,
                             requires=[requirement("lib")])
                self.post("/deployments/D.z/scans", "scanner", s2.reading(
                    8, (ecosystem, "lib", old), (ecosystem, "root", "1.0.0" if stage == 1 else "1")))
                self.assertEqual(["root"], self.exposures()[0]["via"])
                self.assertEqual(previous, self.exposures(as_of=7))
                if stage == 2:
                    result = self.post("/plans", "ops", {"day": 9, "slots": 1}, 201)["plan"]
                    self.assertEqual([], result["upgrades"])
                    native = self.ask("GET", "/_test/export")
                    self.assertEqual(200, native[0])
                    self.decoded(self.ask("POST", "/_test/import", raw=native[1]), 204)
                    self.error(self.ask("GET", "/summary?as_of=6", "ops"), 422, "validation_failed")
                    self.assertEqual(previous, self.exposures(as_of=7))

    def test_11_capacity_history_and_concurrent_bundle_replays(self):
        full = s1.OPTIONS.group == "full"
        fleet_size, hot_count, package_count, release_count = (300, 30, 100, 30) if full else (10, 4, 6, 2)
        teams = tuple(f"group-{n:02}" for n in range(20 if full else 2))
        fleet = [s1.deployment(f"rack-{n:03}", teams[n % len(teams)]) for n in range(fleet_size)]
        self.reset(self.reset_body(fleet, teams))
        high = f"0.{release_count - 1}"
        low = f"0.{release_count - 2}"
        for package in range(package_count):
            for version in range(release_count):
                edges = None
                if package < hot_count:
                    neighbor = f"p{(package + 1) % hot_count:03}"
                    if version == release_count - 1:
                        edges = [requirement(neighbor, high)]
                    else:
                        edges = [requirement(neighbor, fixed=high)]
                self.release(f"p{package:03}", f"0.{version}", ecosystem="heron", requires=edges)
        count = 600 if full else hot_count * 2
        for index in range(count):
            item = s2.alert("heron", f"p{index % hot_count:03}", f"history-{index:03}", fixed=high)
            self.post("/advisories", "feed", item, 201)
        scan = s2.reading(0, *(("heron", f"p{package:03}", low) for package in range(hot_count)))
        for row in fleet:
            self.post(f"/deployments/{row['deployment_id']}/scans", "scanner", scan)
        zero_risk = fleet_size * count * 270
        self.assertEqual(zero_risk, self.get("/summary", as_of=0)["risk"])
        day = 179 if full else 8
        for step in (0, 1):
            result = self.post("/plans", "ops", {"day": step, "slots": hot_count - 1}, 201)
            self.assertEqual([], result["plan"]["upgrades"])
        for step in range(2, day):
            self.post("/plans", "ops", {"day": step, "slots": 0}, 201)
        self.assertEqual(zero_risk * (5 if day - 1 > 7 else 1),
                         self.get("/summary", as_of=day - 1)["risk"])
        barrier = threading.Barrier(50)
        common = s1.fresh()
        requests = [(common, hot_count + 1)] * 23 + [(common, hot_count + 2)] * 12
        requests += [(s1.fresh(), hot_count + 3) for _ in range(15)]

        def submit(pair):
            key, slots = pair
            barrier.wait(timeout=5)
            return self.ask("POST", "/plans", "ops", {"day": day, "slots": slots}, key=key)

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(submit, requests))
        canonical = {}
        for pair, reply in zip(requests, replies, strict=True):
            self.assertEqual(canonical.setdefault(pair, reply), reply)
        winners = [pair for pair, answer in canonical.items() if answer[0] == 201]
        self.assertEqual(1, len(winners))
        winning_key, slots = winners[0]
        first = canonical[winners[0]]
        plan = self.decoded(first, 201)["plan"]
        self.assertEqual(fleet_size * hot_count, len(plan["upgrades"]))
        actual = plan_items(plan)
        expected = {(row["deployment_id"], "heron", f"p{package:03}", high)
                    for row in fleet for package in range(hot_count)}
        self.assertEqual([], sorted(expected - actual)[:3], "legal closures omitted")
        self.assertEqual([], sorted(actual - expected)[:3], "illegal upgrades appeared")
        shared_conflicts = set()
        for pair, reply in canonical.items():
            if pair != winners[0]:
                error = self.decoded(reply, 409)["error"]["code"]
                if pair[0] == common:
                    self.assertIn(error, ("already_planned", "idempotency_key_reuse"))
                    shared_conflicts.add(error)
                else:
                    self.assertEqual("already_planned", error)
        self.assertIn("idempotency_key_reuse", shared_conflicts)
        page = self.get("/exposures", as_of=0, limit=500, ecosystem="heron")
        self.assertEqual(min(500, fleet_size * count), len(page["exposures"]))
        self.assertIs(page["has_more"], fleet_size * count > 500)
        self.assertTrue(all(not row["via"] and not row["overdue"] for row in page["exposures"]))
        if page["has_more"]:
            last = page["exposures"][-1]
            cursor = f"{last['deployment_id']}/{last['advisory_id']}"
            following = self.exposures(as_of=0, ecosystem="heron", limit=1, after=cursor)
            self.assertEqual(1, len(following))
            self.assertGreater((following[0]["deployment_id"], following[0]["advisory_id"]),
                               (last["deployment_id"], last["advisory_id"]))
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        self.assertEqual(first, self.ask("POST", "/plans", "ops", {"day": day, "slots": slots},
                                         key=winning_key))
        self.assertEqual(zero_risk, self.get("/summary", as_of=0)["risk"])
        self.assertEqual(zero_risk * 5, self.get("/summary", as_of=day)["risk"])

    def test_12_underfill_matches_exhaustive_small_graph(self):
        one, two, three = "1.0.0", "2.0.0", "3.0.0"
        graph = {
            "app": {one: [], two: [requirement("bridge", two, three)],
                    three: [requirement("bridge", three)]},
            "bridge": {one: [requirement("app", fixed=two)],
                       two: [requirement("app", two, three)], three: [requirement("app", three)]},
            "client": {one: [requirement("bridge", fixed=three)],
                       two: [requirement("bridge", three)]},
        }
        for package, releases in graph.items():
            for version, edges in releases.items():
                self.release(package, version, requires=edges)
        for package in ("app", "bridge"):
            self.post("/advisories", "feed", s2.alert("plain", package, f"alert-{package}", fixed=two), 201)
        initial = dict.fromkeys(graph, one)
        self.post("/deployments/D.z/scans", "scanner", plain_reading(0, *initial.items()))
        alternatives = [
            dict(zip(graph, choices, strict=True))
            for choices in itertools.product(*(graph[package] for package in graph))
        ]

        def legal(changes):
            versions = {**initial, **changes}
            for package, version in versions.items():
                for edge in graph[package][version]:
                    target = edge["package"]
                    if package not in changes and target not in changes:
                        continue
                    low, high = edge["range"]["introduced"], edge["range"]["fixed"]
                    current = versions[target]
                    if (low is not None and current < low) or (high is not None and current >= high):
                        return False
            return True

        for day, slots in enumerate(range(5)):
            upgrades = self.post("/plans", "ops", {"day": day, "slots": slots}, 201)["plan"]["upgrades"]
            self.assertTrue(all(row["deployment_id"] == "D.z" and row["ecosystem"] == "plain"
                                for row in upgrades))
            chosen = {row["package"]: row["version"] for row in upgrades}
            self.assertEqual(len(upgrades), len(chosen))
            self.assertLessEqual(len(chosen), slots)
            self.assertTrue(all(key in graph and value in graph[key] and value != one
                                for key, value in chosen.items()))
            self.assertTrue(legal(chosen))
            if len(chosen) == slots:
                continue
            for alternative in alternatives:
                if any(alternative[key] != value for key, value in chosen.items()):
                    continue
                combined = {key: value for key, value in alternative.items() if value != one}
                additional_closure = any(key in combined and key not in chosen for key in ("app", "bridge"))
                self.assertFalse(len(combined) <= slots and additional_closure and legal(combined),
                                 f"day {day} omitted a legal simultaneous closure")

    def test_13_direct_stage1_import_keeps_earlier_history_available(self):
        if not s1.OPTIONS.stage1_url:
            self.skipTest("requires the accepted Stage 1 service")
        target = self.service
        self.service = s1.Service(s1.OPTIONS.stage1_url)
        self.reset(self.fixture)
        self.post("/releases", "feed", s1.release(day=1), 201)
        self.post("/advisories", "feed", s1.advisory("before-import", day=2), 201)
        self.post("/deployments/D.z/scans", "scanner", s1.scan([("example", "1.9.0")], 3))
        want_summary = self.get("/summary")
        want_summary["day"] = 6
        want_deployment = self.state()
        want_deployment["packages"][0]["ecosystem"] = "plain"
        want_exposure = {**self.exposures()[0], "ecosystem": "plain", "via": ["example"]}
        self.post("/deployments/D.z/changes", "ops", {"day": 7, "criticality": 5})
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        self.service = target
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        probes = (
            ("/summary", want_summary),
            ("/exposures", {"exposures": [want_exposure], "has_more": False}),
            ("/deployments/D.z", {"deployment": want_deployment}),
        )
        for path, expected in probes:
            with self.subTest(path=path):
                answer = self.ask("GET", f"{path}?as_of=6", "ops")
                self.assertEqual((200, expected), (answer[0], json.loads(answer[1])))
        self.assertEqual(7, self.get("/summary", as_of=7)["day"])


def previous_projection(value):
    if isinstance(value, dict):
        decoration = set()
        if "package" in value and "version" in value:
            decoration.add("requires")
        if "deployment_id" in value and "advisory_id" in value:
            decoration.add("via")
        return {key: previous_projection(item) for key, item in value.items() if key not in decoration}
    if isinstance(value, list):
        return [previous_projection(item) for item in value]
    return value


class PreviousView(s1.Service):
    def request(self, method, path, *args, **kwargs):
        status, raw = super().request(method, path, *args, **kwargs)
        if not raw or path == "/health" or path.startswith("/_test/"):
            return status, raw
        projected = previous_projection(json.loads(raw))
        if s1.OPTIONS.legacy == 1:
            projected = s2.plain_view(projected)
        return status, json.dumps(projected).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--stage1-url")
    parser.add_argument("--stage2-url")
    parser.add_argument("--import-url")
    parser.add_argument("--container")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--group", choices=("contract", "smoke", "full"), default="smoke")
    parser.add_argument("--legacy", type=int, choices=(1, 2), help="rerun a frozen earlier suite")
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST")
    s1.OPTIONS = args = parser.parse_args()
    args.previous_url = args.stage1_url
    loader = unittest.TestLoader()
    s1.ready(s1.Service(args.url))
    if args.select:
        suite = unittest.TestSuite(loader.loadTestsFromName(name, module=__import__(__name__))
                                  for name in args.select)
    elif args.legacy == 1:
        s1.Service = PreviousView
        suite = loader.loadTestsFromTestCase(s1.Contract)
        if args.group != "contract":
            suite.addTests(loader.loadTestsFromTestCase(s1.FailureBattery))
    elif args.legacy == 2:
        s1.Service = PreviousView
        suite = loader.loadTestsFromTestCase(s2.Contract)
    else:
        suite = loader.loadTestsFromTestCase(Contract)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("Slowest response by route (seconds):")
    for route, seconds in sorted(s1.Service.timings.items()):
        print(f"  {route} {seconds:.6f}")
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
