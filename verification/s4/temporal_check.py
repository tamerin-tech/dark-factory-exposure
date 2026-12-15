"""Stage 4 acceptance tests against disposable HTTP services."""

from __future__ import annotations

import argparse
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s3"))
from history_check import PlainProjection, STAGE3_TESTS, Stage2Projection, Stage3, Stage3Capacity, requirement
from api_check import OPTIONAL_IN_SMOKE, PROTOCOL_TESTS, Stage2, versioned
from acceptance import HEAVY_TESTS, Stage1, docker_restart
from http_check import Http, advisory, deployment, fleet, release
from replay_wire import post_wire

from temporal_oracle import HISTORY, PACKAGE, snapshot


STAGE4_TESTS = (
    "test_advisory_amendments_and_withdrawals", "test_late_exploit_flag",
    "test_late_scans_and_known_cutoffs", "test_temporal_oracle",
    "test_risk_acceptance_validation_and_retry", "test_risk_acceptance_intervals",
    "test_interrupted_upgrade", "test_stage3_import_floors",
)


def earlier_value(value):
    if isinstance(value, list):
        return [earlier_value(row) for row in value]
    if isinstance(value, dict):
        omitted = {"accepted_until", "amended_day", "withdrawn_day"}
        return {key: earlier_value(item) for key, item in value.items() if key not in omitted}
    return value


class EarlierStageShape:
    def request(self, method, path, **kwargs):
        result = super().request(method, path, **kwargs)
        return result if path.startswith("/_test/") else replace(result, body=earlier_value(result.body))


class Stage3View(EarlierStageShape, Http):
    pass


class Stage2View(EarlierStageShape, Stage2Projection):
    pass


class Stage1View(EarlierStageShape, PlainProjection):
    pass


class Stage4Capacity(Stage3Capacity):
    def test_capacity_concurrency(self):
        super().test_capacity_concurrency()
        barrier = threading.Barrier(50)

        def view(index):
            barrier.wait(timeout=5)
            return self.history_api.get(f"/exposures?as_of={index}&known=90&limit=500", "o0")

        with ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(view, range(50)))
        for day, reply in enumerate(replies):
            body = self.check(reply, 200)
            self.assertTrue(body["has_more"])
            self.assertEqual(len(body["exposures"]), 500)
            for row in body["exposures"]:
                self.assertIsNone(row["accepted_until"])
                self.assertEqual(row["opened_day"], 0)
                self.assertIs(row["overdue"], day > 7)
        slowest = max(reply.seconds for reply in replies)
        print(f"capacity prior-knowledge reads 50 in flight, maximum response {slowest:.3f}s", flush=True)
        self.assertLessEqual(slowest, 0.5)
        self.race_late_scan()

    def race_late_scan(self):
        barrier = threading.Barrier(50)
        path = "/deployments/D000/scans"
        packages = ([], [versioned("plain", "0.0.0", "pkg-00")])

        def write(index):
            barrier.wait(timeout=5)
            return self.history_api.post(path, "s0", {"day": 177, "packages": packages[index % 2]},
                                         key="late-capacity")

        with ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(write, range(50)))
        winners = [index for index, result in enumerate(replies) if result.status == 200]
        self.assertEqual(len(winners), 25)
        body = replies[winners[0]].body
        winner = winners[0] % 2
        for index, reply in enumerate(replies):
            if index % 2 == winner:
                self.assertEqual(self.check(reply, 200), body)
            else:
                self.error(reply, 409, "idempotency_key_reuse")
        self.assertEqual(body["deployment"]["packages"], packages[winner])
        self.assertEqual(self.get("/deployments/D000?as_of=177")["deployment"]["last_scan_day"], 177)
        self.assertEqual(len(self.get("/deployments/D000?as_of=176")["deployment"]["packages"]), 30)
        self.assertEqual(self.get("/summary")["day"], 179)
        slowest = max(reply.seconds for reply in replies)
        print(f"capacity late-scan race 50 in flight, maximum response {slowest:.3f}s", flush=True)
        self.assertLessEqual(slowest, 0.5)


