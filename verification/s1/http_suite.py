"""Independent Stage 1 tests. Run against an expendable service: tests reset it."""

import argparse
import concurrent.futures
import copy
import http.client
import json
import os
import subprocess
import threading
import time
import unittest
import uuid
from urllib.parse import urlencode, urlsplit


class Service:
    timings = {}
    timing_lock = threading.Lock()

    def __init__(self, url):
        address = urlsplit(url)
        self.host = address.hostname
        self.port = address.port

    def request(self, method, path, body=None, *, auth=None, key=None, raw=None):
        limit = 5 if path in ("/_test/reset", "/_test/import") else 0.5
        connection = http.client.HTTPConnection(self.host, self.port, timeout=limit)
        headers = {}
        if body is not None or raw is not None:
            headers["Content-Type"] = "application/json"
        if auth is not None:
            headers["Authorization"] = "Bearer " + auth
        if key is not None:
            headers["Idempotency-Key"] = key
        payload = raw if raw is not None else None if body is None else json.dumps(body)
        started = time.monotonic()
        try:
            connection.request(method, path, body=payload, headers=headers)
            reply = connection.getresponse()
            result = reply.status, reply.read()
        except OSError as exc:
            raise AssertionError(f"{method} {path} transport error: {type(exc).__name__}") from None
        finally:
            connection.close()
        elapsed = time.monotonic() - started
        route = path.split("?", 1)[0].split("/")
        if len(route) > 2 and route[1] in ("deployments", "advisories"):
            route[2] = "{id}"
        name = method + " " + "/".join(route)
        with self.timing_lock:
            self.timings[name] = max(elapsed, self.timings.get(name, 0))
        if elapsed > limit:
            raise AssertionError(f"{method} {path} took {elapsed:.3f}s, limit {limit:g}s")
        return result


def fresh():
    return uuid.uuid4().hex


def deployment(name, team="A", criticality=3, windows=None):
    return {
        "deployment_id": name,
        "team_id": team,
        "criticality": criticality,
        "windows": [0, 1, 2, 3, 4, 5, 6] if windows is None else windows,
    }


def ranged(introduced=None, fixed=None):
    return {"introduced": introduced, "fixed": fixed}


def advisory(name, *, package="example", ranges=None, severity=90, likelihood=27, day=0):
    return {
        "advisory_id": name,
        "package": package,
        "ranges": [ranged(fixed="1.10.0")] if ranges is None else ranges,
        "severity": severity,
        "likelihood": likelihood,
        "day": day,
    }


def release(package="example", version="1.9.0", day=0):
    return {"package": package, "version": version, "day": day}


def scan(packages, day=0):
    return {
        "day": day,
        "packages": [{"package": p, "version": v} for p, v in packages],
    }


class StageCase(unittest.TestCase):
    def setUp(self):
        self.service = Service(OPTIONS.url)
        self.roles = {role: fresh() for role in ("feed", "scanner", "ops", "A", "B")}
        self.fixture = self.reset_body([
            deployment("D.z"),
            deployment("D:a", "B", criticality=5, windows=[6]),
            deployment("d-1", windows=[0, 1]),
        ])
        self.reset(self.fixture)

    def reset_body(self, deployments, teams=("A", "B")):
        for team in teams:
            if team not in self.roles:
                self.roles[team] = fresh()
        return {
            "teams": [{"team_id": team, "token": self.roles[team]} for team in teams],
            "deployments": deployments,
            **{f"{role}_token": self.roles[role] for role in ("feed", "scanner", "ops")},
        }

    def ask(self, method, path, role=None, body=None, *, key=None, raw=None):
        return self.service.request(
            method, path, body, auth=self.roles.get(role), key=key, raw=raw
        )

    def decoded(self, reply, expected):
        status, raw = reply
        self.assertEqual(expected, status)
        if expected == 204:
            self.assertEqual(b"", raw)
            return None
        try:
            return json.loads(raw)
        except (ValueError, UnicodeError):
            self.fail("response is not JSON")

    def error(self, reply, expected, code):
        record = self.decoded(reply, expected)
        self.assertIsInstance(record, dict)
        self.assertEqual({"error"}, set(record))
        self.assertIsInstance(record["error"], dict)
        self.assertEqual({"code", "message"}, set(record["error"]))
        self.assertEqual(code, record["error"].get("code"))
        self.assertIsInstance(record["error"].get("message"), str)
        return record

    def reset(self, fixture):
        self.decoded(self.ask("POST", "/_test/reset", body=fixture), 204)

    def post(self, path, role, body, expected=200, *, key=None):
        return self.decoded(self.ask("POST", path, role, body, key=key or fresh()), expected)

    def denied(self, path, role, body, status, code, *, key=None):
        return self.error(self.ask("POST", path, role, body, key=key or fresh()), status, code)

    def get(self, path, role="ops", **params):
        if params:
            path += "?" + urlencode(params)
        return self.decoded(self.ask("GET", path, role), 200)

    def seed(self):
        for version in ("1.10.0", "1.9.0", "2.0.0"):
            body = release(version=version)
            self.assertEqual({"release": body}, self.post("/releases", "feed", body, 201))
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.9.0")]))

    def state(self, name="D.z"):
        return self.get(f"/deployments/{name}")["deployment"]

    def exposures(self, role="ops", **params):
        return self.get("/exposures", role, **params)["exposures"]


