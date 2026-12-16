"""Black-box checks for the Stage 4 event dates and acceptance order."""

import argparse
import concurrent.futures
import importlib.util
import json
import sys
import threading
import time
import unittest
from pathlib import Path


_previous = Path(__file__).resolve().parents[1] / "s3" / "http_suite.py"
_spec = importlib.util.spec_from_file_location("stage3_http", _previous)
s3 = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = s3
_spec.loader.exec_module(s3)
s1, s2 = s3.s1, s3.s2


class Contract(s1.StageCase):
    def package(self, name="example"):
        for version in ("1.0.0", "2.0.0"):
            self.post("/releases", "feed", s1.release(name, version), 201)

    def publish(self, advisory="notice", package="example", day=0, severity=95):
        body = s1.advisory(
            advisory,
            package=package,
            day=day,
            severity=severity,
            ranges=[s1.ranged(fixed="2.0.0")],
        )
        expected = {key: value for key, value in body.items() if key != "day"}
        expected.update(
            ecosystem="plain",
            published_day=day,
            exploited_day=None,
            amended_day=None,
            withdrawn_day=None,
        )
        self.assertEqual(
            {"advisory": expected}, self.post("/advisories", "feed", body, 201)
        )
        return expected

    def scan(self, day, version, deployment="D.z"):
        path = f"/deployments/{deployment}/scans"
        return self.post(path, "scanner", s1.scan([("example", version)], day))[
            "deployment"
        ]

    def exposure(self, **params):
        records = self.exposures(**params)
        self.assertEqual(1, len(records))
        return records[0]

    def summary(self, day, count=0, weight=0, overdue=0, exploited=0, **params):
        self.assertEqual(
            dict(
                day=day,
                open_exposures=count,
                overdue=overdue,
                exploited_open=exploited,
                risk=weight,
            ),
            self.get("/summary", as_of=day, **params),
        )

    def test_01_new_requests_validate_in_precedence_order(self):
        self.package()
        self.publish()
        amend = "/advisories/notice/amendments"
        withdraw = "/advisories/notice/withdrawal"
        exploit = "/advisories/notice/exploited"
        for path, body in (
            (amend, {}),
            (amend, {"day": 0}),
            (amend, {"day": False, "severity": 90}),
            (amend, {"day": 0, "severity": True}),
            (amend, {"day": 0, "severity": 101}),
            (amend, {"day": 0, "ranges": []}),
            (amend, {"day": 0, "ranges": [{}]}),
            (amend, {"day": 0, "ranges": [s1.ranged(fixed="2.0.0\n")]}),
            (amend, {"day": 0, "ranges": [{**s1.ranged(), "extra": 1}]}),
            (amend, {"day": 0, "ranges": [s1.ranged()] * 11}),
            (amend, {"day": 0, "severity": 90, "package": "example"}),
            (withdraw, {"day": 0, "severity": 90}),
            (exploit, {"day": 2, "since": -1}),
            (exploit, {"day": 2, "since": 3}),
            (exploit, {"day": 2, "since": True}),
            (exploit, {"day": 2, "since": "1"}),
            (exploit, {"day": 2, "since": None}),
        ):
            with self.subTest(path=path, fields=tuple(body)):
                self.denied(path, "feed", body, 422, "validation_failed")
        self.denied("/advisories/missing/amendments", "scanner", {}, 403, "forbidden")
        self.denied("/advisories/missing/amendments", "feed", {}, 404, "not_found")
        self.error(
            self.ask("POST", amend, "feed", {"day": 0, "severity": 90}),
            422,
            "validation_failed",
        )
        key = s1.fresh()
        first = self.ask("POST", amend, "feed", {"day": 2, "severity": 90}, key=key)
        self.decoded(first, 200)
        self.post(withdraw, "feed", {"day": 4})
        self.assertEqual(
            first, self.ask("POST", amend, "feed", {"day": 2, "severity": 90}, key=key)
        )
        self.denied(amend, "feed", {"day": 2}, 422, "validation_failed", key=key)
        self.denied(
            amend,
            "feed",
            {"day": 2, "severity": 91},
            409,
            "idempotency_key_reuse",
            key=key,
        )
        self.denied(amend, "feed", {"day": 3, "severity": 91}, 409, "stale_time")
        for path, body in (
            (amend, {"day": 4, "severity": 91}),
            (withdraw, {"day": 4}),
            (exploit, {"day": 4}),
        ):
            self.denied(path, "feed", body, 409, "withdrawn")

    def test_02_amendment_severity_and_same_day_lifecycle(self):
        self.package()
        advisory = self.publish(day=1)
        self.scan(2, "1.0.0")
        self.assertEqual(
            (2, 9, None),
            tuple(
                self.exposure()[key]
                for key in ("opened_day", "fix_by", "accepted_until")
            ),
        )
        path = "/advisories/notice/amendments"
        advisory.update(severity=50, amended_day=4)
        self.assertEqual(
            {"advisory": advisory}, self.post(path, "feed", {"day": 4, "severity": 50})
        )
        self.assertEqual(
            (2, 92), tuple(self.exposure()[key] for key in ("opened_day", "fix_by"))
        )
        self.post(path, "feed", {"day": 6, "ranges": [s1.ranged(introduced="2.0.0")]})
        self.assertEqual([], self.exposures())
        advisory.update(severity=75, amended_day=6)
        self.assertEqual(
            {"advisory": advisory},
            self.post(
                path,
                "feed",
                {
                    "day": 6,
                    "ranges": advisory["ranges"],
                    "severity": 75,
                },
            ),
        )
        self.assertEqual(
            (6, 36), tuple(self.exposure()[key] for key in ("opened_day", "fix_by"))
        )
        advisory["withdrawn_day"] = 9
        self.assertEqual(
            {"advisory": advisory},
            self.post("/advisories/notice/withdrawal", "feed", {"day": 9}),
        )
        self.assertEqual({"advisory": advisory}, self.get("/advisories/notice"))
        self.summary(1)
        self.summary(2, 1, 285)
        self.summary(4, 1, 150)
        self.summary(6, 1, 225)
        self.summary(9)
        self.assertEqual(9, self.exposure(as_of=2)["fix_by"])
        self.assertEqual(92, self.exposure(as_of=5)["fix_by"])
        self.assertEqual([], self.exposures(as_of=9))

    def test_03_exploit_effective_date_and_known_boundary(self):
        self.package()
        self.publish(day=2)
        self.scan(2, "1.0.0")
        path = "/advisories/notice/exploited"
        self.denied(path, "feed", {"day": 30, "since": 1}, 409, "before_publication")
        self.assertEqual(2, self.get("/summary")["day"])
        self.post("/deployments/D:a/changes", "ops", {"day": 8, "criticality": 4})
        response = self.post(path, "feed", {"day": 10, "since": 3})
        self.assertEqual(3, response["advisory"]["exploited_day"])
        self.summary(2, 1, 285, known=10)
        self.summary(4, 1, 285, known=7)
        self.summary(4, 1, 285, known=9)
        self.summary(4, 1, 2850, exploited=1, known=10)
        self.summary(4, 1, 2850, exploited=1)
        self.assertFalse(self.exposure(as_of=4, known=9)["exploited"])
        self.assertTrue(self.exposure(as_of=4, known=10)["exploited"])
        self.denied(path, "feed", {"day": 10, "since": 2}, 409, "already_exploited")
        self.post("/advisories/notice/withdrawal", "feed", {"day": 11})
        self.denied(path, "feed", {"day": 11}, 409, "withdrawn")
        self.assertTrue(self.exposure(as_of=4)["exploited"])
        self.assertEqual([], self.exposures())

    def late_fixture(self):
        self.package()
        self.publish()
        self.scan(2, "1.0.0")
        self.scan(11, "2.0.0")
        self.post("/deployments/D:a/changes", "ops", {"day": 20, "criticality": 4})

    def test_04_late_scan_updates_history_and_respects_accepted_prefix(self):
        self.late_fixture()
        late = "/deployments/D.z/scans"
        self.assertEqual(11, self.scan(6, "2.0.0")["last_scan_day"])
        self.denied(
            late, "scanner", s1.scan([("example", "1.0.0")], 5), 409, "stale_time"
        )
        self.denied(
            "/advisories/notice/amendments",
            "feed",
            {"day": 19, "severity": 90},
            409,
            "stale_time",
        )
        self.assertEqual(20, self.get("/summary")["day"])
        self.summary(8)
        self.summary(8, 1, 285, known=8)
        self.summary(8, 1, 285, known=19)
        self.summary(8, known=20)
        self.post("/deployments/D:a/changes", "ops", {"day": 22, "criticality": 5})
        self.scan(8, "1.0.0")
        self.summary(8, 1, 285)
        self.summary(8, known=20)
        self.summary(8, known=21)
        self.summary(8, 1, 285, known=22)
        self.assertEqual(8, self.exposure(as_of=8)["opened_day"])
        self.assertEqual(2, self.exposure(as_of=8, known=19)["opened_day"])
        for day, version, latest in (
            (5, "1.0.0", 2),
            (6, "2.0.0", 6),
            (8, "1.0.0", 8),
            (11, "2.0.0", 11),
            (22, "2.0.0", 11),
        ):
            record = self.get("/deployments/D.z", "A", as_of=day)["deployment"]
            self.assertEqual(version, record["packages"][0]["version"])
            self.assertEqual(latest, record["last_scan_day"])
        self.assertEqual(
            self.state(), self.get("/deployments/D.z", as_of=22)["deployment"]
        )
        self.assertEqual([], self.exposures())

    def test_05_known_query_validation_and_team_filters(self):
        self.late_fixture()
        for path in ("/exposures", "/summary"):
            for query in (
                "known=5",
                "as_of=10&known=9",
                "as_of=10&known=21",
                "as_of=21&known=21",
                "as_of=0&known=-1",
                "as_of=2&known=2.0",
                "as_of=2&known=",
                "as_of=2&known=2&known=2",
                "as_of=0&known=0%0A",
            ):
                with self.subTest(path=path, query=query):
                    self.error(
                        self.ask("GET", f"{path}?{query}", "ops"),
                        422,
                        "validation_failed",
                    )
        self.error(
            self.ask("GET", "/exposures?limit=0&after=bad&as_of=x&known=x", "ops"),
            422,
            "validation_failed",
        )
        self.error(
            self.ask("GET", "/exposures?after=bad&as_of=x&known=x", "ops"),
            422,
            "validation_failed",
        )
        self.error(
            self.ask("GET", "/exposures?deployment_id=D%3Aa&as_of=8&known=19", "A"),
            404,
            "not_found",
        )
        self.error(self.ask("GET", "/summary?as_of=8&known=19", "A"), 403, "forbidden")
        match = self.exposures(
            "A", as_of=8, known=19, ecosystem="plain", deployment_id="D.z", limit=1
        )
        self.assertEqual([self.exposure(as_of=8)], match)
        self.assertEqual([], self.exposures("A", as_of=8, known=19, after="D.z/notice"))
        self.assertEqual([], self.exposures("B", as_of=8, known=19))

    def accept(self, day, until, deployment="D.z", advisory="notice", caller="A"):
        body = dict(
            deployment_id=deployment, advisory_id=advisory, until=until, day=day
        )
        result = self.post("/acceptances", caller, body, 201)
        self.assertEqual(
            {
                "acceptance": dict(
                    deployment_id=deployment,
                    advisory_id=advisory,
                    until=until,
                    **{"from": day},
                )
            },
            result,
        )

    def test_06_risk_acceptance_intervals_and_planning(self):
        self.package()
        self.publish()
        self.scan(2, "1.0.0")
        self.scan(2, "1.0.0", "d-1")
        self.post("/advisories/notice/exploited", "feed", {"day": 3, "since": 2})
        path = "/acceptances"
        body = dict(deployment_id="D.z", advisory_id="notice", until=12, day=4)
        self.denied(path, "B", body, 404, "not_found")
        self.denied(path, "feed", body, 403, "forbidden")
        self.denied(path, "ops", {**body, "deployment_id": "missing"}, 404, "not_found")
        self.denied(path, "A", {**body, "advisory_id": "missing"}, 409, "not_exposed")
        for bad in (
            {**body, "until": 3},
            {**body, "until": True},
            {**body, "until": "12"},
            {**body, "extra": 0},
            {key: value for key, value in body.items() if key != "until"},
        ):
            self.denied(path, "A", bad, 422, "validation_failed")
        self.accept(4, 30)
        self.accept(5, 12, caller="ops")
        self.accept(6, 6, "d-1")
        plan = self.post("/plans", "ops", {"day": 6, "slots": 9}, 201)["plan"]
        if s1.OPTIONS.baseline:
            self.assertEqual([], plan["upgrades"])
        else:
            items = s3.plan_items(plan)
            self.assertEqual(len(items), len(plan["upgrades"]))
            self.assertLessEqual(items, {("D.z", "plain", "example", "2.0.0")})
        self.summary(6, 2, 0, exploited=2)
        self.scan(7, "2.0.0")
        self.scan(8, "1.0.0")
        self.summary(8, 2, 2850, exploited=2)
        history = self.exposures(as_of=8, deployment_id="D.z")[0]
        self.assertEqual(
            (8, 30, False),
            (history["opened_day"], history["accepted_until"], history["overdue"]),
        )
        plan = self.post("/plans", "ops", {"day": 8, "slots": 9}, 201)["plan"]
        self.assertIn(("d-1", "plain", "example", "2.0.0"), s3.plan_items(plan))
        if s1.OPTIONS.baseline:
            self.assertEqual(
                {"d-1"}, {row["deployment_id"] for row in plan["upgrades"]}
            )
        self.post("/deployments/D:a/changes", "ops", {"day": 31, "criticality": 4})
        self.summary(30, 2, 14250, overdue=1, exploited=2)
        self.summary(31, 2, 28500, overdue=2, exploited=2)
        final = self.exposures(as_of=30, deployment_id="D.z")[0]
        self.assertEqual(30, final["accepted_until"])
        self.assertFalse(final["overdue"])
        self.assertIsNone(self.exposures(deployment_id="D.z")[0]["accepted_until"])

    def test_07_failed_plan_leaves_inventory_until_next_observed_scan(self):
        self.package()
        self.publish()
        self.scan(1, "1.0.0")
        first = self.post("/plans", "ops", {"day": 2, "slots": 1}, 201)["plan"]
        second = self.post("/plans", "ops", {"day": 3, "slots": 1}, 201)["plan"]
        expected = {("D.z", "plain", "example", "2.0.0")}
        self.assertEqual(expected, s3.plan_items(first))
        self.assertEqual(expected, s3.plan_items(second))
        self.assertEqual("1.0.0", self.state()["packages"][0]["version"])
        self.scan(3, "2.0.0")
        self.assertEqual(
            [],
            self.post("/plans", "ops", {"day": 4, "slots": 1}, 201)["plan"]["upgrades"],
        )

    def test_08_native_transfer_preserves_known_and_conflicting_retries(self):
        self.late_fixture()
        path = "/deployments/D.z/scans"
        events = [
            (path, "scanner", s1.scan([("example", "2.0.0")], 6), 200),
            ("/deployments/D:a/changes", "ops", {"day": 22, "criticality": 4}, 200),
            (path, "scanner", s1.scan([("example", "1.0.0")], 8), 200),
            (path, "scanner", s1.scan([("example", "1.0.0")], 7), 409),
        ]
        saved = []
        for route, role, body, code in events:
            key = s1.fresh()
            raw = self.ask("POST", route, role, body, key=key)
            self.decoded(raw, code)
            saved.append((route, role, body, key, raw))
        self.summary(8, known=20)
        self.summary(8, 1, 285, known=22)
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        if s1.OPTIONS.import_url:
            self.service = s1.Service(s1.OPTIONS.import_url)
        else:
            self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        restart_container = (
            s1.OPTIONS.import_container
            if s1.OPTIONS.import_url
            else s1.OPTIONS.container
        )
        if restart_container:
            original_container = s1.OPTIONS.container
            s1.OPTIONS.container = restart_container
            try:
                s1.FailureBattery.hard_restart(self)
            finally:
                s1.OPTIONS.container = original_container
        self.summary(8, known=20)
        self.summary(8, 1, 285, known=22)
        for route, role, body, key, raw in saved:
            self.assertEqual(raw, self.ask("POST", route, role, body, key=key))

    def test_09_genuine_predecessors_keep_replies_and_history_floors(self):
        target = self.service
        donors = (s1.OPTIONS.stage1_url, s1.OPTIONS.stage2_url, s1.OPTIONS.stage3_url)
        if not all(donors):
            self.skipTest("requires the three accepted predecessor services")
        for stage, donor in enumerate(donors, 1):
            with self.subTest(stage=stage):
                self.service = s1.Service(donor)
                self.reset(self.fixture)
                events = [
                    ("/releases", "feed", s1.release(version="1.0.0"), 201),
                    ("/advisories", "feed", s1.advisory("notice", day=1), 201),
                    (
                        "/deployments/D.z/scans",
                        "scanner",
                        s1.scan([("example", "1.0.0")], 2),
                        200,
                    ),
                    (
                        "/deployments/D.z/changes",
                        "ops",
                        {"day": 7, "criticality": 4},
                        200,
                    ),
                    ("/advisories/unknown/exploited", "feed", {"day": 7}, 404),
                ]
                saved = []
                for path, role, body, expected in events:
                    key = s1.fresh()
                    raw = self.ask("POST", path, role, body, key=key)
                    self.decoded(raw, expected)
                    saved.append((path, role, body, key, raw))
                previous = self.get("/summary")
                archive = self.ask("GET", "/_test/export")
                self.assertEqual(200, archive[0])
                self.service = target
                self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
                if s1.OPTIONS.container:
                    s1.FailureBattery.hard_restart(self)
                for path, role, body, key, raw in saved:
                    self.assertEqual(raw, self.ask("POST", path, role, body, key=key))
                self.assertEqual(previous, self.get("/summary", as_of=7))
                self.assertIsNone(self.exposure(as_of=7)["accepted_until"])
                for path in ("/exposures", "/summary", "/deployments/D.z"):
                    if stage == 2:
                        self.error(
                            self.ask("GET", path + "?as_of=6", "ops"),
                            422,
                            "validation_failed",
                        )
                    else:
                        self.get(path, as_of=6)
                if stage == 3:
                    self.summary(6, 1, 270, known=7)
                    for path in ("/exposures", "/summary"):
                        self.error(
                            self.ask("GET", path + "?as_of=6&known=6", "ops"),
                            422,
                            "validation_failed",
                        )
                    self.denied(
                        "/deployments/D.z/scans",
                        "scanner",
                        s1.scan([], 6),
                        409,
                        "stale_time",
                    )
                self.scan(7, "1.0.0")
                self.accept(8, 9)
                self.assertEqual(9, self.exposure()["accepted_until"])

    def test_10_acceptance_conflicts_at_fifty_in_flight(self):
        self.package()
        self.publish()
        self.scan(0, "1.0.0")
        path = "/acceptances"
        key = s1.fresh()
        requests = [5, 8] * 25
        gate = threading.Barrier(len(requests))

        def send(until):
            body = dict(deployment_id="D.z", advisory_id="notice", until=until, day=0)
            gate.wait(timeout=5)
            return until, self.ask("POST", path, "A", body, key=key)

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(requests)) as pool:
            replies = list(pool.map(send, requests))
        by_until = {}
        for until, reply in replies:
            self.assertEqual(reply, by_until.setdefault(until, reply))
        self.assertEqual([201, 409], sorted(value[0] for value in by_until.values()))
        for until, reply in by_until.items():
            if reply[0] == 201:
                self.assertEqual(until, self.exposure()["accepted_until"])
            else:
                self.error(reply, 409, "idempotency_key_reuse")
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
            for until, reply in by_until.items():
                body = dict(
                    deployment_id="D.z", advisory_id="notice", until=until, day=0
                )
                self.assertEqual(reply, self.ask("POST", path, "A", body, key=key))

    def test_11_late_ties_follow_acceptance_order(self):
        self.package()
        self.publish(severity=30)
        self.scan(2, "1.0.0")
        self.scan(8, "1.0.0")
        self.post("/advisories/notice/amendments", "feed", {"day": 8, "severity": 85})
        self.post("/deployments/D:a/changes", "ops", {"day": 20, "criticality": 4})
        self.scan(8, "2.0.0")
        self.summary(8)
        self.scan(8, "1.0.0")
        self.summary(8, 1, 255)
        for query, expected in (
            ({"as_of": 7}, (2, 182)),
            ({"as_of": 8, "known": 19}, (2, 32)),
            ({"as_of": 8, "known": 20}, (8, 38)),
        ):
            row = self.exposure(**query)
            self.assertEqual(expected, (row["opened_day"], row["fix_by"]))

    def test_12_accepted_package_can_support_required_shared_upgrade(self):
        deployments = [s1.deployment("first"), s1.deployment("second")]
        self.reset(self.reset_body(deployments))
        for name, version, requirements in (
            ("leaf", "1", []),
            ("leaf", "2", []),
            ("root", "1", [s3.requirement("leaf", fixed="2")]),
            ("root", "2", [s3.requirement("leaf", introduced="2")]),
        ):
            self.post(
                "/releases",
                "feed",
                {
                    **s2.artifact("heron", name, version),
                    "requires": requirements,
                },
                201,
            )
        for package in ("leaf", "root"):
            entry = s2.alert("heron", package, package, fixed="2")
            self.post("/advisories", "feed", entry, 201)
        for item in deployments:
            dep = item["deployment_id"]
            self.post(
                f"/deployments/{dep}/scans",
                "scanner",
                s2.reading(0, ("heron", "leaf", "1"), ("heron", "root", "1")),
            )
            self.accept(0, 5, dep, "root")
        plan = self.post("/plans", "ops", {"day": 0, "slots": 3}, 201)["plan"]
        self.assertEqual(
            {
                (item["deployment_id"], "heron", package, "2")
                for item in deployments
                for package in ("root", "leaf")
            },
            s3.plan_items(plan),
        )
        self.assertEqual(4, len(plan["upgrades"]))

    def test_13_stage3_donor_can_carry_a_different_stage2_floor(self):
        if not (s1.OPTIONS.stage2_url and s1.OPTIONS.stage3_url):
            self.skipTest("requires the actual accepted Stage 2 and 3 services")
        candidate = self.service
        self.service = s1.Service(s1.OPTIONS.stage2_url)
        self.reset(self.fixture)
        self.post("/releases", "feed", s1.release(version="1.0.0"), 201)
        self.post("/advisories", "feed", s1.advisory("notice", day=1), 201)
        self.scan(2, "1.0.0")
        self.post("/deployments/D:a/changes", "ops", {"day": 7, "criticality": 4})
        first = self.ask("GET", "/_test/export")
        self.assertEqual(200, first[0])
        self.service = s1.Service(s1.OPTIONS.stage3_url)
        self.decoded(self.ask("POST", "/_test/import", raw=first[1]), 204)
        self.post("/deployments/D:a/changes", "ops", {"day": 12, "criticality": 3})
        second = self.ask("GET", "/_test/export")
        self.assertEqual(200, second[0])
        self.service = candidate
        self.decoded(self.ask("POST", "/_test/import", raw=second[1]), 204)
        self.summary(7, 1, 270)
        self.summary(7, 1, 270, known=12)
        self.error(
            self.ask("GET", "/summary?as_of=6&known=12", "ops"),
            422,
            "validation_failed",
        )
        self.error(
            self.ask("GET", "/summary?as_of=7&known=11", "ops"),
            422,
            "validation_failed",
        )
        self.denied(
            "/deployments/D.z/scans", "scanner", s1.scan([], 11), 409, "stale_time"
        )

    def test_14_sustained_late_scans_and_known_reads_at_capacity(self):
        if s1.OPTIONS.group != "full":
            self.skipTest("requires the full 180-day workload")
        teams = tuple(f"team-{n:02}" for n in range(20))
        fleet = [
            s1.deployment(f"node-{n:03}", teams[n % len(teams)]) for n in range(300)
        ]
        self.reset(self.reset_body(fleet, teams))
        for package in range(100):
            for version in range(30):
                body = s2.artifact("heron", f"pkg-{package:03}", f"0.{version}")
                self.post("/releases", "feed", body, 201)
        for index in range(600):
            row = s2.alert(
                "heron", f"pkg-{index % 30:03}", f"advisory-{index:03}", fixed="0.29"
            )
            self.post("/advisories", "feed", row, 201)
        paths = [f"/deployments/{row['deployment_id']}/scans" for row in fleet]

        def reading(day):
            packages = [
                (
                    "heron",
                    f"pkg-{index:03}",
                    "0.29" if index == 0 and day % 2 else "0.28",
                )
                for index in range(30)
            ]
            return s2.reading(day, *packages)

        def scan_wave(pool, day):
            body = reading(day)
            for start in range(0, len(paths), 50):
                barrier = threading.Barrier(50)

                def send(path):
                    barrier.wait(timeout=5)
                    return self.ask("POST", path, "scanner", body, key=s1.fresh())

                for response in pool.map(send, paths[start : start + 50]):
                    self.assertEqual(200, response[0])

        def check_rosters(accepted_day):
            effective = accepted_day - 1
            current = self.get("/summary", as_of=effective)
            earlier = self.get("/summary", as_of=effective, known=effective)
            self.assertEqual(180000 - 6000 * (effective % 2), current["open_exposures"])
            self.assertEqual(
                180000 - 6000 * (max(0, effective - 1) % 2), earlier["open_exposures"]
            )
            self.assertEqual(effective, self.state("node-000")["last_scan_day"])

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            scan_wave(pool, 0)
            for day in range(1, 180):
                self.post("/plans", "ops", {"day": day, "slots": 0}, 201)
                scan_wave(pool, day - 1)
                if day in (1, 14, 15, 30, 60, 90, 120, 150, 179):
                    check_rosters(day)
                    print(
                        f"Stage 4 sustained scan workload reached day {day}", flush=True
                    )
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        if s1.OPTIONS.import_url:
            self.service = s1.Service(s1.OPTIONS.import_url)
        else:
            self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        check_rosters(179)

    def test_15_ninety_thousand_acceptances_and_distinct_history_reads(self):
        if s1.OPTIONS.group != "full":
            self.skipTest("requires the full 90,000-acceptance workload")
        teams = tuple(f"group-{n:02}" for n in range(20))
        deployments = [
            s1.deployment(f"host-{n:03}", teams[n % len(teams)]) for n in range(300)
        ]
        self.reset(self.reset_body(deployments, teams))
        self.post("/releases", "feed", s1.release(), 201)
        for deployment in deployments:
            path = f"/deployments/{deployment['deployment_id']}/scans"
            self.post(path, "scanner", s1.scan([("example", "1.9.0")]))
        identifiers = [f"notice-{n:03}" for n in range(600)]
        for identifier in identifiers:
            self.post("/advisories", "feed", s1.advisory(identifier), 201)
        intervals = [(20 + n % 89, 179 if n % 2 else 5 + n % 75) for n in range(300)]

        def request(deployment, identifier, day, until):
            body = dict(
                deployment_id=deployment, advisory_id=identifier, until=until, day=day
            )
            return self.ask("POST", "/acceptances", "ops", body, key=s1.fresh())

        def write_wave(pool, day, period):
            for index, entry in enumerate(deployments[:150], 1):
                deployment = entry["deployment_id"]
                requests = list(zip(identifiers[:300], intervals, strict=True))
                for start in range(0, len(requests), 50):

                    def send(item):
                        identifier, ends = item
                        return request(deployment, identifier, day, ends[period])

                    for response in pool.map(send, requests[start : start + 50]):
                        self.assertEqual(201, response[0])
                if index % 50 == 0:
                    print(
                        f"Acceptance workload wrote {day=} {index * len(requests)} records",
                        flush=True,
                    )

        def expected(day):
            accepted = 150 * sum(
                day <= first or 5 <= day <= second for first, second in intervals
            )
            unaccepted = 180000 - accepted
            overdue = unaccepted if day > 7 else 0
            return dict(
                day=day,
                open_exposures=180000,
                overdue=overdue,
                exploited_open=0,
                risk=270 * (unaccepted + 4 * overdue),
            )

        def verify_history(pool, label):
            barrier = threading.Barrier(50)

            def read(day):
                barrier.wait(timeout=5)
                started = time.monotonic()
                response = self.get("/summary", as_of=day, known=179)
                return day, response, time.monotonic() - started

            replies = list(pool.map(read, range(50)))
            for day, reply, _ in replies:
                self.assertEqual(expected(day), reply)
            print(
                f"Acceptance history wave {label} peak={max(row[2] for row in replies):.6f}s",
                flush=True,
            )
            for day in (74, 89, 107, 108, 178, 179):
                self.assertEqual(
                    expected(day), self.get("/summary", as_of=day, known=179)
                )
            records = self.exposures(
                as_of=5, known=179, deployment_id="host-000", limit=2
            )
            self.assertEqual([20, 179], [row["accepted_until"] for row in records])

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            write_wave(pool, 0, 0)
            write_wave(pool, 5, 1)
            self.post("/plans", "ops", {"day": 179, "slots": 0}, 201)
            verify_history(pool, "before import")
            archive = self.ask("GET", "/_test/export")
            self.assertEqual(200, archive[0])
            self.reset(self.fixture)
            self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
            if s1.OPTIONS.container:
                s1.FailureBattery.hard_restart(self)
            verify_history(pool, "after import and recovery")

    def test_16_withdrawal_remains_terminal_after_late_scan_and_recovery(self):
        self.package()
        self.publish()
        self.scan(1, "2.0.0")
        path = "/advisories/notice/withdrawal"
        key = s1.fresh()
        body = {"day": 5}
        withdrawn = self.ask("POST", path, "feed", body, key=key)
        self.decoded(withdrawn, 200)
        self.scan(3, "1.0.0")
        self.summary(4, 1, 285)
        self.summary(4, known=4)
        self.summary(5)
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        self.assertEqual(withdrawn, self.ask("POST", path, "feed", body, key=key))
        self.denied(
            "/advisories/notice/amendments",
            "feed",
            {"day": 5, "severity": 10},
            409,
            "withdrawn",
        )
        self.denied(
            "/acceptances",
            "ops",
            dict(deployment_id="D.z", advisory_id="notice", day=5, until=6),
            409,
            "not_exposed",
        )
        self.summary(4, 1, 285)
        self.summary(4, known=4)
        self.summary(5)

    def test_17_replay_plans_from_before_plan_storage_change(self):
        if not s1.OPTIONS.pre_plan_url:
            self.skipTest("requires the Stage 4 build before plan storage changed")
        target = self.service
        self.service = s1.Service(s1.OPTIONS.pre_plan_url)
        self.reset(self.fixture)
        self.package()
        self.publish()
        self.scan(0, "1.0.0")
        recorded = []
        for day, slots, status in ((1, 1, 201), (1, 0, 409), (2, 1, 201), (3, 0, 201)):
            body = {"day": day, "slots": slots}
            key = s1.fresh()
            reply = self.ask("POST", "/plans", "ops", body, key=key)
            self.decoded(reply, status)
            recorded.append((body, key, reply))
        archived = self.ask("GET", "/_test/export")
        self.assertEqual(200, archived[0])
        self.service = target
        self.decoded(self.ask("POST", "/_test/import", raw=archived[1]), 204)
        self.summary(3, 1, 285)
        for body, key, reply in recorded:
            self.assertEqual(reply, self.ask("POST", "/plans", "ops", body, key=key))
        native = self.ask("GET", "/_test/export")
        self.assertEqual(200, native[0])
        self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=native[1]), 204)
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        for body, key, reply in recorded:
            self.assertEqual(reply, self.ask("POST", "/plans", "ops", body, key=key))
        self.summary(3, 1, 285)


