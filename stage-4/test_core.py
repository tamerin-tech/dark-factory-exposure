"""Tests for Stage 4 HTTP behavior and durable state transfer."""

import base64
import http.client
import json
import secrets
import sys
import tempfile
import threading
import unittest
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import store
import timeline
from app import ExposureServer
from store import (
    LEGACY_FORMAT,
    LEGACY_TABLES,
    STAGE_2_FORMAT,
    STAGE_2_TABLES,
    STAGE_3_FORMAT,
    STAGE_3_TABLES,
    Store,
    fingerprint,
)
from validation import json_text


class RunningService:
    def __init__(self, path):
        self.server = ExposureServer(("127.0.0.1", 0), Store(path), "baseline")
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}
        )
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def ask(self, path, body=None, *, bearer=None, key=None, method=None, raw=False):
        headers = {}
        if bearer is not None:
            headers["Authorization"] = f"Bearer {bearer}"
        if key is not None:
            headers["Idempotency-Key"] = key
        if body is not None:
            headers["Content-Type"] = "application/json"
        payload = (
            body
            if isinstance(body, bytes)
            else json.dumps(body).encode()
            if body is not None
            else None
        )
        conn = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=3
        )
        try:
            conn.request(
                method or ("GET" if body is None else "POST"), path, payload, headers
            )
            response = conn.getresponse()
            data = response.read()
            if raw:
                return response.status, data
            return response.status, json.loads(data) if data else None
        finally:
            conn.close()


class CoreTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "service.sqlite3"
        self.service = RunningService(self.path)
        self.addCleanup(lambda: self.service.close())
        self.bearers = {
            role: secrets.token_urlsafe(24)
            for role in ("feed", "scanner", "ops", "north", "south")
        }
        teams = [
            {"team_id": team, "token": self.bearers[team]}
            for team in ("north", "south")
        ]
        deployments = [
            {
                "deployment_id": "d:a",
                "team_id": "north",
                "criticality": 2,
                "windows": [0, 1, 2],
            },
            {
                "deployment_id": "d:b",
                "team_id": "south",
                "criticality": 4,
                "windows": [0, 1],
            },
        ]
        body = {
            "teams": teams,
            "deployments": deployments,
            **{
                f"{role}_token": self.bearers[role]
                for role in ("feed", "scanner", "ops")
            },
        }
        self.assertEqual(self.service.ask("/_test/reset", body), (204, None))

    def ask(self, role, path, body=None, *, key=None):
        if body is not None and key is None:
            key = secrets.token_hex(16)
        return self.service.ask(path, body, bearer=self.bearers.get(role), key=key)

    def expect(self, status, role, path, body=None, *, key=None):
        result, value = self.ask(role, path, body, key=key)
        self.assertEqual(result, status, value)
        return value

    def error(self, status, code, role, path, body=None, *, key=None):
        result = self.expect(status, role, path, body, key=key)
        self.assertEqual(result["error"]["code"], code)

    def release(self, version, day=0):
        return self.expect(
            201,
            "feed",
            "/releases",
            {"day": day, "package": "library", "version": version},
        )

    def scan(self, deployment, version, day):
        packages = (
            [] if version is None else [{"package": "library", "version": version}]
        )
        return self.expect(
            200,
            "scanner",
            f"/deployments/{deployment}/scans",
            {"day": day, "packages": packages},
        )

    def publish(self, advisory_id, severity, day):
        return self.expect(
            201,
            "feed",
            "/advisories",
            {
                "advisory_id": advisory_id,
                "day": day,
                "package": "library",
                "severity": severity,
                "likelihood": 10,
                "ranges": [{"introduced": None, "fixed": "1.10.0"}],
            },
        )

    def test_ordered_failures_and_strict_validation(self):
        path = "/deployments/missing/scans"
        self.error(401, "unauthenticated", None, path, b"bad json")
        self.error(403, "forbidden", "feed", path, b"bad json")
        self.error(404, "not_found", "scanner", path, b"bad json")
        self.error(
            422, "validation_failed", "scanner", "/deployments/d:a/scans", b"bad json"
        )
        self.error(404, "not_found", "north", "/deployments/d:b")
        self.error(404, "not_found", "north", "/exposures?deployment_id=d:b&limit=0")
        self.error(422, "validation_failed", "ops", "/exposures?after=d:a/bad/extra")
        self.error(
            422,
            "validation_failed",
            "feed",
            "/releases",
            {
                "day": True,
                "package": "library",
                "version": "1.9.0",
            },
        )
        self.error(
            422,
            "validation_failed",
            "feed",
            "/releases",
            {
                "day": 0,
                "package": "library",
                "version": "1.09.0",
            },
        )
        self.error(422, "validation_failed", "feed", "/releases", b'{"day":0,"day":2}')
        self.error(
            422,
            "validation_failed",
            "scanner",
            "/deployments/d:a/scans",
            {
                "day": 0,
                "packages": [
                    {"package": "library", "version": "1.0.0", "extra": False}
                ],
            },
        )
        result = self.expect(200, "ops", "/summary")
        self.assertEqual(
            result,
            {
                "day": 0,
                "open_exposures": 0,
                "overdue": 0,
                "exploited_open": 0,
                "risk": 0,
            },
        )

    def test_exposure_lifecycle_current_version_and_weight(self):
        for version in ("1.0.0", "1.9.0", "1.10.0"):
            self.release(version)
        self.publish("A", 95, 1)
        self.scan("d:a", "1.0.0", 2)
        self.scan("d:b", "1.9.0", 2)
        self.publish("B", 75, 3)
        self.scan("d:a", "1.9.0", 4)
        self.expect(200, "feed", "/advisories/A/exploited", {"day": 5})
        self.expect(
            200,
            "ops",
            "/deployments/d:a/changes",
            {"day": 10, "criticality": 3, "windows": [1]},
        )
        first = self.expect(200, "north", "/exposures?limit=1")
        self.assertEqual(
            first,
            {
                "has_more": True,
                "exposures": [
                    {
                        "deployment_id": "d:a",
                        "advisory_id": "A",
                        "ecosystem": "plain",
                        "package": "library",
                        "version": "1.9.0",
                        "opened_day": 2,
                        "fix_by": 9,
                        "exploited": True,
                        "overdue": True,
                        "accepted_until": None,
                        "via": ["library"],
                    }
                ],
            },
        )
        second = self.expect(200, "north", "/exposures?limit=1&after=d:a%2FA")
        self.assertEqual(second["exposures"][0]["fix_by"], 33)
        self.assertFalse(second["has_more"])
        self.assertEqual(
            self.expect(200, "ops", "/summary"),
            {
                "day": 10,
                "open_exposures": 4,
                "overdue": 2,
                "exploited_open": 2,
                "risk": 7 * (95 * 50 + 75),
            },
        )
        self.scan("d:a", "1.10.0", 10)
        self.assertEqual(
            self.expect(200, "north", "/exposures"),
            {"exposures": [], "has_more": False},
        )
        self.assertEqual(
            self.expect(200, "ops", "/summary")["risk"], 4 * (95 * 50 + 75)
        )
        self.scan("d:a", "1.0.0", 11)
        reopened = self.expect(200, "north", "/exposures")["exposures"][0]
        self.assertEqual(
            (reopened["opened_day"], reopened["fix_by"], reopened["exploited"]),
            (11, 18, True),
        )
        current_risk = self.expect(200, "ops", "/summary")
        snapshot = self.expect(200, None, "/_test/export")
        self.scan("d:a", "1.10.0", 11)
        self.assertEqual(self.service.ask("/_test/import", snapshot), (204, None))
        self.assertEqual(self.expect(200, "ops", "/summary"), current_risk)

    def test_retries_survive_rotation_restart_and_cross_instance_import(self):
        release = {"day": 2, "package": "library", "version": "1.9.0"}
        original = self.expect(201, "feed", "/releases", release, key="first-release")
        refusal = self.expect(
            409, "feed", "/releases", release, key="duplicate-release"
        )
        old_bearer = self.bearers["feed"]
        self.bearers["feed"] = secrets.token_urlsafe(24)
        self.expect(
            200,
            "ops",
            "/tokens",
            {"day": 7, "role": "feed", "token": self.bearers["feed"]},
        )
        self.assertEqual(
            self.service.ask(
                "/releases", release, bearer=old_bearer, key="first-release"
            )[0],
            401,
        )
        self.service.close()
        self.service = RunningService(self.path)
        self.assertEqual(
            self.ask("feed", "/releases", release, key="first-release"), (201, original)
        )
        self.assertEqual(
            self.ask("feed", "/releases", release, key="duplicate-release"),
            (409, refusal),
        )
        self.error(
            409,
            "idempotency_key_reuse",
            "feed",
            "/releases",
            {**release, "day": 1},
            key="first-release",
        )
        self.error(409, "stale_time", "feed", "/releases", release)
        self.error(
            409,
            "token_taken",
            "ops",
            "/tokens",
            {"day": 7, "role": "scanner", "token": old_bearer},
        )
        _, snapshot = self.service.ask("/_test/export")
        snapshot_state = zlib.decompress(base64.b64decode(snapshot["state"]))
        self.assertFalse(
            self.bearers["feed"].encode() in snapshot_state,
            "The export contains a raw bearer token.",
        )
        self.service.close()
        self.service = RunningService(self.path.with_name("imported.sqlite3"))
        self.assertEqual(self.service.ask("/_test/import", snapshot), (204, None))
        self.assertEqual(
            self.ask("feed", "/releases", release, key="first-release"), (201, original)
        )
        self.assertEqual(
            self.ask("feed", "/releases", release, key="duplicate-release"),
            (409, refusal),
        )
        self.error(
            422, "validation_failed", None, "/_test/import", {**snapshot, "state": {}}
        )
        self.assertEqual(self.expect(200, "ops", "/summary")["day"], 7)

    def test_fifty_concurrent_retries_have_one_effect(self):
        body = {"day": 5, "package": "library", "version": "1.9.0"}
        barrier = threading.Barrier(50)

        def replay(_):
            barrier.wait()
            return self.ask("feed", "/releases", body, key="one-release")

        with ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(replay, range(50)))
        expected = (201, {"release": {**body, "ecosystem": "plain", "requires": []}})
        self.assertTrue(all(reply == expected for reply in replies))
        self.error(409, "already_released", "feed", "/releases", body)

    def test_large_days_remain_exact_and_overdue_is_strict(self):
        day = 2**80
        self.release("1.0.0")
        self.publish("large-day", 90, day)
        self.scan("d:a", "1.0.0", day)
        change_path = "/deployments/d:a/changes"
        self.expect(200, "ops", change_path, {"day": day + 7, "criticality": 2})
        exposure = self.expect(200, "ops", "/exposures")["exposures"][0]
        self.assertEqual((exposure["opened_day"], exposure["fix_by"]), (day, day + 7))
        self.assertFalse(exposure["overdue"])
        self.assertEqual(self.expect(200, "ops", "/summary")["risk"], 180)
        self.expect(200, "ops", change_path, {"day": day + 8, "criticality": 2})
        self.assertEqual(
            self.expect(200, "ops", "/summary"),
            {
                "day": day + 8,
                "open_exposures": 1,
                "overdue": 1,
                "exploited_open": 0,
                "risk": 900,
            },
        )
        past = self.expect(200, "ops", f"/summary?as_of={day + 7}")
        self.assertEqual((past["risk"], past["overdue"]), (180, 0))
        row = self.expect(200, "ops", f"/exposures?as_of={day}")["exposures"][0]
        self.assertEqual((row["opened_day"], row["fix_by"]), (day, day + 7))
        self.assertEqual(
            self.expect(200, "ops", f"/deployments/d:a?as_of={day}")["deployment"][
                "last_scan_day"
            ],
            day,
        )

    def test_export_cache_tracks_mutations_and_completed_refusals(self):
        initial = self.expect(200, None, "/_test/export")
        body = {"day": 0, "package": "library", "version": "1.0.0"}
        self.expect(201, "feed", "/releases", body, key="release")
        accepted = self.expect(200, None, "/_test/export")
        self.assertNotEqual(initial["sha256"], accepted["sha256"])
        self.error(409, "already_released", "feed", "/releases", body, key="refused")
        refused = self.expect(200, None, "/_test/export")
        self.assertNotEqual(accepted["sha256"], refused["sha256"])
        self.error(409, "already_released", "feed", "/releases", body, key="refused")
        self.assertEqual(
            self.expect(200, None, "/_test/export")["sha256"], refused["sha256"]
        )

    def test_planner_sees_committed_state_and_replay_skips_planning(self):
        self.release("1.0.0")
        self.release("1.10.0")
        self.publish("A", 90, 1)
        running = self.scan("d:a", "1.0.0", 1)["deployment"]
        self.expect(200, "feed", "/advisories/A/exploited", {"day": 9})
        exposure = self.expect(200, "ops", "/exposures")["exposures"][0]
        self.assertTrue(exposure["exploited"] and exposure["overdue"])
        upgrade = {
            "deployment_id": "d:a",
            "ecosystem": "plain",
            "package": "library",
            "version": "1.10.0",
        }
        chooser = Mock(return_value=[upgrade])
        body = {"day": 9, "slots": 1}
        with patch.dict(
            sys.modules, {"planner": SimpleNamespace(choose_upgrades=chooser)}
        ):
            plan = self.expect(201, "ops", "/plans", body, key="plan-one")
            self.assertEqual(plan, {"plan": {**body, "upgrades": [upgrade]}})
            self.assertEqual(
                self.ask("ops", "/plans", body, key="plan-one"), (201, plan)
            )
            self.error(409, "already_planned", "ops", "/plans", body)
        chooser.assert_called_once()
        snapshot = chooser.call_args.kwargs
        self.assertEqual(snapshot["policy"], "baseline")
        self.assertEqual(snapshot["day"], body["day"])
        self.assertEqual(snapshot["slots"], body["slots"])
        self.assertIn(running, snapshot["deployments"])
        self.assertEqual(
            snapshot["exposures"],
            [{key: value for key, value in exposure.items() if key != "via"}],
        )
        self.assertEqual(snapshot["freezes"], [])
        self.assertEqual(
            self.expect(200, "ops", "/deployments/d:a")["deployment"], running
        )
        self.assertEqual(self.expect(200, "ops", "/exposures")["exposures"], [exposure])
        self.scan("d:a", "1.10.0", 9)
        self.assertEqual(self.expect(200, "ops", "/exposures")["exposures"], [])

    def test_planner_projection_keeps_each_deployment_and_acceptance(self):
        self.release("1.0.0")
        self.publish("A", 90, 1)
        for deployment in ("d:a", "d:b"):
            self.scan(deployment, "1.0.0", 1)
        self.expect(
            201,
            "ops",
            "/acceptances",
            {"deployment_id": "d:a", "advisory_id": "A", "day": 9, "until": 11},
        )
        chooser = Mock(return_value=[])
        with patch.dict(
            sys.modules, {"planner": SimpleNamespace(choose_upgrades=chooser)}
        ):
            for day in (9, 12):
                self.expect(201, "ops", "/plans", {"day": day, "slots": 0})
        self.assertEqual(
            [
                [
                    (row["deployment_id"], row["accepted_until"], row["overdue"])
                    for row in call.kwargs["exposures"]
                ]
                for call in chooser.call_args_list
            ],
            [
                [("d:a", 11, False), ("d:b", None, True)],
                [("d:a", None, True), ("d:b", None, True)],
            ],
        )

    def test_ecosystem_identity_and_scan_spelling(self):
        versions = {
            "crane": ("1.02-0", "1.2"),
            "heron": ("2.0", "2.0.0"),
            "plain": ("1.0.0", "1.0.0"),
            "wren": ("1.0.0+first", "1.0.0+other"),
        }
        packages = []
        for ecosystem, (released, scanned) in versions.items():
            entry = {"ecosystem": ecosystem, "package": "library"}
            body = {**entry, "version": released, "day": 0}
            self.assertEqual(
                self.expect(201, "feed", "/releases", body),
                {"release": {**body, "requires": []}},
            )
            self.error(
                409,
                "already_released",
                "feed",
                "/releases",
                {**body, "version": scanned},
            )
            packages.append({**entry, "version": scanned})
            self.expect(
                201,
                "feed",
                "/advisories",
                {
                    **entry,
                    "advisory_id": ecosystem,
                    "severity": 91,
                    "likelihood": 2,
                    "day": 0,
                    "ranges": [{"introduced": released, "fixed": None}],
                },
            )
        scan = self.expect(
            200,
            "scanner",
            "/deployments/d:a/scans",
            {"day": 1, "packages": packages[::-1]},
        )
        self.assertEqual(scan["deployment"]["packages"], packages)
        for entry in packages:
            ecosystem = entry["ecosystem"]
            shown = self.expect(200, "north", f"/exposures?ecosystem={ecosystem}")
            self.assertEqual(len(shown["exposures"]), 1)
            self.assertEqual(shown["exposures"][0]["ecosystem"], ecosystem)
            self.assertEqual(shown["exposures"][0]["version"], entry["version"])
        self.error(422, "validation_failed", "ops", "/exposures?ecosystem=unknown")
        self.error(
            422,
            "validation_failed",
            "feed",
            "/advisories",
            {
                "ecosystem": "heron",
                "package": "library",
                "advisory_id": "invalid",
                "day": 1,
                "severity": 90,
                "likelihood": 1,
                "ranges": [{"introduced": "2.0.0", "fixed": "2"}],
            },
        )

    def test_yanks_and_scoped_freezes_reach_the_planner_snapshot(self):
        package = {"ecosystem": "heron", "package": "library"}
        for version in ("1", "2.0"):
            self.expect(
                201, "feed", "/releases", {**package, "version": version, "day": 0}
            )
        self.expect(
            201,
            "feed",
            "/advisories",
            {
                **package,
                "day": 0,
                "advisory_id": "A",
                "severity": 80,
                "likelihood": 15,
                "ranges": [{"introduced": None, "fixed": "2"}],
            },
        )
        for deployment_id in ("d:a", "d:b"):
            self.expect(
                200,
                "scanner",
                f"/deployments/{deployment_id}/scans",
                {
                    "day": 0,
                    "packages": [{**package, "version": "1.0"}],
                },
            )
        yank = {**package, "version": "2", "day": 1}
        result = self.expect(200, "feed", "/yanks", yank, key="yank-heron")
        self.assertEqual(result, {"yank": {**yank, "version": "2.0"}})
        self.assertEqual(
            self.ask("feed", "/yanks", yank, key="yank-heron"), (200, result)
        )
        self.error(409, "already_yanked", "feed", "/yanks", yank)
        self.error(409, "unknown_release", "feed", "/yanks", {**yank, "version": "3"})
        scan = self.expect(
            200,
            "scanner",
            "/deployments/d:b/scans",
            {
                "day": 2,
                "packages": [{**package, "version": "2.0.0"}],
            },
        )
        self.assertEqual(
            scan["deployment"]["packages"], [{**package, "version": "2.0.0"}]
        )
        freeze = {"deployment_id": "d:a", "day": 2, "from": 7, "until": 8}
        self.error(404, "not_found", "south", "/freezes", freeze)
        self.error(403, "forbidden", "feed", "/freezes", freeze)
        self.error(
            422, "validation_failed", "north", "/freezes", {**freeze, "until": 6}
        )
        self.assertEqual(
            self.expect(201, "north", "/freezes", freeze, key="own-freeze"),
            {"freeze": freeze},
        )
        self.assertEqual(
            self.ask("north", "/freezes", freeze, key="own-freeze"),
            (201, {"freeze": freeze}),
        )
        chooser = Mock(return_value=[])
        with patch.dict(
            sys.modules, {"planner": SimpleNamespace(choose_upgrades=chooser)}
        ):
            self.expect(201, "ops", "/plans", {"day": 7, "slots": 1})
        planner_input = chooser.call_args.kwargs
        self.assertEqual(planner_input["freezes"], [freeze])
        self.assertEqual(
            planner_input["releases"],
            [
                {
                    **package,
                    "version": "1",
                    "day": 0,
                    "yanked_day": None,
                    "requires": [],
                },
                {
                    **package,
                    "version": "2.0",
                    "day": 0,
                    "yanked_day": 1,
                    "requires": [],
                },
            ],
        )
        self.assertEqual(planner_input["exposures"][0]["ecosystem"], "heron")

    def test_stage_one_import_preserves_completed_response_bytes(self):
        fresh = self.expect(200, None, "/_test/export")
        fresh_state = json.loads(zlib.decompress(base64.b64decode(fresh["state"])))
        previous = {name: fresh_state.get(name, []) for name in LEGACY_TABLES}
        next(row for row in previous["deployments"] if row[0] == "d:a")[4] = "2"
        release = {"package": "library", "version": "1.0.0", "day": 1}
        release_key, plan_key = "legacy-release", "legacy-plan"
        plan_body = {"day": 7, "slots": 1}
        upgrades = [{"deployment_id": "d:a", "package": "library", "version": "2.0.0"}]
        old_release = json_text({"release": release})
        old_plan = json_text({"plan": {**plan_body, "upgrades": upgrades}})
        previous.update(
            clock=[[1, "9"]],
            releases=[["library", "1.0.0", "1"], ["library", "2.0.0", "1"]],
            running=[["d:a", "library", "1.0.0"]],
            advisories=[
                [
                    "A",
                    "library",
                    '[{"introduced":null,"fixed":"2.0.0"}]',
                    90,
                    1,
                    "1",
                    "6",
                ]
            ],
            open_exposures=[["d:a", "A", "2", "9"]],
            history=[
                [
                    1,
                    "d:a",
                    "scan",
                    json_text(
                        {
                            "day": 2,
                            "packages": [{"package": "library", "version": "1.0.0"}],
                        }
                    ),
                ],
                [2, "d:a", "change", json_text({"day": 4, "criticality": 4})],
                [3, "d:a", "change", json_text({"day": 9, "criticality": 2})],
            ],
            plans=[["7", 1, json_text(upgrades)]],
            responses=[
                [
                    "feed",
                    "",
                    fingerprint(release_key),
                    "/releases",
                    fingerprint(json_text(release)),
                    201,
                    old_release,
                ],
                [
                    "ops",
                    "",
                    fingerprint(plan_key),
                    "/plans",
                    fingerprint(json_text(plan_body)),
                    201,
                    old_plan,
                ],
            ],
        )
        encoded = json_text(previous)
        imported = {
            "format": LEGACY_FORMAT,
            "sha256": fingerprint(encoded),
            "state": base64.b64encode(zlib.compress(encoded.encode())).decode(),
        }
        self.assertEqual(self.service.ask("/_test/import", imported), (204, None))
        for role, path, body, key, response in (
            ("feed", "/releases", release, release_key, old_release),
            ("ops", "/plans", plan_body, plan_key, old_plan),
        ):
            self.assertEqual(
                self.service.ask(
                    path, body, bearer=self.bearers[role], key=key, raw=True
                ),
                (201, response.encode()),
            )
        shown = self.expect(200, "north", "/exposures?ecosystem=plain")["exposures"]
        self.assertEqual(
            (shown[0]["ecosystem"], shown[0]["version"], shown[0]["fix_by"]),
            ("plain", "1.0.0", 9),
        )
        self.assertEqual(self.expect(200, "ops", "/summary")["day"], 9)
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=3")["risk"], 180)
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=5")["risk"], 360)
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=6")["risk"], 3600)
        self.assertEqual(
            self.expect(200, "north", "/exposures?as_of=3")["exposures"][0]["via"],
            ["library"],
        )
        self.error(409, "already_released", "feed", "/releases", {**release, "day": 9})

    def test_requirements_use_canonical_installed_releases_and_top_level_paths(self):
        def requirement(package, floor=None, cap=None):
            return {"package": package, "range": {"introduced": floor, "fixed": cap}}

        def released(package, version="1.0.0", **fields):
            return {
                "ecosystem": "wren",
                "package": package,
                "version": version,
                "day": 0,
                **fields,
            }

        body = released(
            "api",
            "1.0.0+released",
            requires=[requirement("library", "9.0.0"), requirement("helper")],
        )
        self.assertEqual(self.expect(201, "feed", "/releases", body), {"release": body})
        for malformed in (
            [requirement("bad", "1.0.0+one", "1.0.0+two")],
            [requirement("api")],
            [requirement("library"), requirement("library")],
            [requirement(f"pkg{index}") for index in range(11)],
            [{"package": "library", "range": {"introduced": None}}],
            [{**requirement("library"), "ecosystem": "heron"}],
        ):
            self.error(
                422,
                "validation_failed",
                "feed",
                "/releases",
                {**body, "requires": malformed},
            )
        self.error(422, "validation_failed", "feed", "/yanks", body)
        for release in (
            released("helper", requires=[requirement("library")]),
            released("worker", requires=[requirement("library")]),
            released("library"),
            released("ring-a", requires=[requirement("ring-b")]),
            released("ring-b", requires=[requirement("ring-a")]),
            released("api", "2.0.0"),
        ):
            self.expect(201, "feed", "/releases", release)
        for package in ("library", "ring-a"):
            self.expect(
                201,
                "feed",
                "/advisories",
                {
                    "ecosystem": "wren",
                    "package": package,
                    "advisory_id": package,
                    "day": 1,
                    "severity": 90,
                    "likelihood": 1,
                    "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                },
            )

        def scan(versions, day):
            self.expect(
                200,
                "scanner",
                "/deployments/d:a/scans",
                {
                    "day": day,
                    "packages": [
                        {"ecosystem": "wren", "package": package, "version": version}
                        for package, version in versions.items()
                    ],
                },
            )

        packages = dict.fromkeys(
            ("helper", "worker", "library", "ring-a", "ring-b"), "1.0.0"
        )
        scan({**packages, "api": "1.0.0+inventory"}, 1)
        self.expect(
            200,
            "feed",
            "/yanks",
            {"ecosystem": "wren", "package": "api", "version": "1.0.0", "day": 2},
        )
        first = self.expect(200, "north", "/exposures?ecosystem=wren")["exposures"]
        self.assertEqual(
            [(row["package"], row["via"]) for row in first],
            [("library", ["api", "worker"]), ("ring-a", [])],
        )
        scan({"library": "1.0.0+latest", "api": "2.0.0"}, 3)
        current = self.expect(200, "north", "/exposures")["exposures"]
        self.assertEqual(
            [(row["version"], row["via"]) for row in current],
            [("1.0.0+latest", ["library"])],
        )
        past = self.expect(
            200,
            "north",
            "/exposures?as_of=2&deployment_id=d:a&ecosystem=wren&limit=1&after=d:a%2Flibrary",
        )
        self.assertEqual(past, {"exposures": [first[1]], "has_more": False})
        self.assertEqual(
            self.expect(200, "north", "/exposures?as_of=2")["exposures"], first
        )

    def test_history_uses_end_of_day_intervals_and_survives_restart_and_transfer(self):
        for version in ("1.0.0", "1.9.0", "1.10.0"):
            self.release(version)
        self.publish("A", 95, 1)
        self.scan("d:a", "1.0.0", 2)
        self.scan("d:a", "1.9.0", 2)
        self.expect(
            200, "ops", "/deployments/d:a/changes", {"day": 3, "criticality": 3}
        )
        self.expect(200, "ops", "/deployments/d:a/changes", {"day": 3, "windows": [4]})
        self.expect(200, "feed", "/advisories/A/exploited", {"day": 4})
        self.scan("d:a", "1.10.0", 14)
        self.scan("d:a", "1.0.0", 14)
        self.scan("d:a", "1.10.0", 14)
        self.scan("d:a", "1.0.0", 20)
        self.error(422, "validation_failed", "ops", "/summary?as_of=21")
        self.error(422, "validation_failed", "ops", "/summary?as_of=1&as_of=2")
        self.error(404, "not_found", "south", "/deployments/d:a?as_of=-1")
        for query, expected in (
            ("limit=0&as_of=-1", "limit"),
            ("after=x&as_of=-1", "after"),
        ):
            error = self.expect(422, "ops", f"/exposures?{query}")["error"]
            self.assertIn(expected, error["message"])

        for day, count, overdue, exploited, risk in (
            (0, 0, 0, 0, 0),
            (2, 1, 0, 0, 190),
            (3, 1, 0, 0, 285),
            (4, 1, 0, 1, 2850),
            (9, 1, 0, 1, 2850),
            (10, 1, 1, 1, 14250),
            (14, 0, 0, 0, 0),
            (19, 0, 0, 0, 0),
            (20, 1, 0, 1, 2850),
        ):
            self.assertEqual(
                self.expect(200, "ops", f"/summary?as_of={day}"),
                {
                    "day": day,
                    "open_exposures": count,
                    "overdue": overdue,
                    "exploited_open": exploited,
                    "risk": risk,
                },
            )
            rows = self.expect(200, "north", f"/exposures?as_of={day}")["exposures"]
            self.assertEqual(len(rows), count)
            if rows:
                self.assertEqual(
                    (rows[0]["exploited"], rows[0]["overdue"]),
                    (bool(exploited), bool(overdue)),
                )
                self.assertEqual(rows[0]["opened_day"], 20 if day == 20 else 2)

        path = "/deployments/d:a?as_of=3"
        answer = self.expect(200, "north", path)
        deployment = answer["deployment"]
        self.assertEqual(
            (
                deployment["criticality"],
                deployment["windows"],
                deployment["last_scan_day"],
            ),
            (3, [4], 2),
        )
        self.assertEqual(
            deployment["packages"],
            [{"ecosystem": "plain", "package": "library", "version": "1.9.0"}],
        )
        self.assertIsNone(
            self.expect(200, "north", "/deployments/d:a?as_of=0")["deployment"][
                "last_scan_day"
            ]
        )
        snapshot = self.expect(200, None, "/_test/export")
        self.service.close()
        self.service = RunningService(self.path)
        self.assertEqual(self.expect(200, "north", path), answer)
        self.assertEqual(self.service.ask("/_test/import", snapshot), (204, None))
        self.assertEqual(self.expect(200, "north", path), answer)
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=10")["risk"], 14250)

    def test_late_scan_changes_history_after_the_knowledge_cutoff(self):
        self.release("1.0.0")
        self.release("1.10.0")
        self.scan("d:a", "1.0.0", 2)
        self.publish("A", 95, 3)
        self.publish("B", 75, 4)
        self.scan("d:a", "1.0.0", 10)
        path = "/deployments/d:a/scans"
        self.error(
            409,
            "unknown_release",
            "scanner",
            path,
            {"day": 30, "packages": [{"package": "library", "version": "9.0.0"}]},
        )
        self.expect(
            200, "ops", "/deployments/d:a/changes", {"day": 20, "criticality": 4}
        )
        self.error(409, "stale_time", "scanner", path, {"day": 5, "packages": []})
        deployment = self.scan("d:a", "1.10.0", 6)["deployment"]
        self.assertEqual(deployment["last_scan_day"], 10)
        self.assertEqual(deployment["packages"][0]["version"], "1.0.0")
        self.assertEqual(
            self.expect(200, "ops", "/exposures?as_of=7"),
            {"exposures": [], "has_more": False},
        )
        original = self.expect(200, "ops", "/exposures?as_of=10&known=10")["exposures"]
        revised = self.expect(200, "ops", "/exposures?as_of=10")["exposures"]
        self.assertEqual([row["opened_day"] for row in original], [3, 4])
        self.assertEqual([row["opened_day"] for row in revised], [10, 10])
        self.assertEqual(
            self.expect(200, "ops", "/summary?as_of=7&known=19")["risk"], 340
        )
        self.assertEqual(
            self.expect(200, "ops", "/summary?as_of=7&known=20")["risk"], 0
        )
        self.assertEqual(self.expect(200, "ops", "/summary")["day"], 20)
        self.assertEqual(
            self.expect(200, "ops", "/deployments/d:a?as_of=7")["deployment"][
                "packages"
            ][0]["version"],
            "1.10.0",
        )
        for query in (
            "known=20",
            "as_of=6&known=5",
            "as_of=6&known=21",
            "as_of=6&known=20&known=20",
        ):
            self.error(422, "validation_failed", "ops", f"/summary?{query}")
        snapshot = self.expect(200, None, "/_test/export")
        self.service.close()
        self.service = RunningService(self.path)
        for _ in range(2):
            self.assertEqual(
                self.expect(200, "ops", "/exposures?as_of=10&known=10")["exposures"],
                original,
            )
            self.assertEqual(
                self.expect(200, "ops", "/exposures?as_of=10")["exposures"], revised
            )
            self.assertEqual(self.service.ask("/_test/import", snapshot), (204, None))

    def test_advisory_revisions_and_same_day_close_reopen(self):
        self.release("1.0.0")
        self.release("1.10.0")
        self.scan("d:a", "1.0.0", 2)
        advisory = self.publish("A", 95, 3)["advisory"]
        self.assertEqual(
            (advisory["amended_day"], advisory["withdrawn_day"]), (None, None)
        )
        amended = self.expect(
            200, "feed", "/advisories/A/amendments", {"day": 4, "severity": 75}
        )
        self.assertEqual(amended["advisory"]["amended_day"], 4)
        original = self.expect(200, "ops", "/exposures?as_of=3")["exposures"][0]
        updated = self.expect(200, "ops", "/exposures")["exposures"][0]
        self.assertEqual(
            (original["fix_by"], updated["fix_by"], updated["opened_day"]), (10, 33, 3)
        )
        self.expect(
            200,
            "feed",
            "/advisories/A/amendments",
            {"day": 5, "ranges": [{"introduced": "1.10.0", "fixed": None}]},
        )
        self.scan("d:a", "1.10.0", 5)
        reopened = self.expect(200, "ops", "/exposures")["exposures"][0]
        self.assertEqual((reopened["opened_day"], reopened["fix_by"]), (5, 35))
        self.expect(
            200, "ops", "/deployments/d:a/changes", {"day": 7, "criticality": 4}
        )
        self.scan("d:a", "1.10.0", 5)
        self.assertEqual(
            self.expect(200, "ops", "/exposures?as_of=5")["exposures"], [reopened]
        )
        path, request = "/advisories/A/withdrawal", {"day": 8}
        first = self.expect(200, "feed", path, request, key="withdraw")
        self.assertEqual(first["advisory"]["withdrawn_day"], 8)
        self.assertEqual(self.expect(200, "feed", path, request, key="withdraw"), first)
        self.assertEqual(self.expect(200, "ops", "/exposures")["exposures"], [])
        self.assertEqual(
            self.expect(200, "ops", "/exposures?as_of=7")["exposures"], [reopened]
        )
        self.error(409, "withdrawn", "feed", path, request)
        self.error(409, "withdrawn", "feed", "/advisories/A/exploited", {"day": 8})
        self.error(
            409,
            "withdrawn",
            "feed",
            "/advisories/A/amendments",
            {"day": 8, "severity": 80},
        )

    def test_late_scan_catalog_refreshes_during_an_advisory_write_batch(self):
        self.publish("A", 90, 1)
        packages = (("plain", "library"),)
        state = self.service.server.state
        with state.transaction(write=True) as db, timeline.repair_batch():
            initial = timeline.read_repair_catalog(db, 1, packages)
            self.assertEqual(initial[0][0][3:5], (90, False))

            timeline.record_accepted_order(db, 2, 1)
            advisory = store.advisory_by_id(db, "A", None)
            store.amend_advisory(db, {"day": 2, "severity": 65}, advisory)
            after_amendment = timeline.read_repair_catalog(db, 1, packages)
            self.assertEqual(after_amendment[0][0][3:5], (65, False))
            self.assertEqual(after_amendment[2]["A"][0][0][0], 2)

            timeline.record_accepted_order(db, 2, 2)
            advisory = store.advisory_by_id(db, "A", None)
            store.mark_exploited(db, {"day": 2, "since": 1}, advisory)
            after_flag = timeline.read_repair_catalog(db, 1, packages)
            self.assertEqual(after_flag[0][0][3:5], (65, True))

    def test_late_flag_and_risk_acceptance_cover_the_read_day(self):
        self.release("1.0.0")
        self.release("1.10.0")
        self.scan("d:a", "1.0.0", 1)
        self.publish("A", 95, 2)
        flag = "/advisories/A/exploited"
        self.error(422, "validation_failed", "feed", flag, {"day": 9, "since": True})
        self.error(409, "before_publication", "feed", flag, {"day": 9, "since": 1})
        request = {"deployment_id": "d:a", "advisory_id": "A", "day": 12, "until": 16}
        self.error(404, "not_found", "south", "/acceptances", request)
        self.error(
            409,
            "not_exposed",
            "north",
            "/acceptances",
            {**request, "advisory_id": "absent"},
        )
        self.assertEqual(
            self.expect(201, "north", "/acceptances", request, key="accept"),
            {
                "acceptance": {
                    "deployment_id": "d:a",
                    "advisory_id": "A",
                    "from": 12,
                    "until": 16,
                }
            },
        )
        self.expect(201, "ops", "/acceptances", {**request, "day": 13, "until": 14})
        advisory = self.expect(200, "feed", flag, {"day": 15, "since": 8})["advisory"]
        self.assertEqual(advisory["exploited_day"], 8)
        chooser = Mock(
            return_value=[
                {
                    "deployment_id": "d:a",
                    "ecosystem": "plain",
                    "package": "library",
                    "version": "1.10.0",
                }
            ]
        )
        before = self.expect(200, "ops", "/deployments/d:a")
        with patch.dict(
            sys.modules, {"planner": SimpleNamespace(choose_upgrades=chooser)}
        ):
            self.expect(201, "ops", "/plans", {"day": 15, "slots": 1})
        snapshot = chooser.call_args.kwargs
        facts = snapshot["advisories"][0]
        self.assertEqual(
            (facts["exploited_day"], facts["exploited_observed_day"]), (8, 15)
        )
        self.assertEqual(snapshot["exposures"][0]["accepted_until"], 16)
        self.assertEqual(self.expect(200, "ops", "/deployments/d:a"), before)
        former = self.expect(200, "ops", "/summary?as_of=10&known=14")
        newer = self.expect(200, "ops", "/summary?as_of=10&known=15")
        self.assertEqual((former["risk"], former["exploited_open"]), (950, 0))
        self.assertEqual((newer["risk"], newer["exploited_open"]), (9500, 1))
        current = self.expect(200, "ops", "/summary")
        self.assertEqual(
            current,
            {
                "day": 15,
                "open_exposures": 1,
                "overdue": 0,
                "exploited_open": 1,
                "risk": 0,
            },
        )
        view = self.expect(200, "ops", "/exposures?as_of=12")["exposures"][0]
        self.assertEqual((view["accepted_until"], view["overdue"]), (16, False))
        self.expect(
            200, "ops", "/deployments/d:a/changes", {"day": 17, "criticality": 3}
        )
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=16")["risk"], 0)
        self.assertEqual(self.expect(200, "ops", "/summary")["risk"], 14250)
        self.expect(201, "north", "/acceptances", request, key="accept")
        expired = self.expect(200, "ops", "/exposures")["exposures"][0]
        self.assertEqual((expired["accepted_until"], expired["overdue"]), (None, True))

    def test_stage_three_import_preserves_as_of_and_adds_two_import_floors(self):
        self.release("1.0.0")
        self.scan("d:a", "1.0.0", 2)
        self.publish("A", 95, 3)
        self.expect(
            200, "ops", "/deployments/d:a/changes", {"day": 9, "criticality": 3}
        )
        native = self.expect(200, None, "/_test/export")
        state = json.loads(zlib.decompress(base64.b64decode(native["state"])))
        previous = {name: state.get(name, []) for name in STAGE_3_TABLES}
        previous["advisories"] = [row[:8] for row in previous["advisories"]]
        previous["history"] = [row[:-1] for row in previous["history"]]
        legacy = {
            "format": STAGE_3_FORMAT,
            "sha256": fingerprint(json_text(previous)),
            "state": previous,
        }
        self.assertEqual(self.service.ask("/_test/import", legacy), (204, None))
        self.assertEqual(self.expect(200, "ops", "/summary?as_of=3")["risk"], 190)
        self.error(422, "validation_failed", "ops", "/summary?as_of=3&known=8")
        self.assertEqual(
            self.expect(200, "ops", "/summary?as_of=3&known=9")["risk"], 190
        )
        self.error(
            409,
            "stale_time",
            "scanner",
            "/deployments/d:a/scans",
            {"day": 8, "packages": []},
        )
        self.scan("d:a", None, 9)
        self.assertEqual(self.expect(200, "ops", "/summary")["open_exposures"], 0)
        roundtrip = self.expect(200, None, "/_test/export")
        self.assertEqual(self.service.ask("/_test/import", roundtrip), (204, None))
        self.error(422, "validation_failed", "ops", "/summary?as_of=3&known=8")
        self.error(
            409,
            "stale_time",
            "scanner",
            "/deployments/d:a/scans",
            {"day": 8, "packages": []},
        )

    def test_stage_two_import_preserves_history_floor_and_completed_response_bytes(
        self,
    ):
        body = {"ecosystem": "heron", "package": "library", "version": "1.0", "day": 8}
        self.expect(201, "feed", "/releases", body, key="old-heron")
        self.expect(
            200,
            "scanner",
            "/deployments/d:a/scans",
            {
                "day": 8,
                "packages": [
                    {
                        "ecosystem": "heron",
                        "package": "library",
                        "version": "1",
                    }
                ],
            },
        )
        native = self.expect(200, None, "/_test/export")
        state = json.loads(zlib.decompress(base64.b64decode(native["state"])))
        previous = {name: state.get(name, []) for name in STAGE_2_TABLES}
        previous["releases"] = [row[:-1] for row in previous["releases"]]
        previous["history"] = [row[:-1] for row in previous["history"]]
        response = json_text({"release": body})
        for row in previous["responses"]:
            if row[3] == "/releases":
                row[6] = response
        encoded = json_text(previous)
        legacy = {
            "format": STAGE_2_FORMAT,
            "sha256": fingerprint(encoded),
            "state": previous,
        }
        self.assertEqual(self.service.ask("/_test/import", legacy), (204, None))

        def check_transfer():
            for endpoint in ("/summary", "/exposures", "/deployments/d:a"):
                self.error(422, "validation_failed", "ops", f"{endpoint}?as_of=7")
            self.assertEqual(
                self.expect(200, "north", "/deployments/d:a?as_of=8")["deployment"][
                    "packages"
                ],
                [
                    {"ecosystem": "heron", "package": "library", "version": "1"},
                ],
            )
            self.assertEqual(
                self.service.ask(
                    "/releases",
                    body,
                    bearer=self.bearers["feed"],
                    key="old-heron",
                    raw=True,
                ),
                (201, response.encode()),
            )

        check_transfer()
        self.expect(201, "feed", "/releases", {**body, "version": "2", "day": 12})
        snapshot = self.expect(200, None, "/_test/export")
        self.assertEqual(self.service.ask("/_test/import", snapshot), (204, None))
        check_transfer()


if __name__ == "__main__":
    unittest.main()