class Contract(StageCase):
    def test_01_health_reset_and_caller_matrix(self):
        self.assertEqual(200, self.ask("GET", "/health")[0])
        original = {**self.fixture["deployments"][0], "packages": [], "last_scan_day": None}
        self.assertEqual({"deployment": original}, self.get("/deployments/D.z", "A"))
        self.assertEqual(
            {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0, "risk": 0},
            self.get("/summary"),
        )
        for role in (None, "A", "feed", "scanner"):
            with self.subTest(role=role):
                expected = (401, "unauthenticated") if role is None else (403, "forbidden")
                self.error(self.ask("GET", "/summary", role), *expected)
        self.roles["unknown"] = fresh()
        self.error(self.ask("GET", "/summary", "unknown"), 401, "unauthenticated")
        for path, role, body in (
            ("/releases", "scanner", release()),
            ("/advisories", "ops", advisory("r")),
            ("/advisories/r/exploited", "scanner", {"day": 0}),
            ("/deployments/D.z/scans", "feed", scan([])),
            ("/deployments/D.z/changes", "A", {"day": 0, "criticality": 2}),
            ("/plans", "feed", {"day": 0, "slots": 0}),
            ("/tokens", "scanner", {"role": "feed", "token": fresh(), "day": 0}),
        ):
            with self.subTest(path=path):
                self.denied(path, role, body, 403, "forbidden")
        self.error(self.ask("GET", "/deployments/D:a", "A"), 404, "not_found")
        self.error(self.ask("GET", "/deployments/missing", "ops"), 404, "not_found")
        self.error(self.ask("GET", "/advisories/missing", "A"), 403, "forbidden")
        self.error(self.ask("GET", "/advisories/missing", "ops"), 404, "not_found")
        self.error(self.ask("GET", "/exposures?deployment_id=D%3Aa", "A"), 404, "not_found")
        self.post("/advisories", "feed", advisory("known"), 201)
        matrix = (
            ("GET", "/advisories/known", {"ops"}),
            ("GET", "/deployments/D.z", {"ops", "A", "B"}),
            ("GET", "/exposures", {"ops", "A", "B"}),
            ("GET", "/summary", {"ops"}),
            ("POST", "/releases", {"feed"}),
            ("POST", "/advisories", {"feed"}),
            ("POST", "/advisories/known/exploited", {"feed"}),
            ("POST", "/deployments/D.z/scans", {"scanner"}),
            ("POST", "/deployments/D.z/changes", {"ops"}),
            ("POST", "/plans", {"ops"}),
            ("POST", "/tokens", {"ops"}),
        )
        for method, path, allowed in matrix:
            for role in (None, "unknown", "ops", "feed", "scanner", "A", "B"):
                if role in allowed:
                    continue
                expected = (401, "unauthenticated") if role in (None, "unknown") else (403, "forbidden")
                with self.subTest(method=method, path=path, role=role):
                    self.error(self.ask(method, path, role), *expected)

    def test_02_exposure_lifecycle_and_risk_recomputation(self):
        self.seed()
        expected = {}
        for severity, delay in ((0, 180), (39, 180), (40, 90), (69, 90),
                                (70, 30), (89, 30), (90, 7), (100, 7)):
            name = f"s{severity:03d}"
            body = advisory(name, severity=severity, day=2)
            record = {k: v for k, v in body.items() if k != "day"}
            record.update(published_day=2, exploited_day=None)
            response = self.post("/advisories", "feed", body, 201)
            self.assertEqual({"advisory": record}, response)
            self.assertEqual(response, self.get(f"/advisories/{name}"))
            expected[name] = (severity, 2 + delay)
        self.post("/advisories/s090/exploited", "feed", {"day": 9})
        self.post("/deployments/D.z/changes", "ops", {"day": 9, "criticality": 4})

        def compare(day, version):
            rows = self.exposures()
            self.assertEqual(list(expected), [row["advisory_id"] for row in rows])
            risk = sum(
                4 * severity * (10 if name == "s090" else 1) * (5 if day > due else 1)
                for name, (severity, due) in expected.items()
            )
            for row, (name, (_, due)) in zip(rows, expected.items(), strict=True):
                self.assertIs(row["exploited"], name == "s090")
                self.assertIs(row["overdue"], day > due)
                self.assertEqual({
                    "deployment_id": "D.z", "advisory_id": name, "package": "example",
                    "version": version, "opened_day": 2, "fix_by": due,
                    "exploited": name == "s090", "overdue": day > due,
                }, row)
            self.assertEqual({
                "day": day, "open_exposures": len(expected),
                "overdue": sum(day > due for _, due in expected.values()),
                "exploited_open": 1, "risk": risk,
            }, self.get("/summary"))

        compare(9, "1.9.0")
        self.post("/releases", "feed", release(version="1.9.1", day=10), 201)
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.9.1")], 10))
        compare(10, "1.9.1")
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.10.0")], 10))
        self.assertEqual([], self.exposures())
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.9.0")], 11))
        self.assertEqual([11] * len(expected), [row["opened_day"] for row in self.exposures()])
        self.assertEqual(18, self.exposures()[6]["fix_by"])
        self.post("/deployments/D.z/scans", "scanner", scan([], 12))
        self.assertEqual([], self.exposures())
        self.assertEqual([], self.state()["packages"])

    def test_03_ranges_future_advisories_and_plan_legality(self):
        self.post("/advisories", "feed", advisory("gap", ranges=[
            ranged(None, "1.10.0"), ranged("2.0.0", None)
        ]), 201)
        self.post("/advisories", "feed", advisory("unbounded", ranges=[ranged()]), 201)
        self.post("/advisories", "feed", advisory("unreleased", package="later"), 201)
        self.seed()
        before = self.state()
        self.post("/deployments/D:a/scans", "scanner", scan([("example", "1.9.0")]))
        self.assertEqual(4, self.get("/summary")["open_exposures"])
        plan = self.post("/plans", "ops", {"day": 0, "slots": 10}, 201)["plan"]
        self.assertEqual(0, plan["day"])
        self.assertEqual(10, plan["slots"])
        self.assertEqual(1, len(plan["upgrades"]))
        self.assertEqual("D.z", plan["upgrades"][0]["deployment_id"])
        self.assertEqual("example", plan["upgrades"][0]["package"])
        self.assertIn(plan["upgrades"][0]["version"], ("1.10.0", "2.0.0"))
        self.assertEqual(before, self.state())
        self.denied("/plans", "ops", {"day": 0, "slots": 1}, 409, "already_planned")
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.10.0")], 0))
        self.assertEqual(["unbounded"], [a["advisory_id"] for a in self.exposures(deployment_id="D.z")])
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "2.0.0")], 1))
        self.assertEqual(1, self.exposures(deployment_id="D.z")[0]["opened_day"])
        self.assertEqual([], self.post("/plans", "ops", {"day": 1, "slots": 0}, 201)["plan"]["upgrades"])
        self.post("/deployments/D:a/changes", "ops", {"day": 2, "windows": [2]})
        plan = self.post("/plans", "ops", {"day": 2, "slots": 3}, 201)["plan"]
        self.assertEqual(1, len(plan["upgrades"]))
        self.assertEqual("D:a", plan["upgrades"][0]["deployment_id"])
        self.assertEqual("example", plan["upgrades"][0]["package"])
        self.assertIn(plan["upgrades"][0]["version"], ("1.10.0", "2.0.0"))

    def test_04_precedence_and_refusals(self):
        day = 10
        path = "/deployments/D.z/scans"
        gone = "/deployments/missing/scans"
        self.post("/releases", "feed", release(day=day), 201)
        valid = scan([("example", "1.9.0")], day)
        key = fresh()
        answer = self.post(path, "scanner", valid, key=key)
        invalid = {**valid, "unknown": 1}
        self.denied(gone, None, invalid, 401, "unauthenticated", key=key)
        self.denied(gone, "feed", invalid, 403, "forbidden", key=key)
        self.denied(gone, "scanner", invalid, 404, "not_found", key=key)
        self.denied(path, "scanner", invalid, 422, "validation_failed", key=key)
        self.denied(path, "scanner", {"day": 0, "packages": []}, 409,
                    "idempotency_key_reuse", key=key)
        self.denied(path, "scanner", scan([("unreleased", "1.9.0")], 0), 409, "stale_time")
        self.denied(path, "scanner", scan([("example", "1.9.7")], day + 100), 409, "unknown_release")
        self.assertEqual(day, self.get("/summary")["day"])
        self.denied("/releases", "feed", release(day=0), 409, "stale_time")
        self.denied("/releases", "feed", release(day=day), 409, "already_released")
        self.denied("/tokens", "ops", {"team_id": "missing", "token": fresh(), "day": 0},
                    409, "stale_time")
        self.denied("/tokens", "ops", {"team_id": "missing", "token": fresh(), "day": day},
                    404, "not_found")
        refusal = fresh()
        wanted = scan([("later", "1.0.0")], day)
        refused = self.ask("POST", path, "scanner", wanted, key=refusal)
        self.error(refused, 409, "unknown_release")
        self.post("/releases", "feed", release("later", "1.0.0", day + 1), 201)
        self.assertEqual(refused, self.ask("POST", path, "scanner", wanted, key=refusal))
        self.assertEqual(answer, self.post(path, "scanner", dict(reversed(list(valid.items()))), key=key))
        self.assertEqual(day, self.state()["last_scan_day"])

    def test_09_first_path_refusal_replays_when_path_appears(self):
        path = "/advisories/future/exploited"
        key, body = fresh(), {"day": 0}
        first = self.ask("POST", path, "feed", body, key=key)
        self.error(first, 404, "not_found")
        self.post("/advisories", "feed", advisory("future", day=1), 201)
        self.assertEqual(first, self.ask("POST", path, "feed", body, key=key))
        self.assertIsNone(self.get("/advisories/future")["advisory"]["exploited_day"])

    def test_05_rotation_scoping_and_repeat_on_other_path(self):
        same_key = fresh()
        release_body = release()
        first = self.ask("POST", "/releases", "feed", release_body, key=same_key)
        self.decoded(first, 201)
        self.post("/deployments/D.z/scans", "scanner", scan([("example", "1.9.0")]), key=same_key)
        self.denied("/advisories", "feed", advisory("a"), 409, "idempotency_key_reuse", key=same_key)
        self.post("/advisories", "feed", advisory("a"), 201)
        self.denied("/advisories", "feed", advisory("a"), 409, "already_exists")
        self.post("/advisories/a/exploited", "feed", {"day": 1})
        self.denied("/advisories/a/exploited", "feed", {"day": 1}, 409, "already_exploited")
        for target in ("feed", "scanner", "A"):
            old = self.roles[target]
            replacement = fresh()
            selection = {"team_id": target} if target == "A" else {"role": target}
            rotation = {**selection, "day": 2, "token": replacement}
            answer = self.post("/tokens", "ops", rotation)
            self.assertEqual({"token": {**selection, "day": 2}}, answer)
            self.denied("/tokens", "ops", {**rotation, "token": old}, 409, "token_taken")
            self.denied("/tokens", "ops", rotation, 409, "token_taken")
            self.roles[f"old_{target}"] = old
            self.roles[target] = replacement
        self.error(self.ask("GET", "/deployments/D.z", "old_A"), 401, "unauthenticated")
        self.assertEqual(self.state(), self.get("/deployments/D.z", "A")["deployment"])
        self.error(self.ask("POST", "/releases", "old_feed", release_body, key=same_key),
                   401, "unauthenticated")
        self.assertEqual(first, self.ask("POST", "/releases", "feed", release_body, key=same_key))
        self.error(self.ask("POST", "/deployments/D.z/scans", "old_scanner",
                            scan([], 2), key=fresh()), 401, "unauthenticated")
        self.post("/deployments/D.z/scans", "scanner", scan([], 2))

    def test_06_paging_filter_and_order(self):
        self.seed()
        for name in ("d-1", "D:a"):
            self.post(f"/deployments/{name}/scans", "scanner", scan([("example", "1.9.0")]))
        ids = [*[f"e{n:03d}" for n in range(172)], "A:B", "a.B"]
        for name in ids:
            self.post("/advisories", "feed", advisory(name), 201)
        expected = [(dep, adv) for dep in ("D.z", "D:a", "d-1") for adv in sorted(ids)]

        def pairs(rows):
            return [(row["deployment_id"], row["advisory_id"]) for row in rows]

        for limit in (1, 500):
            response = self.get("/exposures", limit=limit)
            self.assertEqual(expected[:limit], pairs(response["exposures"]))
            self.assertIs(response["has_more"], True)
        self.assertEqual(expected[:100], pairs(self.exposures()))
        actual, after = [], "D.z/0"
        while True:
            page = self.get("/exposures", limit=97, after=after)
            actual.extend(pairs(page["exposures"]))
            if not page["has_more"]:
                break
            self.assertTrue(page["exposures"])
            self.assertLess(len(actual), len(expected))
            after = "/".join(actual[-1])
        self.assertEqual(expected, actual)
        self.assertEqual({"exposures": [], "has_more": False},
                         self.get("/exposures", after="z/End", limit=500))
        before_last = "/".join(expected[-2])
        tail = self.get("/exposures", after=before_last, limit=1)
        self.assertEqual(expected[-1:], pairs(tail["exposures"]))
        self.assertIs(tail["has_more"], False)
        own = [pair for pair in expected if pair[0] != "D:a"]
        self.assertEqual(own, pairs(self.exposures("A", limit=500)))
        filtered = [pair for pair in expected if pair[0] == "D:a"]
        self.assertEqual(filtered, pairs(self.exposures("B", limit=500, deployment_id="D:a")))
        self.error(self.ask("GET", "/exposures?deployment_id=missing&limit=bad", "ops"),
                   404, "not_found")
        for params in ({"limit": 0}, {"limit": 501}, {"limit": "x"}, {"after": ""},
                       {"after": "D.z"}, {"after": "D.z/A/B"}, {"after": "D.z/adv\n"}):
            with self.subTest(params=params):
                self.error(self.ask("GET", "/exposures?" + urlencode(params), "ops"),
                           422, "validation_failed")

    def test_07_large_day_and_legal_unusual_values(self):
        team_id, deployment_id = ":" * 64, "." * 64
        package = "0" + "-" * 63
        self.reset(self.reset_body([deployment(deployment_id, team_id, 1, [5, 0])], (team_id,)))
        max_version = "999999999.999999999.999999999"
        day = 10**40
        self.post("/releases", "feed", release(package, "0.0.0", day), 201, key="x" * 200)
        self.post("/releases", "feed", release(package, max_version, day), 201, key="x")
        name = "a-_:." * 12
        self.post("/advisories", "feed", advisory(name, package=package, severity=0,
                                                  likelihood=1000, day=day, ranges=[
                                                      ranged("0.0.0", max_version),
                                                      *[ranged("0.0.0", "0.0.1")] * 9,
                                                  ]), 201)
        self.post(f"/deployments/{deployment_id}/scans", "scanner", scan([(package, "0.0.0")], day))
        rows = self.exposures(team_id, deployment_id=deployment_id)
        self.assertEqual(day + 180, rows[0]["fix_by"])
        self.assertEqual(day, self.get("/summary")["day"])
        self.assertEqual(0, self.get("/summary")["risk"])
        plan_day = day + (-day % 7)
        plan = self.post("/plans", "ops", {"day": plan_day, "slots": 1000}, 201)["plan"]
        self.assertEqual([{"deployment_id": deployment_id, "package": package,
                           "version": max_version}], plan["upgrades"])

    def test_08_scan_sort_replace_and_short_loss(self):
        for package in ("a-foo", "2foo"):
            self.post("/releases", "feed", release(package, "1.0.0"), 201)
        self.post("/releases", "feed", release("2foo", "2.0.0"), 201)
        for package, severity, name in (("a-foo", 40, "permanent"), ("2foo", 100, "fixed")):
            bounds = [ranged("1.0.0", "2.0.0" if name == "fixed" else None)]
            self.post("/advisories", "feed", advisory(name, package=package, severity=severity,
                                                      ranges=bounds), 201)
        original = [("a-foo", "1.0.0"), ("2foo", "1.0.0")]
        report = self.post("/deployments/D.z/scans", "scanner", scan(original))
        self.assertEqual(scan(list(reversed(original)))["packages"], report["deployment"]["packages"])
        self.denied("/deployments/D.z/scans", "scanner",
                    scan([("2foo", "1.0.0"), ("2foo", "2.0.0")]), 422, "validation_failed")
        loss = 0
        for day, expected in enumerate((420, 120, 1200)):
            slots = 1 if day == 1 else 0
            if day == 2:
                self.post("/advisories/permanent/exploited", "feed", {"day": day})
            plan = self.post("/plans", "ops", {"day": day, "slots": slots}, 201)["plan"]
            if day == 1:
                self.assertEqual([
                    {"deployment_id": "D.z", "package": "2foo", "version": "2.0.0"},
                ], plan["upgrades"])
                self.post("/deployments/D.z/scans", "scanner",
                          scan([("a-foo", "1.0.0"), ("2foo", "2.0.0")], day))
            self.assertEqual(expected, self.get("/summary")["risk"])
            loss += self.get("/summary")["risk"]
        self.assertEqual(1740, loss)
        remaining = self.post("/deployments/D.z/scans", "scanner", scan([("2foo", "2.0.0")], 2))
        self.assertEqual(scan([("2foo", "2.0.0")])["packages"], remaining["deployment"]["packages"])
        self.assertEqual(0, self.get("/summary")["exploited_open"])