class StageOneContract(s1.Contract):
    def test_04_precedence_and_refusals(self):
        day = 20
        path = "/deployments/D.z/scans"
        gone = "/deployments/missing/scans"
        self.post("/releases", "feed", s1.release(day=day), 201)
        valid = s1.scan([("example", "1.9.0")], day)
        key = s1.fresh()
        answer = self.post(path, "scanner", valid, key=key)
        invalid = {**valid, "unknown": 1}
        self.denied(gone, None, invalid, 401, "unauthenticated", key=key)
        self.denied(gone, "feed", invalid, 403, "forbidden", key=key)
        self.denied(gone, "scanner", invalid, 404, "not_found", key=key)
        self.denied(path, "scanner", invalid, 422, "validation_failed", key=key)
        self.denied(
            path,
            "scanner",
            {"day": 0, "packages": []},
            409,
            "idempotency_key_reuse",
            key=key,
        )
        self.denied(
            path,
            "scanner",
            s1.scan([("unreleased", "1.9.0")], day - 15),
            409,
            "stale_time",
        )
        self.denied(
            path,
            "scanner",
            s1.scan([("unreleased", "1.9.0")], day - 14),
            409,
            "unknown_release",
        )
        self.denied(
            path,
            "scanner",
            s1.scan([("example", "1.9.7")], day + 100),
            409,
            "unknown_release",
        )
        self.assertEqual(day, self.get("/summary")["day"])
        self.denied("/releases", "feed", s1.release(day=0), 409, "stale_time")
        self.denied("/releases", "feed", s1.release(day=day), 409, "already_released")
        self.denied(
            "/tokens",
            "ops",
            {"team_id": "missing", "token": s1.fresh(), "day": 0},
            409,
            "stale_time",
        )
        self.denied(
            "/tokens",
            "ops",
            {"team_id": "missing", "token": s1.fresh(), "day": day},
            404,
            "not_found",
        )
        refusal = s1.fresh()
        wanted = s1.scan([("later", "1.0.0")], day)
        refused = self.ask("POST", path, "scanner", wanted, key=refusal)
        self.error(refused, 409, "unknown_release")
        self.post("/releases", "feed", s1.release("later", "1.0.0", day + 1), 201)
        self.assertEqual(
            refused, self.ask("POST", path, "scanner", wanted, key=refusal)
        )
        self.assertEqual(
            answer,
            self.post(path, "scanner", dict(reversed(list(valid.items()))), key=key),
        )
        self.assertEqual(day, self.state()["last_scan_day"])


