"""Tests for Stage 1 HTTP behavior and durable state transfer."""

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

from app import ExposureServer
from store import Store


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

    def ask(self, path, body=None, *, bearer=None, key=None, method=None):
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
                        "package": "library",
                        "version": "1.9.0",
                        "opened_day": 2,
                        "fix_by": 9,
                        "exploited": True,
                        "overdue": True,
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
        self.assertTrue(all(reply == (201, {"release": body}) for reply in replies))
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
        upgrade = {"deployment_id": "d:a", "package": "library", "version": "1.10.0"}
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
        self.assertEqual(snapshot["exposures"], [exposure])
        self.assertEqual(
            self.expect(200, "ops", "/deployments/d:a")["deployment"], running
        )
        self.assertEqual(self.expect(200, "ops", "/exposures")["exposures"], [exposure])
        self.scan("d:a", "1.10.0", 9)
        self.assertEqual(self.expect(200, "ops", "/exposures")["exposures"], [])


if __name__ == "__main__":
    unittest.main()