def variants(record, required, choices):
    yield "unexpected member", {**record, "unrecognized": True}
    for field in required:
        yield f"missing {field}", {k: v for k, v in record.items() if k != field}
    for field, values in choices.items():
        for index, value in enumerate(values):
            yield f"invalid {field} case {index + 1}", {**record, field: value}


class FailureBattery(StageCase):
    def test_01_body_and_member_validation(self):
        self.seed()
        self.post("/advisories", "feed", advisory("existing"), 201)
        initial = self.get("/summary")
        bad_days = [None, False, -1, "0", 0.0, [], {}]
        bad_ids = [None, 7, "", "a" * 65, "a/p", "A\n", "é"]
        bad_names = [None, 7, "", "a" * 65, "-foo", "Foo", "foo_bar", "a\n", "é"]
        bad_versions = [
            None, 7, "", "1.0", "1.0.0.0", "01.0.0", "0.00.0", "0.0.00",
            "1000000000.0.0", "0.1000000000.0", "0.0.1000000000",
            "-1.0.0", "0.1.0\n", " 1.0.0", "١.0.0",
        ]
        bad_text = [None, 7, "", []]
        bad_windows = [None, 0, [], [0, 0], [-1], [7], [False], ["0"], [0.0]]
        bad_criticality = [None, False, 0, 6, "1", 1.0]
        bounds = [ranged(fixed="1.10.0")]
        invalid_ranges = [
            None, {}, [], bounds * 11, [None], [[]],
            [{"introduced": None}], [{"fixed": None}],
            [{**ranged(), "extra": 0}],
            [ranged("1.0.0", "1.0.0")], [ranged("2.0.0", "1.0.0")],
            *[[ranged(introduced=v)] for v in bad_versions[1:]],
            *[[ranged(fixed=v)] for v in bad_versions[1:]],
        ]
        pkg = {"package": "example", "version": "1.9.0"}
        invalid_packages = [
            None, {}, "example", [None], [1], [[]],
            [{"package": "example"}], [{"version": "1.9.0"}],
            [{**pkg, "extra": 0}], [pkg, pkg],
            *[[{**pkg, "package": value}] for value in bad_names],
            *[[{**pkg, "version": value}] for value in bad_versions],
        ]
        cases = (
            ("/releases", "feed", release(version="3.0.0"), ("package", "version", "day"),
             {"package": bad_names, "version": bad_versions, "day": bad_days}),
            ("/advisories", "feed", advisory("new"), tuple(advisory("new")),
             {"advisory_id": bad_ids, "package": bad_names, "day": bad_days,
              "ranges": invalid_ranges, "severity": [None, False, -1, 101, "90", 90.0],
              "likelihood": [None, True, -1, 1001, "0", 0.0]}),
            ("/advisories/existing/exploited", "feed", {"day": 0}, ("day",), {"day": bad_days}),
            ("/deployments/D.z/scans", "scanner", scan([("example", "1.9.0")]),
             ("day", "packages"), {"day": bad_days, "packages": invalid_packages}),
            ("/deployments/D.z/changes", "ops", {"day": 0, "criticality": 3, "windows": [0]},
             ("day",), {"day": bad_days, "criticality": bad_criticality, "windows": bad_windows}),
            ("/plans", "ops", {"day": 0, "slots": 1}, ("day", "slots"),
             {"day": bad_days, "slots": [None, False, -1, 1001, "1", 1.0]}),
            ("/tokens", "ops", {"day": 0, "team_id": "A", "token": fresh()},
             ("day", "team_id", "token"), {"day": bad_days, "team_id": bad_ids, "token": bad_text}),
            ("/tokens", "ops", {"day": 0, "role": "feed", "token": fresh()}, (),
             {"role": [None, 0, "", "Feed", "ops", "team", "feed\n"]}),
        )
        for path, role, body, required, choices in cases:
            for kind, mutant in variants(body, required, choices):
                with self.subTest(path=path, issue=kind):
                    self.denied(path, role, mutant, 422, "validation_failed")
            for index, raw in enumerate((b"", b"{", b"null", b"[]", b"true", b"0", b'"text"', b"\xff")):
                with self.subTest(path=path, malformed_case=index + 1):
                    self.error(self.ask("POST", path, role, key=fresh(), raw=raw),
                               422, "validation_failed")
            for index, key in enumerate((None, "", "k" * 201)):
                with self.subTest(path=path, invalid_key_case=index + 1):
                    self.error(self.ask("POST", path, role, body, key=key),
                               422, "validation_failed")
        self.denied("/tokens", "ops", {"day": 0, "role": "feed", "team_id": "A", "token": fresh()},
                    422, "validation_failed")
        self.denied("/deployments/D.z/changes", "ops", {"day": 0}, 422, "validation_failed")
        self.assertEqual(initial, self.get("/summary"))

    def test_02_reset_validation_and_atomicity(self):
        self.seed()
        initial = self.state()
        fixture = self.fixture
        first_team, second_team = fixture["teams"]
        dep = fixture["deployments"][0]
        bad_ids = [None, 0, "", "x" * 65, "Team\n", "team/"]
        invalid_teams = [None, {}, [None], [[]], [first_team, first_team],
                         [first_team, {**second_team, "token": first_team["token"]}]]
        invalid_teams += [[row, second_team] for _, row in variants(
            first_team, ("team_id", "token"),
            {"team_id": bad_ids, "token": [None, 0, "", fixture["ops_token"]]},
        )]
        invalid_deployments = [None, {}, [None], [[]], [dep, dep]]
        invalid_deployments += [[row] for _, row in variants(
            dep, ("deployment_id", "team_id", "criticality", "windows"), {
                "deployment_id": bad_ids, "team_id": [*bad_ids, "missing"],
                "criticality": [None, -1, 0, 6, False, "1", 1.0],
                "windows": [None, 0, [], [0, 0], [7], [-1], [False], ["1"], [1.0], [{}]],
            },
        )]
        choices = {"teams": invalid_teams, "deployments": invalid_deployments}
        for name in ("feed", "scanner", "ops"):
            duplicate = "scanner" if name == "feed" else "feed"
            choices[f"{name}_token"] = [None, "", 0, [], fixture[f"{duplicate}_token"]]
        for kind, mutant in variants(fixture, tuple(fixture), choices):
            with self.subTest(issue=kind):
                self.error(self.ask("POST", "/_test/reset", body=mutant), 422, "validation_failed")
                self.assertEqual(initial, self.state())

    def test_03_save_restore_and_restart(self):
        self.seed()
        self.post("/advisories", "feed", advisory("persist", day=2), 201)
        self.post("/advisories/persist/exploited", "feed", {"day": 3})
        self.post("/deployments/D.z/changes", "ops", {"day": 4, "criticality": 5})
        plan = {"day": 4, "slots": 1}
        plan_key = fresh()
        plan_answer = self.ask("POST", "/plans", "ops", plan, key=plan_key)
        self.decoded(plan_answer, 201)
        refusal_key = fresh()
        refusal = scan([("later", "1.0.0")], 4)
        refused = self.ask("POST", "/deployments/D.z/scans", "scanner", refusal, key=refusal_key)
        self.error(refused, 409, "unknown_release")
        old_feed = self.roles["feed"]
        self.roles["feed"] = fresh()
        self.post("/tokens", "ops", {"role": "feed", "token": self.roles["feed"], "day": 4})
        self.post("/releases", "feed", release("later", "1.0.0", 8), 201)
        original = {
            path: self.get(path) for path in (
                "/summary", "/deployments/D.z", "/exposures", "/advisories/persist"
            )
        }
        exported = self.get("/_test/export")

        def verify():
            for path, value in original.items():
                self.assertEqual(value, self.get(path))
            self.assertEqual(plan_answer, self.ask("POST", "/plans", "ops", plan, key=plan_key))
            self.assertEqual(refused, self.ask("POST", "/deployments/D.z/scans", "scanner",
                                              refusal, key=refusal_key))
            self.denied("/tokens", "ops", {"role": "feed", "token": old_feed, "day": 8},
                        409, "token_taken")
            self.denied("/plans", "ops", plan, 409, "stale_time")

        for item in ({}, {"bogus": 1}, self.fixture, [], 0):
            self.error(self.ask("POST", "/_test/import", body=item), 422, "validation_failed")
            self.assertEqual(original["/summary"], self.get("/summary"))
        if isinstance(exported, dict) and exported:
            for name in exported:
                altered = copy.copy(exported)
                del altered[name]
                with self.subTest(export_member_position=list(exported).index(name)):
                    self.error(self.ask("POST", "/_test/import", body=altered), 422, "validation_failed")
                    self.assertEqual(original["/summary"], self.get("/summary"))
        if OPTIONS.container:
            self.hard_restart()
            verify()
        self.reset(self.fixture)
        self.assertEqual(0, self.get("/summary")["open_exposures"])
        if OPTIONS.import_url:
            original_service = self.service
            self.service = Service(OPTIONS.import_url)
            self.addCleanup(setattr, self, "service", original_service)
            self.decoded(self.ask("POST", "/_test/import", body=exported), 204)
            verify()
            same_key = fresh()
            body = scan([], 9)
            imported_response = self.ask("POST", "/deployments/D.z/scans", "scanner", body, key=same_key)
            self.decoded(imported_response, 200)
            imported_summary = self.get("/summary")
            self.service = original_service
            self.decoded(self.ask("POST", "/_test/import", body=exported), 204)
            self.assertEqual(imported_response, self.ask("POST", "/deployments/D.z/scans", "scanner",
                                                        body, key=same_key))
            self.assertEqual(imported_summary, self.get("/summary"))
        self.decoded(self.ask("POST", "/_test/import", body=exported), 204)
        verify()
        if OPTIONS.container:
            self.hard_restart()
            verify()

    def hard_restart(self):
        reply = subprocess.run(
            ["docker", "kill", "--signal", "KILL", OPTIONS.container],
            capture_output=True, check=False,
        )
        self.assertEqual(0, reply.returncode, "docker kill failed")
        started = time.monotonic()
        reply = subprocess.run(["docker", "start", OPTIONS.container], capture_output=True, check=False)
        self.assertEqual(0, reply.returncode, "docker start failed")
        elapsed = ready(self.service, started)
        print(f"Hard restart first healthy response: {elapsed:.6f}s", flush=True)

    def test_04_capacity_and_simultaneous_conflicts(self):
        at_capacity = OPTIONS.group == "full"
        fleet = 300 if at_capacity else 12
        teams = tuple(f"t{n:02d}" for n in range(20 if at_capacity else 3))
        packages = 100 if at_capacity else 10
        versions = 30 if at_capacity else 2
        advisories = 600 if at_capacity else 30
        exposed_packages = 5 if at_capacity else packages
        full_fixture = self.reset_body([
            deployment(f"rack-{n:03d}", teams[n % len(teams)], 3)
            for n in range(fleet)
        ], teams)
        self.reset(full_fixture)
        for package in range(packages):
            for version in range(versions):
                self.post("/releases", "feed", release(f"p{package:03d}", f"0.0.{version}"), 201)
        for number in range(advisories):
            self.post("/advisories", "feed", advisory(
                f"alert-{number:03d}", package=f"p{number % exposed_packages:03d}",
                ranges=[ranged(fixed="0.0.1")],
            ), 201)
        installed = 30 if at_capacity else 5
        for number in range(fleet):
            if at_capacity:
                indices = list(range(exposed_packages))
                spread = packages - exposed_packages
                indices.extend(exposed_packages + (number + shift) % spread
                               for shift in range(installed - exposed_packages))
            else:
                indices = [(number + shift) % packages for shift in range(installed)]
            record = [(f"p{index:03d}", "0.0.0") for index in indices]
            self.post(f"/deployments/rack-{number:03d}/scans", "scanner", scan(record))
        expected_exposures = fleet * advisories if at_capacity else fleet * installed * (advisories // packages)
        self.assertEqual(expected_exposures, self.get("/summary")["open_exposures"])
        day = 179 if at_capacity else 1
        if at_capacity:
            for earlier in range(day - 1):
                self.post("/plans", "ops", {"day": earlier, "slots": 0}, 201)
            capacity_plan = self.post("/plans", "ops", {"day": day - 1, "slots": 1000}, 201)
            upgrades = capacity_plan["plan"]["upgrades"]
            self.assertEqual(1000, len(upgrades))
            self.assertEqual(1000, len({(item["deployment_id"], item["package"]) for item in upgrades}))

        repeated = fresh()
        callers = [(repeated, 2)] * 20 + [(repeated, 3)] * 15
        callers += [(fresh(), 4) for _ in range(15)]
        gate = threading.Barrier(len(callers))

        def race(args):
            key, slots = args
            gate.wait(timeout=5)
            return self.ask("POST", "/plans", "ops", {"day": day, "slots": slots}, key=key)

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(callers)) as executor:
            replies = list(executor.map(race, callers))
        winners = set()
        shared_codes = set()
        answers = {}
        for index, ((key, slots), reply) in enumerate(zip(callers, replies, strict=True)):
            with self.subTest(request_number=index):
                slot_pair = key, slots
                if slot_pair not in answers:
                    answers[slot_pair] = reply
                self.assertEqual(answers[slot_pair], reply)
                if reply[0] == 201:
                    winners.add(slot_pair)
                    plan = self.decoded(reply, 201)["plan"]
                    self.assertEqual((day, slots, slots),
                                     (plan["day"], plan["slots"], len(plan["upgrades"])))
                else:
                    data = self.decoded(reply, 409)
                    code = data["error"]["code"]
                    self.assertIn(code, ("already_planned", "idempotency_key_reuse"))
                    if key != repeated:
                        self.assertEqual("already_planned", code)
                    else:
                        shared_codes.add(code)
        self.assertEqual(1, len(winners))
        self.assertIn("idempotency_key_reuse", shared_codes)
        self.assertEqual(expected_exposures, self.get("/summary")["open_exposures"])
        self.assertEqual(day, self.get("/summary")["day"])
        self.denied("/plans", "ops", {"day": day, "slots": 0}, 409, "already_planned")
        if at_capacity:
            self.assertEqual(500, len(self.exposures(limit=500)))
            public_summary = self.get("/summary")
            exported = self.get("/_test/export")
            self.reset(full_fixture)
            self.assertEqual(0, self.get("/summary")["open_exposures"])
            self.decoded(self.ask("POST", "/_test/import", body=exported), 204)
            if OPTIONS.container:
                self.hard_restart()
            self.assertEqual(public_summary, self.get("/summary"))
            for (key, slots), answer in answers.items():
                self.assertEqual(answer, self.ask("POST", "/plans", "ops",
                                                 {"day": day, "slots": slots}, key=key))

    def test_05_baseline_policy(self):
        if not OPTIONS.baseline:
            self.skipTest("requires service with the baseline policy selected")
        self.reset(self.reset_body([deployment(name) for name in ("a", "b", "c")]))
        for package in ("alpha", "beta"):
            for version in ("0.2.0", "0.10.0", "2.0.0"):
                self.post("/releases", "feed", release(package, version), 201)
        for name in ("a", "b", "c"):
            self.post(f"/deployments/{name}/scans", "scanner", scan([
                ("beta", "0.2.0"), ("alpha", "0.2.0")
            ]))
        for name, package, fixed in (("y", "beta", "2.0.0"), ("A", "alpha", "0.10.0"),
                                      ("X", "alpha", "2.0.0")):
            self.post("/advisories", "feed", advisory(name, package=package,
                                                       ranges=[ranged(fixed=fixed)]), 201)
        plan = self.post("/plans", "ops", {"day": 0, "slots": 3}, 201)["plan"]
        self.assertEqual([
            {"deployment_id": "a", "package": "alpha", "version": "0.10.0"},
            {"deployment_id": "a", "package": "beta", "version": "2.0.0"},
            {"deployment_id": "b", "package": "alpha", "version": "0.10.0"},
        ], plan["upgrades"])