def project(value):
    if isinstance(value, dict):
        fields = {"accepted_until", "amended_day", "withdrawn_day"}
        return {key: project(item) for key, item in value.items() if key not in fields}
    if isinstance(value, list):
        return [project(item) for item in value]
    return value


class PreviousView(s1.Service):
    def request(self, method, path, *args, **kwargs):
        status, raw = super().request(method, path, *args, **kwargs)
        if not raw or path == "/health" or path.startswith("/_test/"):
            return status, raw
        stage = s1.OPTIONS.legacy
        data = project(json.loads(raw))
        if stage < 3:
            data = s3.previous_projection(data)
        if stage == 1:
            data = s2.plain_view(data)
        return status, json.dumps(data).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    for option in (
        "stage1-url",
        "stage2-url",
        "stage3-url",
        "pre-plan-url",
        "import-url",
        "container",
        "import-container",
    ):
        parser.add_argument(f"--{option}")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument(
        "--group", choices=("contract", "smoke", "full"), default="smoke"
    )
    parser.add_argument("--legacy", choices=(1, 2, 3), type=int)
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST")
    s1.OPTIONS = args = parser.parse_args()
    args.previous_url = args.stage1_url
    if args.legacy:
        s1.Service = PreviousView
    loader = unittest.TestLoader()
    s1.ready(s1.Service(args.url))
    if args.select:
        suite = unittest.TestSuite(
            loader.loadTestsFromName(name, module=__import__(__name__))
            for name in args.select
        )
    else:
        legacy = {1: StageOneContract, 2: s2.Contract, 3: s3.Contract}
        suite = loader.loadTestsFromTestCase(legacy.get(args.legacy, Contract))
        if args.legacy == 1 and args.group != "contract":
            suite.addTests(loader.loadTestsFromTestCase(s1.FailureBattery))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("Slowest response by route (seconds):")
    for route, seconds in sorted(s1.Service.timings.items()):
        print(f"  {route} {seconds:.6f}")
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
