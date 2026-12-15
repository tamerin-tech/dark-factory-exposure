"""Stage 1 acceptance checks against an HTTP service."""

from __future__ import annotations

import argparse
import copy
import http.client
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

from http_check import Http, advisory, deployment, fleet, release, scan


class Stage1(unittest.TestCase):
    api: Http

    def setUp(self):
        self.reset()

    def check(self, reply, status):
        self.assertEqual(reply.status, status)
        if status == 204:
            self.assertIsNone(reply.body)
        return reply.body

    def error(self, reply, status, code):
        body = self.check(reply, status)
        self.assertIs(type(body), dict)
        self.assertEqual(set(body), {"error"})
        self.assertEqual(set(body["error"]), {"code", "message"})
        self.assertEqual(body["error"]["code"], code)
        self.assertIs(type(body["error"]["message"]), str)

    def reset(self, body=None):
        self.check(self.api.post("/_test/reset", body=fleet() if body is None else body), 204)

    def get(self, path, actor="o0"):
        return self.check(self.api.get(path, actor), 200)

    def summary(self, day, count=0, overdue=0, exploited=0, risk=0):
        actual = self.get("/summary")
        expected = {"day": day, "open_exposures": count, "overdue": overdue,
                    "exploited_open": exploited, "risk": risk}
        self.assertEqual(actual, expected)
        self.assertTrue(all(type(value) is int for value in actual.values()))

    def add_release(self, body=None):
        body = release() if body is None else body
        self.assertEqual(self.check(self.api.post("/releases", "f0", body), 201), {"release": body})

    def add_advisory(self, body=None):
        body = advisory() if body is None else body
        expected = {k: v for k, v in body.items() if k != "day"}
        expected.update(published_day=body["day"], exploited_day=None)
        self.assertEqual(self.check(self.api.post("/advisories", "f0", body), 201),
                         {"advisory": expected})

    def install(self, name="D:a", body=None):
        return self.check(self.api.post(f"/deployments/{name}/scans", "s0",
                                        scan() if body is None else body), 200)["deployment"]

    def exposures(self, actor="o0", **params):
        suffix = "?" + urlencode(params) if params else ""
        return self.get("/exposures" + suffix, actor)

    def test_roles_and_precedence(self):
        self.check(self.api.get("/health"), 200)
        self.summary(0)
        self.assertEqual(self.get("/deployments/D:a", "u0")["deployment"],
                         {**deployment("D:a"), "packages": [], "last_scan_day": None})
        self.assertEqual(self.exposures("u2"), {"exposures": [], "has_more": False})

        methods = [
            ("POST", "/releases", "s0"),
            ("POST", "/advisories", "o0"),
            ("POST", "/advisories/missing/exploited", "s0"),
            ("POST", "/deployments/missing/scans", "f0"),
            ("POST", "/deployments/missing/changes", "u0"),
            ("POST", "/tokens", "u0"),
            ("POST", "/plans", "f0"),
            ("GET", "/deployments/missing", "s0"),
            ("GET", "/advisories/missing", "u0"),
            ("GET", "/exposures?limit=0", "s0"),
            ("GET", "/summary", "u0"),
        ]
        for method, path, wrong_role in methods:
            for actor in (None, "none", wrong_role):
                with self.subTest(method=method, path=path, known=actor == wrong_role):
                    reply = self.api.request(method, path, actor=actor, raw=b"{" if method == "POST" else None)
                    expected = (403, "forbidden") if actor == wrong_role else (401, "unauthenticated")
                    self.error(reply, *expected)

        for path, actor in [("/advisories/missing/exploited", "f0"),
                            ("/deployments/missing/scans", "s0"),
                            ("/deployments/missing/changes", "o0")]:
            self.error(self.api.post(path, actor, raw=b"{", key=None), 404, "not_found")
        for path, actor in [("/advisories/missing", "o0"), ("/deployments/missing", "u0"),
                            ("/deployments/D.b", "u0"),
                            ("/exposures?deployment_id=D.b&limit=0", "u0"),
                            ("/exposures?deployment_id=unknown&after=bad", "o0")]:
            self.error(self.api.get(path, actor), 404, "not_found")

        early = release(day=1)
        self.check(self.api.post("/releases", "f0", early, key="first"), 201)
        self.add_release(release(version="1.10.0", day=3))
        bad_early = dict(early, extra=None)
        self.error(self.api.post("/releases", "f0", bad_early, key="first"), 422, "validation_failed")
        self.error(self.api.post("/releases", "f0", dict(early, day=0), key="first"),
                   409, "idempotency_key_reuse")
        self.error(self.api.post("/advisories", "f0", advisory(day=0), key="first"),
                   409, "idempotency_key_reuse")
        self.error(self.api.post("/releases", "f0", early), 409, "stale_time")
        self.assertEqual(self.check(self.api.post("/releases", "f0", early, key="first"), 201),
                         {"release": early})
        self.error(self.api.post("/releases", "f0", dict(early, day=10)), 409, "already_released")
        self.summary(3)
        self.add_release(release(version="1.11.0", day=3))

    def test_body_validation_at_each_depth(self):
        path_specs = [
            ("/releases", "f0", release(), {"package", "version", "day"}),
            ("/advisories", "f0", advisory(), {"advisory_id", "package", "ranges", "severity",
                                             "likelihood", "day"}),
            ("/deployments/D:a/scans", "s0", scan(), {"packages", "day"}),
            ("/deployments/D:a/changes", "o0", {"day": 2, "windows": [1]}, {"day", "windows"}),
            ("/plans", "o0", {"day": 0, "slots": 0}, {"day", "slots"}),
            ("/tokens", "o0", {"day": 0, "role": "feed", "token": "f1"}, {"day", "role", "token"}),
        ]
        self.add_advisory()
        path_specs.append(("/advisories/A:0/exploited", "f0", {"day": 0}, {"day"}))
        path_specs.append(("/_test/reset", None, fleet(), set(fleet())))
        for path, actor, valid, required in path_specs:
            cases = [("bad root", body) for body in (None, [], "", True, 1)]
            cases.append(("unknown root member", dict(valid, surprise=None)))
            cases.extend((f"missing {member}", {k: v for k, v in valid.items() if k != member})
                         for member in sorted(required))
            if "day" in valid:
                cases.extend(("day type or range", dict(valid, day=value))
                             for value in (None, True, False, 1.0, "0", -1, [], {}))
            for label, body in cases:
                with self.subTest(path=path, case=label):
                    self.error(self.api.post(path, actor, body), 422, "validation_failed")
            for raw in (b"", b"{", b"\xff", b'{"day":0}{}', b'{"day":NaN}'):
                with self.subTest(path=path, case="malformed JSON"):
                    self.error(self.api.post(path, actor, raw=raw), 422, "validation_failed")

        nested_cases = [
            ("/advisories", "f0", advisory(), "ranges",
             [None, {}, [], [None], [False], [[], {}], [{"introduced": None}],
              [{"fixed": None}], [{"introduced": None, "fixed": None, "extra": 0}],
              [{"introduced": 0, "fixed": None}], [{"introduced": None, "fixed": False}],
              [{"introduced": None, "fixed": "1.2.3\n"}],
              [{"introduced": "2.0.0", "fixed": "1.0.0"}],
              [{"introduced": "1.0.0", "fixed": "1.0.0"}],
              [{"introduced": None, "fixed": None}] * 11]),
            ("/deployments/D:a/scans", "s0", scan(), "packages",
             [None, {}, [None], [[]], [1], [{}], [{"package": "lib-a"}], [{"version": "1.9.0"}],
              [{"package": "lib-a", "version": "1.9.0", "extra": None}],
              [{"package": "lib-a\n", "version": "1.9.0"}],
              [{"package": "lib-a", "version": "1.9.0\n"}],
              [{"package": False, "version": "1.9.0"}],
              [{"package": "lib-a", "version": 190}],
              scan()["packages"] * 2]),
            ("/_test/reset", None, fleet(), "teams",
             [None, {}, [None], [[]], [{}], [{"team_id": "T.0"}], [{"token": "u0"}],
              [dict(fleet()["teams"][0], extra=None)], [dict(fleet()["teams"][0], token="")],
              [dict(fleet()["teams"][0], token=0)], [dict(fleet()["teams"][0], token="f0")],
              [dict(fleet()["teams"][0], team_id="T.0\n")],
              [dict(fleet()["teams"][0], team_id="T" * 65)],
              fleet()["teams"] + [dict(fleet()["teams"][0], token="u9")],
              fleet()["teams"] + [dict(fleet()["teams"][0], team_id="T.9")]]),
            ("/_test/reset", None, fleet(), "deployments",
             [None, {}, [None], [[]], [{}], [dict(deployment("D:a"), extra=None)],
              [dict(deployment("D:a"), team_id="missing")],
              [dict(deployment("D:a"), deployment_id="D:a\n")],
              [dict(deployment("D:a"), deployment_id="")],
              [dict(deployment("D:a"), deployment_id="d" * 65)],
              [dict(deployment("D:a"), deployment_id=False)],
              [dict(deployment("D:a"), deployment_id="a/b")],
              [dict(deployment("D:a"), team_id=0)], [deployment("D:a"), deployment("D:a")]]),
        ]
        for path, actor, base, field, alternatives in nested_cases:
            for index, candidate in enumerate(alternatives):
                with self.subTest(path=path, field=field, case=index):
                    self.error(self.api.post(path, actor, dict(base, **{field: candidate})),
                               422, "validation_failed")

        for field in deployment("D:a"):
            missing = {k: v for k, v in deployment("D:a").items() if k != field}
            self.error(self.api.post("/_test/reset", body=fleet([missing])), 422, "validation_failed")
        for field, values in (
            ("criticality", [None, False, 3.0, "1", 0, 6, []]),
            ("windows", [None, 1, {}, "", [], [True], ["0"], [0.0], [0, 0], [-1], [7]]),
        ):
            for index, value in enumerate(values):
                with self.subTest(field=field, candidate=index):
                    settings = {field: value}
                    self.error(self.api.post("/deployments/D:a/changes", "o0", {"day": 0, **settings}),
                               422, "validation_failed")
                    reset = fleet([dict(deployment("D:a"), **settings)])
                    self.error(self.api.post("/_test/reset", body=reset), 422, "validation_failed")
        for field in ("feed_token", "scanner_token", "ops_token"):
            for value in (None, "", 0, "u0"):
                self.error(self.api.post("/_test/reset", body=dict(fleet(), **{field: value})),
                           422, "validation_failed")

        scalar_cases = [
            ("/releases", "f0", release(), "package", [None, 1, "", "Upper", "x_y", "-x",
                                                      "a.b", "é", "x" * 65, "lib-a\n"]),
            ("/releases", "f0", release(), "version", [None, 1, "", "1.02.0", "1.2.3\n",
                                                      "1000000000.0.0", "1.2", "-1.0.0", "1.0.0-rc", "١.0.0"]),
            ("/advisories", "f0", advisory(), "advisory_id", [None, 0, "", "a b", "é", "a" * 65, "A:0\n"]),
            ("/advisories", "f0", advisory(), "package", [None, "Lib-a", "a" * 65, "lib-a\n"]),
            ("/advisories", "f0", advisory(), "severity", [None, -1, 101, True, "90", 90.0]),
            ("/advisories", "f0", advisory(), "likelihood", [None, -1, 1001, False, "0", 1.0]),
            ("/plans", "o0", {"day": 0, "slots": 0}, "slots", [None, -1, 1001, False, "0", 1.0]),
            ("/tokens", "o0", {"day": 0, "role": "feed", "token": "f1"}, "role",
             [None, 0, "", "ops", "team", "feed\n"]),
            ("/tokens", "o0", {"day": 0, "team_id": "T.0", "token": "u9"}, "team_id",
             [None, 0, "", "T /0", "T.0\n", "T" * 65]),
            ("/tokens", "o0", {"day": 0, "role": "feed", "token": "f1"}, "token",
             [None, 0, "", False, [], {}]),
        ]
        for path, actor, base, field, values in scalar_cases:
            for index, value in enumerate(values):
                with self.subTest(path=path, field=field, candidate=index):
                    self.error(self.api.post(path, actor, dict(base, **{field: value})),
                               422, "validation_failed")
        self.error(self.api.post("/tokens", "o0", {"day": 0, "role": "scanner",
                                                   "team_id": "T.0", "token": "s1"}),
                   422, "validation_failed")
        self.error(self.api.post("/tokens", "o0", {"day": 9, "team_id": "unknown", "token": "u9"}),
                   404, "not_found")
        self.error(self.api.post("/deployments/D:a/scans", "s0", scan(day=5)), 409, "unknown_release")

        self.summary(0)
        long_name = "1" + "a" * 63
        self.add_release(release(long_name, "999999999.0.999999999"))
        ten_ranges = [{"introduced": f"1.{i}.0", "fixed": f"1.{i + 1}.0"} for i in range(10)]
        self.add_advisory(advisory("Z" * 64, long_name, severity=100, likelihood=1000, ranges=ten_ranges))
        self.assertEqual(self.install(body=scan(packages=[]))["packages"], [])

    def test_replays_and_identity_changes(self):
        releases = "/releases"
        for key in (None, "", "k" * 201):
            self.error(self.api.post(releases, "f0", release(), key=key), 422, "validation_failed")
        first = self.check(self.api.post(releases, "f0", release(), key="q"), 201)
        change = {"team_id": "T.0", "token": "u9", "day": 4}
        self.assertEqual(self.check(self.api.post("/tokens", "o0", change, key="q"), 200),
                         {"token": {"team_id": "T.0", "day": 4}})
        self.error(self.api.get("/deployments/D:a", "u0"), 401, "unauthenticated")
        self.get("/deployments/D:a", "u9")
        self.error(self.api.post("/tokens", "o0", {"role": "scanner", "token": "u0", "day": 7}),
                   409, "token_taken")
        self.error(self.api.post("/tokens", "o0", {"role": "scanner", "token": "u9", "day": 7}),
                   409, "token_taken")

        held = self.api.post("/deployments/D:a/scans", "s0", scan(day=5, packages=[("lib-b", "1.0.0")]),
                             key="later-known")
        self.error(held, 409, "unknown_release")
        stale = self.api.post("/releases", "f0", release("lib-stale", day=3), key="stale")
        self.error(stale, 409, "stale_time")
        rotated = self.check(self.api.post("/tokens", "o0", {"role": "feed", "token": "f1", "day": 5}), 200)
        self.assertFalse('"f1"' in json.dumps(rotated), "Rotation echoed the replacement")
        self.error(self.api.post(releases, "f0", release(), key="q"), 401, "unauthenticated")
        self.assertEqual(self.check(self.api.post(releases, "f1", release(), key="q"), 201), first)
        after = self.api.post("/releases", "f1", release("lib-stale", day=3), key="stale")
        self.assertEqual((after.status, after.body), (stale.status, stale.body))
        self.check(self.api.post(releases, "f1", release("lib-b", "1.0.0", 5), key="k" * 200), 201)
        rotated = self.check(self.api.post("/tokens", "o0", {"role": "scanner", "token": "s1", "day": 5}), 200)
        self.assertFalse('"s1"' in json.dumps(rotated), "Rotation echoed the replacement")
        scan_body = scan(day=5, packages=[("lib-b", "1.0.0")])
        replay = self.api.post("/deployments/D:a/scans", "s1", scan_body, key="later-known")
        self.assertEqual((replay.status, replay.body), (held.status, held.body))
        self.error(self.api.post("/deployments/D.b/scans", "s1", scan_body, key="later-known"),
                   409, "idempotency_key_reuse")
        installed = self.check(self.api.post("/deployments/D:a/scans", "s1", scan_body, key="q"), 200)
        self.assertEqual(installed["deployment"]["packages"], scan_body["packages"])
        self.summary(5)

    def test_key_required_and_replay_on_every_mutation(self):
        self.add_release()
        self.add_advisory()
        requests = [
            ("/releases", "f0", release(version="1.10.0", day=1), 201),
            ("/advisories", "f0", advisory("A:new", day=1), 201),
            ("/advisories/A:0/exploited", "f0", {"day": 1}, 200),
            ("/deployments/D:a/scans", "s0", scan(day=1), 200),
            ("/deployments/D:a/changes", "o0", {"day": 1, "windows": [1], "criticality": 4}, 200),
            ("/tokens", "o0", {"day": 1, "team_id": "T.1", "token": "u9"}, 200),
            ("/plans", "o0", {"day": 1, "slots": 0}, 201),
        ]
        saved = []
        for index, (path, actor, body, status) in enumerate(requests):
            for bad_key in (None, "", "x" * 201):
                with self.subTest(path=path, case="bad key"):
                    self.error(self.api.post(path, actor, body, key=bad_key), 422, "validation_failed")
            key = f"k-{index}"
            saved.append(self.check(self.api.post(path, actor, body, key=key), status))
        self.check(self.api.post("/deployments/D:a/scans", "s0", scan(day=2, packages=[])), 200)
        self.check(self.api.post("/deployments/D:a/changes", "o0", {"day": 2, "criticality": 5}), 200)
        self.check(self.api.post("/tokens", "o0", {"day": 2, "team_id": "T.1", "token": "u8"}), 200)
        for index, (path, actor, body, status) in enumerate(requests):
            with self.subTest(path=path, case="stale exact replay"):
                reply = self.api.post(path, actor, body, key=f"k-{index}")
                self.assertEqual(self.check(reply, status), saved[index])
        self.summary(2)
        record = self.get("/deployments/D:a")["deployment"]
        self.assertEqual((record["packages"], record["criticality"]), ([], 5))
        self.error(self.api.get("/deployments/D.b", "u9"), 401, "unauthenticated")
        self.get("/deployments/D.b", "u8")

    def test_exposure_lifecycle_and_exact_risk(self):
        for version in ("1.9.0", "1.10.0", "1.11.0", "2.0.0"):
            self.add_release(release(version=version))
        represented = [
            {"introduced": "1.9.0", "fixed": "1.11.0"},
            {"introduced": "1.10.0", "fixed": "2.0.0"},
        ]
        first = advisory("A.89", severity=89, day=1, ranges=represented)
        self.add_advisory(first)
        self.install(body=scan(day=3))
        for severity in (0, 39, 40, 69, 70, 90, 100):
            self.add_advisory(advisory(f"A.{severity:02}", severity=severity, day=4, ranges=represented))
        self.add_advisory(advisory("A:other", package="never-released", severity=100, day=4))
        self.error(self.api.post("/advisories", "f0", dict(first, day=4)), 409, "already_exists")
        weights = {f"A.{n:02}": n for n in (0, 39, 40, 69, 70, 89, 90, 100)}
        dates = {"A.00": 184, "A.39": 184, "A.40": 94, "A.69": 94, "A.70": 34,
                 "A.89": 33, "A.90": 11, "A.100": 11}

        def expect(day, criticality, version="1.9.0", exploited=frozenset()):
            expected = [
                {"deployment_id": "D:a", "advisory_id": name, "package": "lib-a",
                 "version": version, "opened_day": 3 if name == "A.89" else 4,
                 "fix_by": dates[name], "exploited": name in exploited, "overdue": day > dates[name]}
                for name in sorted(weights)
            ]
            self.assertEqual(self.exposures(), {"exposures": expected, "has_more": False})
            risk = sum(criticality * weights[row["advisory_id"]] * (10 if row["exploited"] else 1)
                       * (5 if row["overdue"] else 1) for row in expected)
            self.summary(day, len(expected), sum(row["overdue"] for row in expected),
                         len(exploited), risk)

        expect(4, 2)
        self.install(body=scan(day=5, packages=[("lib-a", "1.11.0")]))
        self.check(self.api.post("/deployments/D:a/changes", "o0", {"day": 6, "criticality": 5}), 200)
        flagged = self.check(self.api.post("/advisories/A.90/exploited", "f0", {"day": 11}), 200)
        self.assertEqual(flagged["advisory"]["exploited_day"], 11)
        self.assertEqual(self.get("/advisories/A.90"), flagged)
        expect(11, 5, "1.11.0", {"A.90"})
        self.error(self.api.post("/advisories/A.90/exploited", "f0", {"day": 12}),
                   409, "already_exploited")
        expect(11, 5, "1.11.0", {"A.90"})
        self.check(self.api.post("/plans", "o0", {"day": 12, "slots": 0}), 201)
        expect(12, 5, "1.11.0", {"A.90"})
        self.install(body=scan(day=12, packages=[("lib-a", "2.0.0")]))
        self.summary(12)
        self.install(body=scan(day=13))
        reopened = self.exposures()["exposures"]
        self.assertEqual(len(reopened), 8)
        self.assertTrue(all(row["opened_day"] == 13 for row in reopened))
        self.assertEqual(next(row["fix_by"] for row in reopened if row["advisory_id"] == "A.90"), 20)
        self.install(body=scan(day=13, packages=[]))
        self.summary(13)
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["last_scan_day"], 13)

    def test_unbounded_integer_days(self):
        day = 10 ** 20 + 3
        self.add_release(release(day=day))
        self.install(body=scan(day=day))
        self.add_advisory(advisory(day=day))
        self.assertEqual(self.exposures()["exposures"][0]["fix_by"], day + 7)
        self.check(self.api.post("/plans", "o0", {"day": day + 8, "slots": 0}), 201)
        self.summary(day + 8, count=1, overdue=1, risk=2 * 90 * 5)

    def test_plans_use_numeric_versions_and_fill_slots(self):
        self.reset(fleet([deployment("a"), deployment("closed", windows=[0]),
                          deployment("idle"), deployment("fixed")]))
        for name, versions in {"lib-a": ("1.13.0", "1.8.0", "1.10.0", "1.9.0"),
                               "lib-b": ("0.0.0", "0.0.1"), "lib-c": ("0.0.0", "0.0.1")}.items():
            for version in versions:
                self.add_release(release(name, version))
        for name in ("a", "closed"):
            self.install(name, scan(packages=[("lib-b", "0.0.0"), ("lib-a", "1.9.0")]))
        self.install("fixed", scan(packages=[("lib-c", "0.0.0")]))
        self.add_advisory(advisory("A:a", severity=0))
        self.add_advisory(advisory("A:b", severity=0, ranges=[
            {"introduced": "1.9.0", "fixed": "1.10.0"},
            {"introduced": "1.13.0", "fixed": None},
        ]))
        self.add_advisory(advisory("A:c", package="lib-b", severity=0,
                                   ranges=[{"introduced": None, "fixed": "0.0.1"}]))
        self.add_advisory(advisory("A:d", package="lib-c", severity=100,
                                   ranges=[{"introduced": None, "fixed": None}]))

        before = self.get("/deployments/a")
        self.assertEqual([row["package"] for row in before["deployment"]["packages"]], ["lib-a", "lib-b"])
        zero = self.check(self.api.post("/plans", "o0", {"day": 0, "slots": 0}), 201)
        self.assertEqual(zero, {"plan": {"day": 0, "slots": 0, "upgrades": []}})
        first = self.check(self.api.post("/plans", "o0", {"day": 1, "slots": 1}), 201)["plan"]
        self.assertEqual(len(first["upgrades"]), 1)
        first_row = first["upgrades"][0]
        legal_first = {("a", "lib-a", "1.10.0"), ("a", "lib-a", "1.13.0"),
                       ("a", "lib-b", "0.0.1"), ("fixed", "lib-c", "0.0.1")}
        self.assertIn((first_row["deployment_id"], first_row["package"], first_row["version"]), legal_first)
        body = {"day": 2, "slots": 1000}
        saved = self.check(self.api.post("/plans", "o0", body, key="plan"), 201)["plan"]
        self.assertEqual({k: saved[k] for k in body}, body)
        seen = set()
        for row in saved["upgrades"]:
            pair = (row["deployment_id"], row["package"])
            self.assertNotIn(pair, seen)
            seen.add(pair)
            self.assertIn((*pair, row["version"]), legal_first)
        self.assertTrue({("a", "lib-a"), ("a", "lib-b")} <= seen)
        self.assertEqual(self.get("/deployments/a"), before)
        self.error(self.api.post("/plans", "o0", body), 409, "already_planned")
        self.check(self.api.post("/deployments/closed/changes", "o0", {"day": 3, "windows": [3]}), 200)
        later = self.check(self.api.post("/plans", "o0", {"day": 3, "slots": 10}), 201)["plan"]
        self.assertTrue({("closed", "lib-a"), ("closed", "lib-b")} <= {
            (row["deployment_id"], row["package"]) for row in later["upgrades"]
        })
        self.assertEqual(self.check(self.api.post("/plans", "o0", body, key="plan"), 201), {"plan": saved})

    def test_paging_and_team_isolation(self):
        names = [":d", "D:one", "D_one", "d.one"]
        self.reset(fleet([deployment(name, f"T.{index % 2}") for index, name in enumerate(names)]))
        self.add_release()
        for name in names:
            self.install(name)
        ids = [":A", "A.two", "a_one"]
        for name in ids:
            self.add_advisory(advisory(name))
        expected = [(dep, adv) for dep in sorted(names) for adv in sorted(ids)]

        def pairs(answer):
            return [(row["deployment_id"], row["advisory_id"]) for row in answer["exposures"]]

        self.assertEqual(pairs(self.exposures()), expected)
        self.assertEqual(pairs(self.exposures("u0")), [pair for pair in expected if pair[0] in names[::2]])
        self.assertEqual(pairs(self.exposures("u1")), [pair for pair in expected if pair[0] in names[1::2]])
        self.assertEqual(self.exposures("u2"), {"exposures": [], "has_more": False})
        for size in (1, 3, 5, 12, 500):
            gathered = []
            cursor = {}
            for _ in range(len(expected) + 1):
                page = self.exposures(limit=size, **cursor)
                current = pairs(page)
                self.assertLessEqual(len(current), size)
                gathered.extend(current)
                self.assertIs(type(page["has_more"]), bool)
                self.assertEqual(page["has_more"], len(gathered) < len(expected))
                if not page["has_more"]:
                    break
                cursor = {"after": "/".join(current[-1])}
            self.assertEqual(gathered, expected)
        for position in ("0/a", "D:one/B", "D:one/a_one", "zz/zz"):
            self.assertEqual(pairs(self.exposures(after=position)),
                             [pair for pair in expected if pair > tuple(position.split("/"))])
        self.assertEqual(pairs(self.exposures("u0", deployment_id="D_one", after="D_one/:A")),
                         [("D_one", "A.two"), ("D_one", "a_one")])
        for query in ({"limit": 0}, {"limit": 501}, {"limit": "1.0"}, {"limit": "one"},
                      {"after": ""}, {"after": "D:one"}, {"after": "D:one/"}, {"after": "D:one//A"},
                      {"after": f"{'d' * 65}/A"}, {"after": "D:one/A\n"}, {"after": "D one/A"}):
            self.error(self.api.get("/exposures?" + urlencode(query), "o0"), 422, "validation_failed")

    def test_state_transfer(self):
        self.add_release()
        self.add_release(release(version="1.10.0"))
        self.add_advisory()
        self.install()
        self.check(self.api.post("/deployments/D:a/changes", "o0", {"day": 1, "criticality": 4}), 200)
        self.check(self.api.post("/advisories/A:0/exploited", "f0", {"day": 2}), 200)
        self.check(self.api.post("/tokens", "o0", {"role": "feed", "token": "f1", "day": 3}), 200)
        successful_plan = self.api.post("/plans", "o0", {"day": 3, "slots": 1}, key="kept")
        self.check(successful_plan, 201)
        refused_plan = self.api.post("/plans", "o0", {"day": 3, "slots": 1}, key="refused")
        self.error(refused_plan, 409, "already_planned")
        self.summary(3, count=1, exploited=1, risk=3600)

        paths = [("/summary", "o0"), ("/advisories/A:0", "o0"), ("/deployments/D:a", "u0"),
                 ("/exposures", "u0"), ("/exposures", "u1")]
        snapshot = [(path, actor, self.get(path, actor)) for path, actor in paths]
        exported = self.check(self.api.get("/_test/export"), 200)
        peer = self.peer or self.api
        self.check(peer.post("/_test/reset", body=fleet([], team_count=1)), 204)
        self.assertEqual(self.check(peer.get("/summary", "o0"), 200)["day"], 0)
        self.check(peer.post("/_test/import", body=exported), 204)
        for path, actor, expected in snapshot:
            self.assertEqual(self.check(peer.get(path, actor), 200), expected)
        for key, saved in (("kept", successful_plan), ("refused", refused_plan)):
            replay = peer.post("/plans", "o0", {"day": 3, "slots": 1}, key=key)
            self.assertEqual((replay.status, replay.body), (saved.status, saved.body))
        self.error(peer.post("/releases", "f0", release(day=3)), 401, "unauthenticated")
        self.error(peer.post("/tokens", "o0", {"role": "scanner", "token": "f0", "day": 3}),
                   409, "token_taken")
        self.error(peer.post("/releases", "f1", release(day=2)), 409, "stale_time")
        self.error(peer.post("/releases", "f1", release(day=3)), 409, "already_released")
        tampered = copy.deepcopy(exported)
        if isinstance(tampered, dict):
            tampered["examiner-foreign-member"] = None
        elif isinstance(tampered, list):
            tampered.append(None)
        else:
            tampered = {"foreign": tampered}
        for invalid in ({"unrecognized": []}, tampered):
            self.error(peer.post("/_test/import", body=invalid), 422, "validation_failed")
        self.error(peer.post("/_test/import", raw=b"{"), 422, "validation_failed")
        for path, actor, expected in snapshot:
            self.assertEqual(self.check(peer.get(path, actor), 200), expected)

        future = scan(day=3, packages=[("lib-a", "1.10.0")])
        advanced = peer.post("/deployments/D:a/scans", "s0", future, key="after-import")
        result = self.check(advanced, 200)
        self.assertEqual(result["deployment"]["packages"], future["packages"])
        self.assertEqual(self.check(peer.get("/exposures", "o0"), 200),
                         {"exposures": [], "has_more": False})
        if self.peer is not None:
            source = self.api.post("/deployments/D:a/scans", "s0", future, key="after-import")
            self.assertEqual((source.status, source.body), (advanced.status, advanced.body))

    def race_plans(self, callers, day, slots, count):
        start = threading.Barrier(callers)
        key = f"shared-plan-{day}"

        def attempt(i):
            start.wait(timeout=5)
            return self.api.post("/plans", "o0", {"day": day, "slots": slots if i < count else 0},
                                 key=key)

        with ThreadPoolExecutor(max_workers=callers) as pool:
            replies = list(pool.map(attempt, range(callers)))
        winners = [reply for reply in replies if reply.status == 201]
        self.assertTrue(winners)
        accepted_slots = winners[0].body["plan"]["slots"]
        for i, reply in enumerate(replies):
            if (slots if i < count else 0) == accepted_slots:
                self.assertEqual(self.check(reply, 201), winners[0].body)
            else:
                self.error(reply, 409, "idempotency_key_reuse")
        self.error(self.api.post("/plans", "o0", {"day": day, "slots": slots}), 409, "already_planned")
        return winners[0].body["plan"], max(reply.seconds for reply in replies)

    def test_smoke_concurrency(self):
        _, elapsed = self.race_plans(8, day=3, slots=2, count=4)
        self.assertLessEqual(elapsed, 0.5)
        self.summary(3)

    def test_capacity_concurrency(self):
        self.reset(fleet([deployment(f"D{i:03}", f"T.{i % 20}") for i in range(300)], team_count=20))
        packages = [f"pkg-{i:02}" for i in range(100)]
        for package in packages:
            for j in range(30):
                self.add_release(release(package, f"0.{j}.0"))
        for package in packages:
            for j in range(6):
                self.add_advisory(advisory(f"{package}:{j}", package, severity=100,
                                           ranges=[{"introduced": None, "fixed": "0.1.0"}]))
        for i in range(300):
            selected = [packages[(i + j) % 100] for j in range(30)]
            self.install(f"D{i:03}", scan(packages=[(package, "0.0.0") for package in selected]))
        self.summary(0, count=54000, risk=10800000)
        default = self.exposures()
        self.assertEqual(len(default["exposures"]), 100)
        self.assertIs(default["has_more"], True)

        for scenario, count, day in [("duplicates", 50, 178), ("conflicts", 25, 179)]:
            plan, elapsed = self.race_plans(50, day=day, slots=1000, count=count)
            self.assertEqual(plan["day"], day)
            self.assertEqual(len(plan["upgrades"]), plan["slots"])
            pairs = {(row["deployment_id"], row["package"]) for row in plan["upgrades"]}
            self.assertEqual(len(pairs), plan["slots"])
            print(f"capacity {scenario} 50 in flight, maximum response {elapsed:.3f}s", flush=True)
            self.assertLessEqual(elapsed, 0.5)
        self.summary(179, count=54000, overdue=54000, risk=54000000)

    def test_hard_restart(self):
        self.add_release()
        self.add_release(release(version="1.10.0"))
        self.add_advisory()
        self.install(body=scan(day=2))
        self.check(self.api.post("/tokens", "o0", {"role": "feed", "token": "f1", "day": 3}), 200)
        saved = self.api.post("/plans", "o0", {"day": 4, "slots": 1}, key="restart-plan")
        self.check(saved, 201)
        denied = self.api.post("/deployments/D:a/scans", "s0", scan(day=5, packages=[("later", "1.0.0")]),
                               key="restart-refused")
        self.error(denied, 409, "unknown_release")
        before = self.exposures()
        self.restart()
        self.assertEqual(self.exposures(), before)
        self.summary(4, count=1, risk=180)
        self.error(self.api.post("/releases", "f0", release(day=4)), 401, "unauthenticated")
        self.check(self.api.post("/releases", "f1", release("later", "1.0.0", 5)), 201)
        for path, actor, body, key, expected in (
            ("/plans", "o0", {"day": 4, "slots": 1}, "restart-plan", saved),
            ("/deployments/D:a/scans", "s0", scan(day=5, packages=[("later", "1.0.0")]),
             "restart-refused", denied),
        ):
            replay = self.api.post(path, actor, body, key=key)
            self.assertEqual((replay.status, replay.body), (expected.status, expected.body))
        self.error(self.api.post("/plans", "o0", {"day": 4, "slots": 2}, key="restart-plan"),
                   409, "idempotency_key_reuse")
        self.summary(5, count=1, risk=180)