def ready(service, started=None):
    if started is None:
        started = time.monotonic()
    while time.monotonic() - started < 30:
        try:
            if service.request("GET", "/health")[0] == 200:
                return time.monotonic() - started
        except (AssertionError, http.client.HTTPException):
            pass
        time.sleep(0.05)
    raise AssertionError("first healthy response exceeded 30s")


OPTIONS = None


def main():
    global OPTIONS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--group", choices=("contract", "smoke", "full"), default="contract")
    parser.add_argument("--container", help="expendable Docker container used for SIGKILL checks")
    parser.add_argument("--import-url", help="second expendable service for cross-instance import")
    parser.add_argument("--baseline", action="store_true", help="check the starting policy")
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST",
                        help="run one named test, may be specified multiple times")
    OPTIONS = parser.parse_args()
    ready(Service(OPTIONS.url))
    loader = unittest.TestLoader()
    if OPTIONS.select:
        suites = [loader.loadTestsFromName(name, module=__import__(__name__))
                  for name in OPTIONS.select]
        suite = unittest.TestSuite(suites)
    else:
        suite = loader.loadTestsFromTestCase(Contract)
        if OPTIONS.group != "contract":
            suite.addTests(loader.loadTestsFromTestCase(FailureBattery))
        elif OPTIONS.baseline:
            suite.addTest(FailureBattery("test_05_baseline_policy"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("Slowest response by route (seconds):")
    for route, seconds in sorted(Service.timings.items()):
        print(f"  {route} {seconds:.6f}")
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