class Stage4(Stage3):
    def notify(self, ecosystem, name, *, fixed=None, introduced=None, day=0, severity=90, package=PACKAGE):
        body = {**advisory(name, package, day=day, severity=severity,
                           ranges=[{"introduced": introduced, "fixed": fixed}]), "ecosystem": ecosystem}
        expected = {key: value for key, value in body.items() if key != "day"}
        expected.update(published_day=day, exploited_day=None, amended_day=None, withdrawn_day=None)
        self.assertEqual(self.check(self.api.post("/advisories", "f0", body), 201),
                         {"advisory": expected})
        return expected

    def change_advisory(self, name, day, *, key=None, **changes):
        options = {} if key is None else {"key": key}
        return self.check(self.api.post(f"/advisories/{name}/amendments", "f0",
                                        {"day": day, **changes}, **options), 200)["advisory"]

    def accept_risk(self, deployment_id, advisory_id, day, until, actor="o0", key=None):
        body = {"deployment_id": deployment_id, "advisory_id": advisory_id, "day": day, "until": until}
        options = {} if key is None else {"key": key}
        response = self.check(self.api.post("/acceptances", actor, body, **options), 201)
        self.assertEqual(response, {"acceptance": {
            "deployment_id": deployment_id, "advisory_id": advisory_id, "from": day, "until": until,
        }})
        return response

    def readings(self, **filters):
        return self.get("/summary?" + urlencode(filters)) if filters else self.get("/summary")

    def test_advisory_amendments_and_withdrawals(self):
        for level in (1, 2, 3):
            self.publish("heron", str(level), package=PACKAGE)
        published = self.notify("heron", "A", fixed="2", severity=90)
        self.scan_rows("D:a", 1, [versioned("heron", "0!1.0", PACKAGE)])
        base = self.exposures()["exposures"][0]
        self.assertEqual((base["opened_day"], base["fix_by"]), (1, 8))
        path = "/advisories/A/amendments"
        for body in (
                None, {"day": 2}, {"day": 2, "severity": 30, "likelihood": 0},
                {"day": 2, "ranges": []}, {"day": 2, "severity": True},
                {"day": 2, "severity": 101}, {"day": 2, "severity": -1},
                {"day": 2, "ranges": [{"introduced": "2", "fixed": "0!2.0"}]},
                {"day": 2, "ranges": [{"introduced": None, "fixed": "2\n"}]},
                {"day": 2, "ranges": [{"introduced": None, "fixed": "2", "extra": 1}]}):
            self.error(self.api.post(path, "f0", body), 422, "validation_failed")
        self.error(self.api.post("/advisories/absent/amendments", "f0", raw=b"{"), 404, "not_found")
        self.error(self.api.post("/advisories/absent/amendments", "s0", raw=b"{"), 403, "forbidden")
        for key in (None, "", "k" * 201):
            self.error(self.api.post(path, "f0", {"day": 2, "severity": 70}, key=key),
                       422, "validation_failed")
        first = self.change_advisory("A", 2, key="keep", severity=70)
        self.assertEqual(first, {**published, "severity": 70, "amended_day": 2})
        self.assertEqual(self.exposures()["exposures"][0], {**base, "fix_by": 31})
        self.assertEqual(self.exposures(as_of=1)["exposures"], [base])
        self.scan_rows("D:a", 3, [versioned("heron", "2.0", PACKAGE)])
        self.assertEqual(self.exposures()["exposures"], [])
        widened = [{"introduced": None, "fixed": "0!3.0"}]
        self.change_advisory("A", 3, ranges=widened, severity=100)
        reopened = self.exposures()["exposures"][0]
        self.assertEqual((reopened["opened_day"], reopened["fix_by"], reopened["version"]), (3, 10, "2.0"))
        shrunk = [{"introduced": None, "fixed": "2"}]
        self.change_advisory("A", 4, ranges=shrunk)
        self.assertEqual(self.exposures(as_of=4)["exposures"], [])
        current = self.change_advisory("A", 4, ranges=widened)
        self.assertEqual(self.exposures(as_of=4)["exposures"],
                         [{**reopened, "opened_day": 4, "fix_by": 11}])
        self.error(self.api.post("/advisories/A/withdrawal", "f0", {"day": 5, "ranges": widened}),
                   422, "validation_failed")
        self.error(self.api.post("/advisories/A/withdrawal", "f0", {"day": 5}, key=None),
                   422, "validation_failed")
        withdrawn = self.check(self.api.post("/advisories/A/withdrawal", "f0", {"day": 5}, key="gone"), 200)
        self.assertEqual(withdrawn, {"advisory": {**current, "withdrawn_day": 5}})
        self.assertEqual(self.get("/advisories/A"), withdrawn)
        self.summary(5)
        self.assertEqual(len(self.exposures(as_of=4)["exposures"]), 1)
        for suffix, patch in (("withdrawal", {}), ("amendments", {"severity": 80}), ("exploited", {})):
            self.error(self.api.post(f"/advisories/A/{suffix}", "f0", {"day": 6, **patch}),
                       409, "withdrawn")
        self.error(self.api.post("/acceptances", "u0", {
            "day": 5, "until": 7, "deployment_id": "D:a", "advisory_id": "A",
        }), 409, "not_exposed")
        self.assertEqual(self.change_advisory("A", 2, key="keep", severity=70), first)
        self.assertEqual(self.check(self.api.post("/advisories/A/withdrawal", "f0",
                                                {"day": 5}, key="gone"), 200), withdrawn)
        self.summary(5)

    def test_late_exploit_flag(self):
        self.publish("plain", "1.0.0", package=PACKAGE)
        self.notify("plain", "A", day=2)
        self.scan_rows("D:a", 2, [versioned("plain", "1.0.0", PACKAGE)])
        self.publish("plain", "1.0.0", day=10, package="clock")
        path = "/advisories/A/exploited"
        for since in (None, -1, True, 2.0, "2", [], {}, 13):
            self.error(self.api.post(path, "f0", {"day": 12, "since": since}), 422, "validation_failed")
        refused = self.api.post(path, "f0", {"day": 12, "since": 1}, key="before")
        self.error(refused, 409, "before_publication")
        self.assertEqual(self.readings()["day"], 10)
        updated = self.check(self.api.post(path, "f0", {"day": 12, "since": 3}, key="flag"), 200)
        self.assertEqual(updated["advisory"]["exploited_day"], 3)
        self.assertEqual(self.get("/advisories/A"), updated)
        self.assertFalse(self.exposures(as_of=2)["exposures"][0]["exploited"])
        self.assertTrue(self.exposures(as_of=3)["exposures"][0]["exploited"])
        self.assertFalse(self.exposures(as_of=3, known=10)["exposures"][0]["exploited"])
        self.assertEqual(self.readings(as_of=3)["risk"], 1800)
        self.assertEqual(self.readings(as_of=3, known=11)["risk"], 180)
        self.assertEqual(self.readings(as_of=3, known=12)["risk"], 1800)
        repeated = self.api.post(path, "f0", {"day": 12, "since": 1}, key="before")
        self.assertEqual((repeated.status, repeated.body), (refused.status, refused.body))
        self.error(self.api.post(path, "f0", {"day": 13}), 409, "already_exploited")

    def test_late_scans_and_known_cutoffs(self):
        for version in ("1.0.0", "2.0.0"):
            self.publish("plain", version, package=PACKAGE)
        self.notify("plain", "A", fixed="2.0.0")
        open_row, fixed_row = [versioned("plain", version, PACKAGE) for version in ("1.0.0", "2.0.0")]
        self.scan_rows("D:a", 1, [open_row])
        self.scan_rows("D:a", 8, [fixed_row])
        self.plan(10, 0)
        path = "/deployments/D:a/scans"
        self.error(self.api.post("/releases", "f0", release(PACKAGE, "2.0.0", 11)), 409, "already_released")
        early_fix = {"day": 4, "packages": [fixed_row]}
        saved = self.check(self.api.post(path, "s0", early_fix, key="late"), 200)
        self.assertEqual(saved["deployment"]["last_scan_day"], 8)
        self.assertEqual(saved["deployment"]["packages"], [fixed_row])
        self.assertEqual(self.readings()["day"], 10)
        self.publish("plain", "1.0.0", day=13, package="clock")
        self.check(self.api.post(path, "s0", {"day": 5, "packages": [open_row]}), 200)
        for known in (10, 11, 12):
            self.assertEqual(self.exposures(as_of=5, known=known)["exposures"], [])
        opened = self.exposures(as_of=5, known=13)["exposures"]
        self.assertEqual((opened[0]["opened_day"], opened[0]["fix_by"]), (5, 12))
        self.check(self.api.post(path, "s0", {"day": 5, "packages": [fixed_row]}), 200)
        self.assertEqual(self.exposures(as_of=5, known=13)["exposures"], [])
        self.check(self.api.post(path, "s0", {"day": 5, "packages": [open_row]}), 200)
        self.assertEqual(self.exposures(as_of=6, known=13)["exposures"], opened)
        self.publish("plain", "2.0.0", day=20, package="clock")
        self.check(self.api.post(path, "s0", {"day": 6, "packages": [fixed_row]}), 200)
        self.error(self.api.post(path, "s0", {"day": 5, "packages": [fixed_row]}), 409, "stale_time")
        self.assertEqual(self.check(self.api.post(path, "s0", early_fix, key="late"), 200), saved)
        self.assertEqual(self.exposures(as_of=6, known=13)["exposures"], opened)
        self.assertEqual(self.exposures(as_of=6)["exposures"], [])
        self.assertEqual(self.past_deployment("D:a", 5)["packages"], [open_row])
        self.assertEqual(self.past_deployment("D:a", 5)["last_scan_day"], 5)
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["last_scan_day"], 8)
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["packages"], [fixed_row])
        self.summary(20)
        self.error(self.api.post("/advisories/A/amendments", "f0", {"day": 19, "severity": 25}),
                   409, "stale_time")
        for path in ("/summary", "/exposures"):
            for suffix in ("known=10", "as_of=8&known=7", "as_of=8&known=21", "as_of=8&known=8.0",
                           "as_of=8&known=-1", "as_of=8&known=", "as_of=8&known=8%0A",
                           "as_of=8&known=8&known=9"):
                self.error(self.api.get(f"{path}?{suffix}", "o0"), 422, "validation_failed")
        self.error(self.api.get("/exposures?deployment_id=D:a&as_of=25&known=1", "u1"),
                   404, "not_found")
        self.error(self.api.get("/summary?as_of=8&known=7", "u0"), 403, "forbidden")

    def test_temporal_oracle(self):
        self.reset(fleet([deployment("d1"), deployment("d2", "T.1")]))
        for version in ("1.0.0", "2.0.0", "3.0.0"):
            self.publish("plain", version, package=PACKAGE)
        for day, kind, fields in HISTORY:
            if kind == "scan":
                name, version = fields
                self.check(self.api.post(f"/deployments/{name}/scans", "s0", {
                    "day": day, "packages": [versioned("plain", f"{version}.0.0", PACKAGE)],
                }), 200)
            elif kind == "publish":
                name, severity, fixed = fields
                self.notify("plain", name, fixed=f"{fixed}.0.0", severity=severity, day=day)
            elif kind == "amend":
                name, severity, fixed = fields
                self.change_advisory(name, day, severity=severity,
                                     ranges=[{"introduced": None, "fixed": f"{fixed}.0.0"}])
            elif kind == "criticality":
                name, rating = fields
                self.check(self.api.post(f"/deployments/{name}/changes", "o0",
                                         {"day": day, "criticality": rating}), 200)
            elif kind == "accept":
                name, advisory_id, until = fields
                self.accept_risk(name, advisory_id, day, until, actor="u0")
            elif kind == "flag":
                name, since = fields
                self.check(self.api.post(f"/advisories/{name}/exploited", "f0",
                                         {"day": day, "since": since}), 200)
            elif kind == "withdraw":
                self.check(self.api.post(f"/advisories/{fields[0]}/withdrawal", "f0", {"day": day}), 200)
            else:
                self.publish("plain", "1.0.0", day=day, package="clock")
        for day in range(13):
            for known in (None, *range(day, 13)):
                with self.subTest(day=day, known=known):
                    filters = {"as_of": day}
                    if known is not None:
                        filters["known"] = known
                    expect = snapshot(HISTORY, as_of=day, known=known)
                    self.assertEqual(self.readings(**filters), expect.summary)
                    self.assertEqual(self.exposures(**filters),
                                     {"exposures": expect.exposures, "has_more": False})
        expected = snapshot(HISTORY, as_of=8, known=8).exposures
        own = [row for row in expected if row["deployment_id"] == "d1"]
        self.assertTrue(own)
        self.assertEqual(self.exposures("u0", deployment_id="d1", ecosystem="plain",
                                        limit=1, as_of=8, known=8),
                         {"exposures": own[:1], "has_more": len(own) > 1})
        self.assertEqual(self.exposures("u0", after="d1/" + own[0]["advisory_id"],
                                        as_of=8, known=8),
                         {"exposures": own[1:], "has_more": False})

    def test_risk_acceptance_validation_and_retry(self):
        self.publish("plain", "1.0.0", package=PACKAGE)
        self.notify("plain", "A")
        fields = {"deployment_id": "D:a", "advisory_id": "A", "day": 1, "until": 5}
        for body in (None, [], {}, False, {**fields, "from": 1}, {**fields, "until": 0},
                     {**fields, "until": True}, {**fields, "until": "5"},
                     {**fields, "advisory_id": "A\n"}, {**fields, "advisory_id": "a" * 65},
                     {**fields, "deployment_id": False}, {**fields, "day": -1}):
            self.error(self.api.post("/acceptances", "u0", body), 422, "validation_failed")
        for field in fields:
            self.error(self.api.post("/acceptances", "u0", {k: v for k, v in fields.items() if k != field}),
                       422, "validation_failed")
        for key in (None, "", "x" * 201):
            self.error(self.api.post("/acceptances", "u0", fields, key=key), 422, "validation_failed")
        self.error(self.api.post("/acceptances", None, raw=b"{"), 401, "unauthenticated")
        self.error(self.api.post("/acceptances", "f0", raw=b"{"), 403, "forbidden")
        self.error(self.api.post("/acceptances", "u0", {**fields, "deployment_id": "D.b"}),
                   404, "not_found")
        self.error(self.api.post("/acceptances", "o0", {**fields, "deployment_id": "missing"}),
                   404, "not_found")
        self.error(self.api.post("/acceptances", "o0", {**fields, "advisory_id": "missing"}),
                   409, "not_exposed")
        initial = self.api.post("/acceptances", "u0", fields, key="before")
        self.error(initial, 409, "not_exposed")
        self.scan_rows("D:a", 1, [versioned("plain", "1.0.0", PACKAGE)])
        again = self.api.post("/acceptances", "u0", fields, key="before")
        self.assertEqual((again.status, again.body), (initial.status, initial.body))
        accepted = self.accept_risk("D:a", "A", 1, 5, actor="u0", key="keep")
        self.check(self.api.post("/tokens", "o0", {"team_id": "T.0", "token": "u9", "day": 2}), 200)
        self.error(self.api.post("/acceptances", "u0", fields, key="keep"), 401, "unauthenticated")
        self.assertEqual(self.check(self.api.post("/acceptances", "u9", fields, key="keep"), 201), accepted)
        self.error(self.api.post("/acceptances", "u9", {**fields, "until": 6}, key="keep"),
                   409, "idempotency_key_reuse")
        self.error(self.api.post("/acceptances", "u9", fields), 409, "stale_time")

    def test_risk_acceptance_intervals(self):
        for package in ("pa", "pb"):
            for version in ("1.0.0", "2.0.0"):
                self.publish("plain", version, package=package)
            self.notify("plain", package, fixed="2.0.0", package=package)
        rows = [versioned("plain", "1.0.0", p) for p in ("pa", "pb")]
        self.scan_rows("D:a", 1, rows)
        self.accept_risk("D:a", "pa", 8, 12, actor="u0")
        self.accept_risk("D:a", "pa", 8, 10)
        self.check(self.api.post("/advisories/pa/exploited", "f0", {"day": 9, "since": 2}), 200)
        self.summary(9, count=2, overdue=1, exploited=1, risk=900)
        self.assertEqual(self.exposures(as_of=7)["exposures"][0]["accepted_until"], None)
        shown = self.exposures()["exposures"][0]
        self.assertEqual((shown["accepted_until"], shown["overdue"], shown["exploited"]), (12, False, True))
        upgrades = self.plan(9, 2)
        self.assertIn(("D:a", "pb", "2.0.0"),
                      {(row["deployment_id"], row["package"], row["version"]) for row in upgrades})
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["packages"], rows)
        self.scan_rows("D:a", 10, [versioned("plain", "2.0.0", "pa"), rows[1]])
        self.assertEqual([row["advisory_id"] for row in self.exposures()["exposures"]], ["pb"])
        self.scan_rows("D:a", 10, rows)
        reopened = self.exposures()["exposures"][0]
        self.assertEqual((reopened["opened_day"], reopened["accepted_until"]), (10, 12))
        self.publish("plain", "1.0.0", day=13, package="clock")
        self.assertEqual(self.exposures(as_of=12)["exposures"][0]["accepted_until"], 12)
        self.assertIsNone(self.exposures()["exposures"][0]["accepted_until"])
        self.summary(13, count=2, overdue=1, exploited=1, risk=2700)
        self.assert_upgrades(self.plan(13, 3),
                             [("D:a", "plain", package, "2.0.0") for package in ("pa", "pb")])
        self.accept_risk("D:a", "pb", 13, 13, actor="u0")
        self.summary(13, count=2, overdue=0, exploited=1, risk=1800)
        self.publish("plain", "2.0.0", day=14, package="clock")
        self.summary(14, count=2, overdue=1, exploited=1, risk=2700)

    def test_interrupted_upgrade(self):
        names = ("d1", "d2", "d3")
        self.reset(fleet([deployment(name) for name in names]))
        for version in ("1.0", "2.0"):
            self.publish("heron", version, package=PACKAGE)
        self.notify("heron", "A", fixed="2.0")
        old, new = [versioned("heron", version, PACKAGE) for version in ("0!1.0.0", "2.0")]
        for name in names:
            self.scan_rows(name, 0, [old])
        plan = self.plan(1, 2, key="running")
        self.assert_upgrades(plan, [(name, "heron", PACKAGE, "2.0") for name in names])
        for name in names:
            self.assertEqual(self.get(f"/deployments/{name}")["deployment"]["packages"], [old])
        self.scan_rows("d1", 1, [new])
        self.assertEqual([row["deployment_id"] for row in self.exposures()["exposures"]], ["d2", "d3"])
        next_plan = self.plan(2, 2)
        self.assert_upgrades(next_plan, [(name, "heron", PACKAGE, "2.0") for name in ("d2", "d3")])
        self.assertEqual(self.plan(1, 2, key="running"), plan)
        for name in ("d2", "d3"):
            self.assertEqual(self.get(f"/deployments/{name}")["deployment"]["last_scan_day"], 0)
        self.scan_rows("d2", 2, [new])
        self.assertEqual([row["deployment_id"] for row in self.exposures()["exposures"]], ["d3"])
        self.assertEqual([row["deployment_id"] for row in self.exposures(as_of=1)["exposures"]], ["d2", "d3"])

    def test_stage3_import_floors(self):
        previous = self.previous3
        self.check(previous.post("/_test/reset", body=fleet()), 204)
        old_packages = [versioned("heron", "1.0", name) for name in ("app", PACKAGE)]
        item = versioned("heron", "1.0", PACKAGE)
        commands = [
            ("/releases", "f0", "lib1", {**item, "day": 0}, 201),
            ("/releases", "f0", "app1", {**versioned("heron", "1.0", "app"), "day": 0,
                "requires": [requirement(PACKAGE)]}, 201),
            ("/releases", "f0", "lib2", {**item, "version": "2.0", "day": 0}, 201),
            ("/advisories", "f0", "advisory", {**advisory("A", PACKAGE, day=1,
                ranges=[{"introduced": None, "fixed": "2.0"}]), "ecosystem": "heron"}, 201),
            ("/deployments/D:a/scans", "s0", "scan", {"day": 2, "packages": old_packages}, 200),
            ("/deployments/D:a/changes", "o0", "change", {"day": 3, "criticality": 4}, 200),
            ("/advisories/A/exploited", "f0", "flag", {"day": 18}, 200),
            ("/tokens", "o0", "rotate", {"role": "feed", "token": "f1", "day": 20}, 200),
            ("/plans", "o0", "plan", {"day": 20, "slots": 2}, 201),
            ("/deployments/D:a/scans", "s0", "old-refusal", {"day": 19, "packages": old_packages}, 409),
            ("/releases", "f1", "bad-day", {**item, "version": "3.0", "day": 19}, 409),
        ]
        saved = [post_wire(previous, path, actor, key, body) for path, actor, key, body, _ in commands]
        self.assertEqual([reply[0] for reply in saved], [command[-1] for command in commands])
        transfer = self.check(previous.get("/_test/export"), 200)
        self.check(self.api.post("/_test/import", body=transfer), 204)

        def compare(api):
            for (path, actor, key, body, _), first in zip(commands, saved):
                replay = post_wire(api, path, "f1" if actor == "f0" else actor, key, body)
                self.assertTrue(replay == first, f"Stage 3 cached response changed for {key}")

        compare(self.api)
        advisory_info = self.get("/advisories/A")["advisory"]
        self.assertIsNone(advisory_info["amended_day"])
        self.assertIsNone(advisory_info["withdrawn_day"])
        original_history = self.exposures(as_of=2)["exposures"]
        self.assertEqual(len(original_history), 1)
        self.assertEqual(original_history[0]["via"], ["app"])
        self.assertIsNone(original_history[0]["accepted_until"])
        for path in ("/summary", "/exposures"):
            self.error(self.api.get(path + "?as_of=2&known=19", "o0"), 422, "validation_failed")
            self.check(self.api.get(path + "?as_of=2&known=20", "o0"), 200)
        self.error(self.api.post("/deployments/D:a/scans", "s0", {"day": 19, "packages": old_packages}),
                   409, "stale_time")
        accepted = self.accept_risk("D:a", "A", 21, 25, key="native-acceptance")
        late_body = {"day": 20, "packages": [old_packages[0], {**old_packages[1], "version": "2.0"}]}
        late = post_wire(self.api, "/deployments/D:a/scans", "s0", "native-late", late_body)
        self.assertEqual(late[0], 200)
        self.assertEqual(self.exposures()["exposures"], [])
        self.assertEqual(self.exposures(as_of=2, known=20)["exposures"], original_history)
        self.scan_rows("D:a", 22, old_packages)
        amended = post_wire(self.api, "/advisories/A/amendments", "f1", "native-amendment",
                            {"day": 22, "severity": 85})
        self.assertEqual(amended[0], 200)
        alive = self.exposures()
        self.assertEqual(len(alive["exposures"]), 1)
        current = alive["exposures"][0]
        self.assertEqual((current["opened_day"], current["fix_by"], current["accepted_until"]), (22, 52, 25))
        self.summary(22, count=1, exploited=1, risk=0)
        save_native = self.check(self.api.get("/_test/export"), 200)
        self.check(self.peer.post("/_test/import", body=save_native), 204)
        self.peer_restart()
        compare(self.peer)
        self.assertEqual(post_wire(self.peer, "/deployments/D:a/scans", "s0", "native-late", late_body), late)
        self.assertEqual(post_wire(self.peer, "/advisories/A/amendments", "f1", "native-amendment",
                                   {"day": 22, "severity": 85}), amended)
        self.assertEqual(self.check(self.peer.post("/acceptances", "o0", {
            "deployment_id": "D:a", "advisory_id": "A", "day": 21, "until": 25,
        }, key="native-acceptance"), 201), accepted)
        self.assertEqual(self.check(self.peer.get("/exposures", "o0"), 200), alive)
        self.error(self.peer.get("/summary?as_of=2&known=19", "o0"), 422, "validation_failed")
        self.error(self.peer.post("/deployments/D:a/scans", "s0", {"day": 19, "packages": old_packages}),
                   409, "stale_time")
        self.assertEqual(self.check(self.peer.get("/exposures?as_of=2&known=20", "o0"), 200),
                         {"exposures": original_history, "has_more": False})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    for number in (1, 2, 3):
        parser.add_argument(f"--previous{number}-url")
    parser.add_argument("--peer-url")
    parser.add_argument("--container-id")
    parser.add_argument("--peer-container-id")
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--test", action="append", choices=STAGE4_TESTS)
    args = parser.parse_args()
    full = args.mode == "full"
    selected = args.test or [name for name in STAGE4_TESTS if full or name != "test_stage3_import_floors"]
    if "test_stage3_import_floors" in selected and not (
            args.previous3_url and args.peer_url and args.peer_container_id):
        parser.error("Stage 3 migration requires --previous3-url, --peer-url and --peer-container-id")
    if full and not args.test and not (args.previous1_url and args.previous2_url and args.container_id):
        parser.error("Full inherited runs require the Stage 1 and 2 endpoints and --container-id")

    Stage4.api = Http(args.url)
    Stage4.previous3 = Http(args.previous3_url) if args.previous3_url else None
    Stage4.peer = Http(args.peer_url) if args.peer_url else None
    Stage4.peer_restart = lambda self: docker_restart(self.peer, args.peer_container_id)
    suite = unittest.TestSuite(Stage4(name) for name in selected)
    if not args.test:
        Stage3.api = Stage3View(args.url)
        Stage3.peer = Stage3View(args.peer_url) if args.peer_url else None
        Stage3.previous2 = Http(args.previous2_url) if args.previous2_url else None
        Stage3.peer_restart = lambda self: docker_restart(self.peer, args.peer_container_id)
        suite.addTests(Stage3(name) for name in STAGE3_TESTS if full or name != "test_stage2_migration_and_floor")
        Stage2.api = Stage2View(args.url)
        Stage2.peer = Stage2View(args.peer_url) if args.peer_url else None
        Stage2.previous = Http(args.previous1_url) if args.previous1_url else None
        Stage2.restart = lambda self: docker_restart(self.api, args.container_id)
        suite.addTests(Stage2(name) for name in PROTOCOL_TESTS if full or name not in OPTIONAL_IN_SMOKE)
        Stage1.api = Stage1View(args.url)
        Stage1.peer = Stage1View(args.peer_url) if args.peer_url else None
        Stage1.restart = lambda self: docker_restart(self.api, args.container_id)
        Stage4Capacity.history_api = Stage4.api
        names = unittest.defaultTestLoader.getTestCaseNames(Stage1)
        suite.addTests((Stage4Capacity if name == "test_capacity_concurrency" else Stage1)(name)
                       for name in names if full or name not in HEAVY_TESTS)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