HEAVY_TESTS = {"test_capacity_concurrency", "test_hard_restart"}


def docker_restart(api, container):
    import re
    import subprocess

    if re.fullmatch(r"[0-9a-f]{64}", container) is None:
        raise ValueError("Supply the exact Docker container ID")
    subprocess.run(["docker", "kill", "--signal=KILL", container], check=True, capture_output=True)
    started = time.monotonic()
    subprocess.run(["docker", "start", container], check=True, capture_output=True)
    while time.monotonic() - started < 30:
        try:
            if api.get("/health").status == 200:
                print(f"restart readiness {time.monotonic() - started:.3f}s", flush=True)
                return
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(0.1)
    raise AssertionError("No healthy response within 30s of container start")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--peer-url")
    parser.add_argument("--container-id")
    parser.add_argument("--mode", choices=("smoke", "full", "capacity"), default="smoke")
    parser.add_argument("--test", action="append", help="Select named test methods.")
    args = parser.parse_args()
    names = unittest.defaultTestLoader.getTestCaseNames(Stage1)
    selected = args.test
    if selected is None:
        selected = names
        if args.mode == "smoke":
            selected = [name for name in names if name not in HEAVY_TESTS]
        elif args.mode == "capacity":
            selected = ["test_capacity_concurrency"]
    if not set(selected) <= set(names):
        parser.error("Unknown test method")
    if "test_hard_restart" in selected and not args.container_id:
        parser.error("Hard restart requires --container-id")
    if args.mode == "full" and args.test is None and not args.peer_url:
        parser.error("Full verification requires a second HTTP service at --peer-url")
    Stage1.api = Http(args.url)
    Stage1.peer = Http(args.peer_url) if args.peer_url else None
    Stage1.restart = lambda self: docker_restart(self.api, args.container_id)
    suite = unittest.TestSuite(Stage1(name) for name in selected)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
