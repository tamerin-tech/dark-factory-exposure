import base64
import hashlib
import http.client
import json
import tempfile
import unittest
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier, Thread
from unittest.mock import patch

from core import Service
from server import ExposureServer
from storage import LEGACY_FORMAT, Store, encode


def fixture_token(caller):
    return f"fixture/{caller}"


def reset_data():
    return {
        "teams": [
            {"team_id": team, "token": fixture_token(team)} for team in ("red", "blue")
        ],
        "deployments": [
            {
                "deployment_id": deployment,
                "team_id": team,
                "criticality": 3,
                "windows": [0, 2, 6],
            }
            for deployment, team in (("d.b", "blue"), ("d.a", "red"))
        ],
        **{f"{role}_token": fixture_token(role) for role in ("feed", "scanner", "ops")},
    }


class ServiceTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.filename = Path(directory) / "state.db"
        self.start()
        self.addCleanup(self.stop)
        self.assertEqual(
            self.request("POST", "/_test/reset", body=reset_data()), (204, None)
        )

    def start(self):
        self.service = Service(self.filename)
        self.server = ExposureServer(("127.0.0.1", 0), self.service)
        self.port = self.server.server_address[1]
        self.thread = Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}
        )
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.service.store.db.close()

    def request(self, method, path, caller=None, body=None, key=None, *, raw=False):
        headers = {}
        if caller is not None:
            headers["Authorization"] = f"Bearer {fixture_token(caller)}"
        if key is not None:
            headers["Idempotency-Key"] = key
        data = (
            body
            if isinstance(body, bytes) or body is None
            else json.dumps(body).encode()
        )
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            payload = response.read()
            if raw:
                return response.status, payload
            return response.status, json.loads(payload) if payload else None
        finally:
            connection.close()

    def release(self, version, day=0, package="lib-a", **fields):
        body = {"package": package, "version": version, "day": day, **fields}
        return self.request(
            "POST", "/releases", "feed", body, f"release/{package}/{version}"
        )

    def advisory(self, advisory_id, day=0, severity=90, fixed="1.10.0"):
        body = {
            "advisory_id": advisory_id,
            "package": "lib-a",
            "ranges": [{"introduced": "1.0.0", "fixed": fixed}],
            "severity": severity,
            "likelihood": 1000,
            "day": day,
        }
        return self.request(
            "POST", "/advisories", "feed", body, f"advisory/{advisory_id}"
        )

    def scan(self, day, version, deployment="d.a", key=None, caller="scanner"):
        packages = [] if version is None else [{"package": "lib-a", "version": version}]
        return self.request(
            "POST",
            f"/deployments/{deployment}/scans",
            caller,
            {"day": day, "packages": packages},
            key or f"scan/{deployment}/{day}",
        )

    def assert_error(self, result, status, code):
        actual_status, body = result
        self.assertEqual(actual_status, status)
        self.assertEqual(body["error"]["code"], code)
        self.assertTrue(body["error"]["message"])

    def test_precedence_and_strict_bodies(self):
        path = "/deployments/no-such-deployment/scans"
        self.assert_error(self.request("POST", path, body=b"{"), 401, "unauthenticated")
        self.assert_error(self.request("POST", path, "feed", b"{"), 403, "forbidden")
        self.assert_error(self.request("POST", path, "scanner", b"{"), 404, "not_found")
        self.assert_error(
            self.request("GET", "/deployments/d.b", "red"), 404, "not_found"
        )
        self.assert_error(
            self.request("GET", "/advisories/missing", "red"), 403, "forbidden"
        )
        self.assertEqual(self.release("1.0.0", 7)[0], 201)
        for day in (True, 1.5, -1, "7"):
            with self.subTest(day=day):
                result = self.request(
                    "POST",
                    "/releases",
                    "feed",
                    {
                        "day": day,
                        "package": "lib-a",
                        "version": "1.0.1",
                    },
                    "bad-day",
                )
                self.assert_error(result, 422, "validation_failed")
        for version in ("01.0.0", "1.0.0\n", "1.0.1000000000", "1.0.0-beta", "1.0.٠"):
            with self.subTest(version=version):
                result = self.request(
                    "POST",
                    "/releases",
                    "feed",
                    {
                        "day": 7,
                        "package": "lib-a",
                        "version": version,
                    },
                    "bad-version",
                )
                self.assert_error(result, 422, "validation_failed")
        self.assert_error(
            self.request(
                "POST",
                "/deployments/d.a/scans",
                "scanner",
                {
                    "day": 2,
                    "packages": [
                        {"package": "unknown", "version": "0.0.0", "extra": 0}
                    ],
                },
                "nested",
            ),
            422,
            "validation_failed",
        )
        self.assert_error(
            self.request(
                "POST",
                "/releases",
                "feed",
                {
                    "day": 2,
                    "package": "lib-a",
                    "version": "1.0.0",
                },
                "stale",
            ),
            409,
            "stale_time",
        )
        self.assert_error(
            self.request(
                "POST",
                "/plans",
                "ops",
                b'{"day":7,"day":7,"slots":0}',
                "duplicate-key",
            ),
            422,
            "validation_failed",
        )
        self.assert_error(
            self.request(
                "POST",
                "/plans",
                "ops",
                {"day": 7, "slots": 0},
                "a" * 201,
            ),
            422,
            "validation_failed",
        )
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["day"], 7)

    def test_exposure_lifecycle_weight_and_fixed_boundary(self):
        for version in ("1.0.0", "1.9.0", "1.10.0"):
            self.assertEqual(self.release(version)[0], 201)
        self.assertEqual(self.advisory("A-first", severity=70)[0], 201)
        self.assertEqual(self.scan(2, "1.0.0")[0], 200)
        self.assertEqual(self.advisory("A-late", 3)[0], 201)
        self.assertEqual(self.scan(4, "1.9.0")[0], 200)

        _, body = self.request("GET", "/exposures?limit=1", "red")
        self.assertEqual(
            body,
            {
                "exposures": [
                    {
                        "deployment_id": "d.a",
                        "advisory_id": "A-first",
                        "ecosystem": "plain",
                        "package": "lib-a",
                        "version": "1.9.0",
                        "opened_day": 2,
                        "fix_by": 32,
                        "exploited": False,
                        "overdue": False,
                        "accepted_until": None,
                        "via": ["lib-a"],
                    }
                ],
                "has_more": True,
            },
        )
        _, page = self.request("GET", "/exposures?after=d.a%2FA-first", "red")
        self.assertEqual(page["exposures"][0]["fix_by"], 10)
        self.assertFalse(page["has_more"])
        self.assertEqual(self.request("GET", "/exposures", "blue")[1]["exposures"], [])
        self.assert_error(
            self.request("GET", "/exposures?deployment_id=d.b&limit=0", "red"),
            404,
            "not_found",
        )

        self.assertEqual(
            self.request(
                "POST",
                "/advisories/A-late/exploited",
                "feed",
                {"day": 5},
                "exploited",
            )[0],
            200,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/deployments/d.a/changes",
                "ops",
                {
                    "day": 10,
                    "criticality": 5,
                    "windows": [1, 4],
                },
                "change",
            )[0],
            200,
        )
        self.assertEqual(
            self.request("GET", "/summary", "ops")[1],
            {
                "day": 10,
                "open_exposures": 2,
                "overdue": 0,
                "exploited_open": 1,
                "risk": 4850,
            },
        )
        self.assertEqual(self.release("2.0.0", day=11)[0], 201)
        self.assertEqual(
            self.request("GET", "/summary", "ops")[1],
            {
                "day": 11,
                "open_exposures": 2,
                "overdue": 1,
                "exploited_open": 1,
                "risk": 22850,
            },
        )
        self.assertEqual(self.scan(11, "1.10.0")[0], 200)
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["open_exposures"], 0)
        self.stop()
        self.start()
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["open_exposures"], 0)
        self.assertEqual(self.scan(12, "1.0.0")[0], 200)
        _, body = self.request("GET", "/exposures", "ops")
        self.assertEqual([row["opened_day"] for row in body["exposures"]], [12, 12])
        self.assertEqual([row["fix_by"] for row in body["exposures"]], [42, 19])
        self.assertTrue(body["exposures"][1]["exploited"])

        large_day = 2**80 + 71
        self.assertEqual(self.release("3.0.0", large_day)[0], 201)
        summary = {
            "day": large_day,
            "open_exposures": 2,
            "overdue": 2,
            "exploited_open": 1,
            "risk": 24250,
        }
        self.assertEqual(self.request("GET", "/summary", "ops"), (200, summary))
        self.stop()
        self.start()
        self.assertEqual(self.request("GET", "/summary", "ops"), (200, summary))

    def test_all_mutations_require_valid_key_bounds(self):
        self.release("1.0.0")
        self.advisory("A")
        day = {"day": 0}
        operations = (
            ("/releases", "feed", {**day, "package": "lib-a", "version": "1.1.0"}, 201),
            (
                "/advisories",
                "feed",
                {
                    **day,
                    "advisory_id": "B",
                    "package": "lib-a",
                    "ranges": [{"introduced": None, "fixed": None}],
                    "severity": 0,
                    "likelihood": 0,
                },
                201,
            ),
            ("/advisories/A/exploited", "feed", day, 200),
            ("/deployments/d.a/scans", "scanner", {**day, "packages": []}, 200),
            ("/deployments/d.a/changes", "ops", {**day, "criticality": 5}, 200),
            ("/plans", "ops", {**day, "slots": 0}, 201),
            (
                "/tokens",
                "ops",
                {**day, "team_id": "red", "token": fixture_token("next")},
                200,
            ),
        )
        for index, (path, caller, body, expected) in enumerate(operations):
            with self.subTest(path=path):
                for key in (None, "", "a" * 201):
                    result = self.request("POST", path, caller, body, key)
                    self.assert_error(result, 422, "validation_failed")
                key = chr(ord("a") + index) * 200
                self.assertEqual(
                    self.request("POST", path, caller, body, key)[0], expected
                )

    def test_keyed_missing_advisory_remains_a_refusal_after_publication(self):
        path = "/advisories/A-later/exploited"
        request = {"day": 0}
        refusal = self.request("POST", path, "feed", request, "missing-advisory")
        self.assert_error(refusal, 404, "not_found")
        reused = self.request("POST", path, "feed", {"day": 7}, "missing-advisory")
        self.assert_error(reused, 404, "not_found")
        self.assertEqual(self.advisory("A-later", day=1)[0], 201)
        self.assertEqual(
            self.request("POST", path, "feed", request, "missing-advisory"), refusal
        )
        self.assert_error(
            self.request("POST", path, "feed", {"day": 7}, "missing-advisory"),
            409,
            "idempotency_key_reuse",
        )
        self.assertEqual(
            self.request("GET", "/advisories/A-later", "ops")[1]["advisory"][
                "exploited_day"
            ],
            None,
        )
        self.assertEqual(
            self.request("POST", path, "feed", {"day": 1}, "valid-advisory")[0], 200
        )

    def test_replayed_response_cache_is_replaced_on_reset_and_import(self):
        first_body = {"day": 0, "package": "lib-a", "version": "1.0.0"}
        second_body = {**first_body, "version": "2.0.0"}

        def publish(body):
            return self.request("POST", "/releases", "feed", body, "reused", raw=True)

        first = publish(first_body)
        self.assertEqual(first[0], 201)
        self.assertEqual(publish(first_body), first)
        _, snapshot = self.request("GET", "/_test/export")

        self.assertEqual(
            self.request("POST", "/_test/reset", body=reset_data()), (204, None)
        )
        second = publish(second_body)
        self.assertEqual(second[0], 201)
        self.assertEqual(publish(second_body), second)

        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        self.assertEqual(publish(first_body), first)

    def test_replays_refusals_across_rotation_restart_and_import(self):
        refusal = self.scan(4, "1.0.0", key="remember-failure")
        self.assert_error(refusal, 409, "unknown_release")
        self.assertEqual(self.release("1.0.0", 5)[0], 201)
        self.assertEqual(self.scan(5, "1.0.0")[0], 200)
        replacement = {"role": "scanner", "token": fixture_token("next-scan"), "day": 5}
        self.assertEqual(
            self.request("POST", "/tokens", "ops", replacement, "rotate"),
            (200, {"token": {"role": "scanner", "day": 5}}),
        )
        self.assert_error(self.scan(5, None), 401, "unauthenticated")
        self.assertEqual(
            self.scan(4, "1.0.0", key="remember-failure", caller="next-scan"), refusal
        )
        self.assert_error(
            self.scan(4, "1.0.0", "d.b", "remember-failure", "next-scan"),
            409,
            "idempotency_key_reuse",
        )

        self.stop()
        self.start()
        self.assertEqual(
            self.scan(4, "1.0.0", key="remember-failure", caller="next-scan"), refusal
        )
        _, snapshot = self.request("GET", "/_test/export")
        original = self.filename
        self.stop()
        self.filename = original.with_name("restored.db")
        self.start()
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        self.assertEqual(
            self.scan(4, "1.0.0", key="remember-failure", caller="next-scan"), refusal
        )
        self.assert_error(
            self.request(
                "POST",
                "/tokens",
                "ops",
                {
                    **replacement,
                    "token": fixture_token("scanner"),
                },
                "retired",
            ),
            409,
            "token_taken",
        )
        bad_snapshot = {**snapshot, "sha256": "0" * 64}
        self.assert_error(
            self.request("POST", "/_test/import", body=bad_snapshot),
            422,
            "validation_failed",
        )
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["day"], 5)
        self.stop()
        self.start()
        self.assertEqual(
            self.scan(4, "1.0.0", key="remember-failure", caller="next-scan"), refusal
        )
        continued = self.scan(6, None, caller="next-scan")
        self.assertEqual(continued[0], 200)
        self.stop()
        self.filename = original
        self.start()
        self.assertEqual(self.scan(6, None, caller="next-scan"), continued)

    def test_reset_validation_preserves_previous_state(self):
        self.assertEqual(self.release("1.0.0", 88)[0], 201)
        config = reset_data()
        config["deployments"][0]["windows"] = [0, 0]
        self.assert_error(
            self.request("POST", "/_test/reset", body=config), 422, "validation_failed"
        )
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["day"], 88)

    def test_plan_has_day_specific_read_only_inputs(self):
        self.release("1.0.0")
        self.release("1.10.0")
        self.release("1.11.0")
        self.advisory("A")
        self.scan(0, "1.0.0")
        self.scan(0, "1.0.0", "d.b")
        self.assertEqual(
            self.request(
                "POST",
                "/yanks",
                "feed",
                {
                    "day": 0,
                    "package": "lib-a",
                    "version": "1.11.0",
                },
                "yank",
            )[0],
            200,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/freezes",
                "blue",
                {
                    "deployment_id": "d.b",
                    "day": 0,
                    "from": 14,
                    "until": 14,
                },
                "freeze",
            )[0],
            201,
        )
        upgrade = {
            "deployment_id": "d.a",
            "ecosystem": "plain",
            "package": "lib-a",
            "version": "1.10.0",
        }

        def choose(day, slots, deployments, releases, advisories, exposures, *, policy):
            self.assertEqual((day, slots, policy), (14, 1, "candidate"))
            self.assertEqual([row["deployment_id"] for row in deployments], ["d.a"])
            self.assertEqual(
                {row["version"]: row["yanked"] for row in releases},
                {"1.0.0": False, "1.10.0": False, "1.11.0": True},
            )
            self.assertTrue(all(row["requires"] == [] for row in releases))
            self.assertEqual(advisories[0]["exploited_day"], None)
            self.assertEqual(
                list(exposures),
                [
                    {
                        "deployment_id": "d.a",
                        "advisory_id": "A",
                        "ecosystem": "plain",
                        "package": "lib-a",
                        "version": "1.0.0",
                        "opened_day": 0,
                        "fix_by": 7,
                        "exploited": False,
                        "overdue": True,
                        "accepted_until": None,
                    }
                ],
            )
            return [upgrade]

        with patch("core.choose_upgrades", choose):
            self.assertEqual(
                self.request("POST", "/plans", "ops", {"day": 14, "slots": 1}, "plan"),
                (201, {"plan": {"day": 14, "slots": 1, "upgrades": [upgrade]}}),
            )
        self.assert_error(
            self.request("POST", "/plans", "ops", {"day": 14, "slots": 0}, "another"),
            409,
            "already_planned",
        )
        self.assertEqual(
            self.request("GET", "/deployments/d.a", "ops")[1]["deployment"]["packages"],
            [{"ecosystem": "plain", "package": "lib-a", "version": "1.0.0"}],
        )

    def test_planning_exposure_layouts_preserve_deployment_acceptances(self):
        self.release("1.0.0")
        self.advisory("A")
        deployments = ["d.a", "d.b"]
        for deployment in deployments:
            self.scan(0, "1.0.0", deployment)
        state = self.service.state

        def expect(accepted_until):
            exposures = state.planning_exposures(deployments, 10)
            rows = list(exposures)
            self.assertEqual(
                rows,
                [state.exposure(deployment, "A", 0, 10) for deployment in deployments],
            )
            self.assertEqual([row["accepted_until"] for row in rows], accepted_until)
            first, second = (group[1] for group in exposures.groups)
            self.assertEqual(first is second, accepted_until[0] == accepted_until[1])

        expect([None, None])
        result = self.request(
            "POST",
            "/acceptances",
            "red",
            {"day": 1, "deployment_id": "d.a", "advisory_id": "A", "until": 10},
            "accept-layout",
        )
        self.assertEqual(result[0], 201)
        expect([10, None])

    def test_candidate_receives_fleet_even_without_open_exposures(self):
        self.release("1.0.0")
        self.release("2.0.0")
        self.scan(0, "1.0.0")
        upgrade = {
            "deployment_id": "d.a",
            "ecosystem": "plain",
            "package": "lib-a",
            "version": "2.0.0",
        }

        def choose(day, slots, deployments, releases, advisories, exposures, *, policy):
            self.assertEqual((day, slots, policy), (0, 1, "candidate"))
            self.assertEqual(len(deployments), 2)
            self.assertEqual(len(releases), 2)
            self.assertEqual(list(exposures), [])
            return [upgrade]

        with patch("core.choose_upgrades", choose):
            self.assertEqual(
                self.request(
                    "POST", "/plans", "ops", {"day": 0, "slots": 1}, "preventive"
                ),
                (201, {"plan": {"day": 0, "slots": 1, "upgrades": [upgrade]}}),
            )

    def test_ecosystem_identity_and_original_version_text(self):
        heron = {"ecosystem": "heron", "package": "lib-a", "version": "1.0"}
        crane = {"ecosystem": "crane", "package": "lib-a", "version": "01.00"}
        for entry in (heron, crane):
            release = {**entry, "day": 1}
            self.assertEqual(
                self.request("POST", "/releases", "feed", release, entry["ecosystem"]),
                (201, {"release": {**release, "requires": []}}),
            )
        alias = {**heron, "version": "0!1.0.0", "day": 1}
        self.assert_error(
            self.request("POST", "/releases", "feed", alias, "duplicate"),
            409,
            "already_released",
        )
        self.assert_error(
            self.request(
                "POST", "/releases", "feed", {**alias, "ecosystem": []}, "bad"
            ),
            422,
            "validation_failed",
        )
        self.assertEqual(
            self.request("POST", "/yanks", "feed", alias, "yank"),
            (200, {"yank": {**heron, "day": 1}}),
        )
        self.assert_error(
            self.request("POST", "/yanks", "feed", alias, "another-yank"),
            409,
            "already_yanked",
        )
        running = {**heron, "version": "1"}
        scan = {"day": 1, "packages": [running, crane]}
        status, response = self.request(
            "POST", "/deployments/d.a/scans", "scanner", scan, "scan"
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["deployment"]["packages"], [crane, running])

        for ecosystem in ("crane", "heron"):
            advisory = {
                "day": 2,
                "advisory_id": f"A-{ecosystem}",
                "ecosystem": ecosystem,
                "package": "lib-a",
                "ranges": [{"introduced": None, "fixed": None}],
                "severity": 90,
                "likelihood": 1,
            }
            self.assertEqual(
                self.request("POST", "/advisories", "feed", advisory, f"A-{ecosystem}")[
                    0
                ],
                201,
            )
        status, page = self.request("GET", "/exposures?ecosystem=heron&limit=1", "ops")
        self.assertEqual(status, 200)
        self.assertFalse(page["has_more"])
        self.assertEqual(page["exposures"][0]["version"], "1")
        self.assertEqual(page["exposures"][0]["ecosystem"], "heron")
        self.assert_error(
            self.request("GET", "/exposures?ecosystem=unknown", "ops"),
            422,
            "validation_failed",
        )

    def test_freeze_authority_bounds_and_retry(self):
        freeze = {"deployment_id": "d.a", "day": 7, "from": 7, "until": 12}
        self.assert_error(
            self.request("POST", "/freezes", "scanner", b"{", "role"), 403, "forbidden"
        )
        self.assert_error(
            self.request("POST", "/freezes", "blue", freeze, "other"), 404, "not_found"
        )
        self.assert_error(
            self.request("POST", "/freezes", "red", {**freeze, "from": 6}, "from"),
            422,
            "validation_failed",
        )
        self.assert_error(
            self.request("POST", "/freezes", "red", {**freeze, "until": 0}, "until"),
            422,
            "validation_failed",
        )
        self.assertEqual(
            self.request("POST", "/freezes", "red", freeze, "own"),
            (201, {"freeze": freeze}),
        )
        self.assertEqual(self.release("1.0.0", 15)[0], 201)
        self.assertEqual(
            self.request("POST", "/freezes", "red", freeze, "own"),
            (201, {"freeze": freeze}),
        )
        self.assert_error(
            self.request("POST", "/freezes", "red", freeze, "late"), 409, "stale_time"
        )

    def test_late_scans_correct_event_time_and_preserve_known_prefix(self):
        self.release("1.0.0")
        self.release("2.0.0")
        self.assertEqual(self.scan(1, "1.0.0")[0], 200)
        self.advisory("A", day=2)
        self.assertEqual(self.scan(6, "2.0.0")[0], 200)
        self.assertEqual(self.scan(10, "1.0.0")[0], 200)
        self.assertEqual(
            self.request("POST", "/plans", "ops", {"day": 20, "slots": 0}, "advance")[
                0
            ],
            201,
        )

        def exposures(clock):
            status, result = self.request("GET", f"/exposures{clock}", "ops")
            self.assertEqual(status, 200)
            return result["exposures"]

        self.assertEqual(exposures("?as_of=8"), [])
        self.assertEqual(exposures("")[0]["opened_day"], 10)
        self.assert_error(self.scan(5, "1.0.0", key="too-old"), 409, "stale_time")
        late = self.scan(7, "1.0.0", key="late-vulnerable")
        self.assertEqual(late[0], 200)
        self.assertEqual(late[1]["deployment"]["last_scan_day"], 10)
        self.assertEqual(exposures("")[0]["opened_day"], 7)
        self.assertEqual(exposures("?as_of=8")[0]["opened_day"], 7)
        self.assertEqual(exposures("?as_of=8&known=19"), [])
        self.assertEqual(exposures("?as_of=10&known=19")[0]["opened_day"], 10)
        marked = self.request("GET", "/summary?as_of=8&known=20", "ops")
        self.assertEqual(
            marked,
            (
                200,
                {
                    "day": 8,
                    "open_exposures": 1,
                    "overdue": 0,
                    "exploited_open": 0,
                    "risk": 270,
                },
            ),
        )

        self.assertEqual(self.scan(10, "2.0.0", key="same-day-wins")[0], 200)
        self.assertEqual(exposures(""), [])
        self.assertEqual(exposures("?as_of=10&known=19")[0]["version"], "1.0.0")
        self.assertEqual(exposures("?as_of=10&known=20"), [])
        self.assertEqual(exposures("?as_of=8")[0]["opened_day"], 7)
        self.assertEqual(self.scan(7, "1.0.0", key="late-vulnerable"), late)
        self.assertEqual(self.scan(6, "2.0.0", key="fourteen")[0], 200)
        deployment = self.request("GET", "/deployments/d.a?as_of=8", "ops")[1][
            "deployment"
        ]
        self.assertEqual(
            (deployment["last_scan_day"], deployment["packages"][0]["version"]),
            (7, "1.0.0"),
        )
        self.release("3.0.0", 21)
        self.assertEqual(exposures("?as_of=20"), [])
        _, native = self.request("GET", "/_test/export")
        self.assertEqual(
            self.request("POST", "/_test/import", body=native), (204, None)
        )
        self.stop()
        self.start()
        self.assertEqual(exposures("?as_of=8&known=19"), [])
        self.assertEqual(exposures("?as_of=8")[0]["opened_day"], 7)
        self.assertEqual(exposures("?as_of=10&known=19")[0]["opened_day"], 10)
        self.assertEqual(exposures("?as_of=10&known=20"), [])
        for clock in (
            "?known=20",
            "?as_of=8&known=7",
            "?as_of=8&known=22",
            "?as_of=8&known=20&known=20",
        ):
            self.assert_error(
                self.request("GET", f"/summary{clock}", "ops"), 422, "validation_failed"
            )
            self.assert_error(
                self.request("GET", f"/exposures{clock}", "ops"),
                422,
                "validation_failed",
            )

    def test_advisory_revisions_exploit_facts_and_risk_acceptance(self):
        self.release("1.0.0")
        self.assertEqual(self.scan(1, "1.0.0")[0], 200)
        published = self.advisory("A", day=2, severity=70)
        self.assertIsNone(published[1]["advisory"]["amended_day"])
        self.assertIsNone(published[1]["advisory"]["withdrawn_day"])

        def feed(suffix, body, key):
            return self.request("POST", f"/advisories/A/{suffix}", "feed", body, key)

        def exposure(day, known=None):
            query = f"as_of={day}" if known is None else f"as_of={day}&known={known}"
            return self.request("GET", f"/exposures?{query}", "ops")[1]["exposures"][0]

        self.assert_error(
            feed("exploited", {"day": 5, "since": 1}, "early-claim"),
            409,
            "before_publication",
        )
        self.assert_error(
            feed("exploited", {"day": 5, "since": 6}, "future-claim"),
            422,
            "validation_failed",
        )
        self.assert_error(
            feed("amendments", {"day": 5}, "empty-amendment"), 422, "validation_failed"
        )
        self.assertEqual(
            feed("amendments", {"day": 6, "severity": 95}, "increase")[0], 200
        )
        self.assertEqual(exposure(5)["fix_by"], 32)
        self.assertEqual(exposure(6)["fix_by"], 9)
        self.assertEqual(exposure(6)["opened_day"], 2)

        accepted = {"deployment_id": "d.a", "advisory_id": "A", "day": 7, "until": 16}
        self.assert_error(
            self.request("POST", "/acceptances", "blue", accepted, "other-team"),
            404,
            "not_found",
        )
        self.assert_error(
            self.request(
                "POST",
                "/acceptances",
                "red",
                {**accepted, "advisory_id": "None"},
                "missing",
            ),
            409,
            "not_exposed",
        )
        acceptance = self.request(
            "POST", "/acceptances", "red", accepted, "first-acceptance"
        )
        self.assertEqual(
            acceptance,
            (
                201,
                {
                    "acceptance": {
                        "deployment_id": "d.a",
                        "advisory_id": "A",
                        "from": 7,
                        "until": 16,
                    }
                },
            ),
        )
        self.assertEqual(
            self.request(
                "POST",
                "/acceptances",
                "ops",
                {**accepted, "day": 8, "until": 12},
                "short",
            )[0],
            201,
        )
        self.assertEqual(exposure(8)["accepted_until"], 16)

        exclusion = [{"introduced": "2.0.0", "fixed": None}]
        inclusion = [{"introduced": None, "fixed": "2.0.0"}]
        self.assertEqual(
            feed("amendments", {"day": 9, "ranges": exclusion}, "exclude")[0], 200
        )
        self.assertEqual(
            feed("amendments", {"day": 9, "ranges": inclusion}, "include")[0], 200
        )
        self.assertEqual((exposure(9)["opened_day"], exposure(9)["fix_by"]), (9, 16))
        self.assertEqual(
            feed("exploited", {"day": 14, "since": 4}, "late-claim")[1]["advisory"][
                "exploited_day"
            ],
            4,
        )
        self.assertTrue(exposure(5)["exploited"])
        self.assertFalse(exposure(5, 13)["exploited"])
        self.assertTrue(exposure(5, 14)["exploited"])
        self.assertEqual(
            self.request("GET", "/summary", "ops")[1],
            {
                "day": 14,
                "open_exposures": 1,
                "overdue": 0,
                "exploited_open": 1,
                "risk": 0,
            },
        )

        self.release("3.0.0", 17)
        self.assertEqual(exposure(16)["accepted_until"], 16)
        self.assertIsNone(exposure(17)["accepted_until"])
        self.assertTrue(exposure(17)["overdue"])
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["risk"], 14250)
        self.assertEqual(
            self.request("POST", "/acceptances", "red", accepted, "first-acceptance"),
            acceptance,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/acceptances",
                "red",
                {**accepted, "day": 18, "until": 18},
                "resume",
            )[0],
            201,
        )
        self.assertEqual(
            self.request("GET", "/summary?as_of=17", "ops")[1]["risk"], 14250
        )
        self.assertEqual(self.request("GET", "/summary?as_of=18", "ops")[1]["risk"], 0)
        withdrawn = feed("withdrawal", {"day": 19}, "withdraw")
        self.assertEqual(withdrawn[1]["advisory"]["withdrawn_day"], 19)
        self.assertEqual(exposure(18)["opened_day"], 9)
        self.assertEqual(self.request("GET", "/exposures", "ops")[1]["exposures"], [])
        for suffix, body in (
            ("withdrawal", {"day": 19}),
            ("amendments", {"day": 19, "severity": 5}),
            ("exploited", {"day": 19}),
        ):
            self.assert_error(feed(suffix, body, f"repeat-{suffix}"), 409, "withdrawn")
        self.assertEqual(feed("withdrawal", {"day": 19}, "withdraw"), withdrawn)
        self.stop()
        self.start()
        self.assertEqual(self.request("GET", "/exposures", "ops")[1]["exposures"], [])
        self.assertEqual(exposure(18)["opened_day"], 9)
        self.assertEqual(feed("withdrawal", {"day": 19}, "withdraw"), withdrawn)

    def test_amendment_openings_preserve_later_scans_on_restart(self):
        def amend(day, introduced):
            self.assertEqual(
                self.request(
                    "POST",
                    "/advisories/A/amendments",
                    "feed",
                    {
                        "day": day,
                        "ranges": [{"introduced": introduced, "fixed": "3.0.0"}],
                    },
                    f"amend/{day}",
                )[0],
                200,
            )

        def openings(query=""):
            status, page = self.request("GET", f"/exposures{query}", "ops")
            self.assertEqual(status, 200)
            return {
                row["deployment_id"]: row["opened_day"] for row in page["exposures"]
            }

        for version in ("1.0.0", "2.0.0", "3.0.0"):
            self.assertEqual(self.release(version)[0], 201)
        self.assertEqual(self.scan(0, "1.0.0")[0], 200)
        self.assertEqual(self.advisory("A", fixed="2.0.0")[0], 201)
        self.assertEqual(self.scan(1, "1.0.0", "d.b")[0], 200)
        amend(2, "2.0.0")
        self.assertEqual(self.scan(2, "2.0.0")[0], 200)
        self.assertEqual(self.scan(2, "2.0.0", "d.b")[0], 200)
        self.assertEqual(self.scan(2, "1.0.0", "d.b", key="later-same-day")[0], 200)
        amend(3, "1.0.0")
        self.assertEqual(self.scan(3, "3.0.0")[0], 200)
        self.assertEqual(openings(), {"d.b": 3})
        self.assertEqual(openings("?as_of=2"), {"d.a": 2})
        self.assertEqual(self.scan(2, "2.0.0", "d.b", key="late-correction")[0], 200)
        expected = {
            "": {"d.b": 2},
            "?as_of=2": {"d.a": 2, "d.b": 2},
            "?as_of=2&known=2": {"d.a": 2},
        }
        self.assertEqual({query: openings(query) for query in expected}, expected)
        _, snapshot = self.request("GET", "/_test/export")

        self.stop()
        self.start()
        self.assertEqual({query: openings(query) for query in expected}, expected)
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        self.assertEqual({query: openings(query) for query in expected}, expected)

    def test_legacy_import_preserves_historical_response_bytes(self):
        previous = Store(":memory:")
        release = {"day": 0, "package": "lib-a", "version": "1.0.0"}
        old_response = encode({"release": release})
        with closing(previous.db):
            with previous.db:
                previous.put("metadata", "day", 6)
                for role in ("feed", "scanner", "ops"):
                    previous.put("token", role, fixture_token(role))
                previous.put("release", "lib-a/1.0.0", release)
                previous.remember(
                    "feed",
                    "legacy-release",
                    "/releases",
                    encode(release),
                    201,
                    old_response,
                )
            compressed = zlib.compress(previous.db.serialize(), level=1)
            snapshot = {
                "format": LEGACY_FORMAT,
                "data": base64.b64encode(compressed).decode("ascii"),
                "sha256": hashlib.sha256(compressed).hexdigest(),
            }
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        self.assertEqual(
            self.request(
                "POST", "/releases", "feed", release, "legacy-release", raw=True
            ),
            (201, old_response),
        )
        self.assert_error(
            self.request(
                "POST",
                "/releases",
                "feed",
                {**release, "ecosystem": "plain"},
                "legacy-release",
            ),
            409,
            "idempotency_key_reuse",
        )
        self.assertEqual(self.request("GET", "/summary", "ops")[1]["day"], 6)
        self.assertEqual(self.request("GET", "/summary?as_of=5", "ops")[1]["day"], 5)
        self.assertEqual(self.request("GET", "/summary?as_of=6", "ops")[1]["day"], 6)
        self.assert_error(
            self.request("POST", "/releases", "feed", {**release, "day": 6}, "new-key"),
            409,
            "already_released",
        )
        self.assertEqual(self.release("2.0.0", 6)[1]["release"]["ecosystem"], "plain")
        self.stop()
        self.start()
        self.assertEqual(
            self.request(
                "POST", "/releases", "feed", release, "legacy-release", raw=True
            ),
            (201, old_response),
        )

    def test_stage_one_import_rebuilds_end_of_day_history(self):
        previous = Store(":memory:")
        config = reset_data()
        initial = config["deployments"][1]
        package = {"package": "lib-a", "version": "1.0.0"}
        advised = {
            "advisory_id": "A",
            "package": "lib-a",
            "ranges": [{"introduced": None, "fixed": None}],
            "severity": 90,
            "likelihood": 0,
        }
        first_scan = {"day": 2, "packages": [package]}
        first_deployment = {**initial, "packages": [package], "last_scan_day": 2}
        final_deployment = {**first_deployment, "criticality": 5, "last_scan_day": 5}
        original_scan_bytes = encode({"deployment": first_deployment})

        def mutation(caller, path, key, request, status, response):
            previous.remember(
                caller, key, path, encode(request), status, encode(response)
            )

        with closing(previous.db):
            with previous.db:
                previous.put("metadata", "reset", config)
                previous.put("metadata", "day", 7)
                for role in ("feed", "scanner", "ops"):
                    previous.put("token", role, fixture_token(role))
                previous.put("release", "lib-a/1.0.0", {**package, "day": 1})
                previous.put(
                    "advisory", "A", {**advised, "published_day": 3, "exploited_day": 6}
                )
                previous.put("publication_openings", "A", ["d.a"])
                previous.put("deployment", "d.a", final_deployment)
                previous.put(
                    "deployment",
                    "d.b",
                    {**config["deployments"][0], "packages": [], "last_scan_day": None},
                )
                previous.save_scan_exposures("d.a", ["A"], [], 5)
                path = "/deployments/d.a/scans"
                mutation(
                    "scanner",
                    path,
                    "first-scan",
                    first_scan,
                    200,
                    {"deployment": first_deployment},
                )
                mutation(
                    "feed",
                    "/advisories",
                    "publish",
                    {**advised, "day": 3},
                    201,
                    {"advisory": advised},
                )
                mutation(
                    "ops",
                    "/deployments/d.a/changes",
                    "change",
                    {"day": 4, "criticality": 5},
                    200,
                    {"deployment": {**first_deployment, "criticality": 5}},
                )
                mutation(
                    "scanner",
                    path,
                    "close",
                    {"day": 5, "packages": []},
                    200,
                    {"deployment": {**final_deployment, "packages": []}},
                )
                mutation(
                    "scanner",
                    path,
                    "reopen",
                    {"day": 5, "packages": [package]},
                    200,
                    {"deployment": final_deployment},
                )
                mutation(
                    "feed",
                    "/advisories/A/exploited",
                    "exploit",
                    {"day": 6},
                    200,
                    {"advisory": advised},
                )
            compressed = zlib.compress(previous.db.serialize(), level=1)
        snapshot = {
            "format": LEGACY_FORMAT,
            "data": base64.b64encode(compressed).decode("ascii"),
            "sha256": hashlib.sha256(compressed).hexdigest(),
        }
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )

        def past(path, day):
            status, response = self.request("GET", f"{path}?as_of={day}", "ops")
            self.assertEqual(status, 200)
            return response

        self.assertIsNone(past("/deployments/d.a", 0)["deployment"]["last_scan_day"])
        self.assertEqual(past("/deployments/d.a", 3)["deployment"]["criticality"], 3)
        self.assertEqual(
            past("/deployments/d.a", 3)["deployment"]["packages"],
            [{**package, "ecosystem": "plain"}],
        )
        self.assertEqual(
            [past("/summary", day)["risk"] for day in range(8)],
            [0, 0, 0, 270, 450, 450, 4500, 4500],
        )
        self.assertEqual(past("/exposures", 3)["exposures"][0]["opened_day"], 3)
        exposition = past("/exposures", 5)["exposures"][0]
        self.assertEqual(
            (exposition["opened_day"], exposition["via"], exposition["exploited"]),
            (5, ["lib-a"], False),
        )
        self.assertEqual(
            self.request("POST", path, "scanner", first_scan, "first-scan", raw=True),
            (200, original_scan_bytes),
        )
        self.assertEqual(self.release("2.0.0", 8)[0], 201)
        _, native = self.request("GET", "/_test/export")
        self.assertEqual(
            self.request("POST", "/_test/import", body=native), (204, None)
        )
        self.stop()
        self.start()
        self.assertEqual(past("/exposures", 5)["exposures"], [exposition])

    def test_release_requirements_validate_other_unique_package_ranges(self):
        requirement = {
            "package": "future",
            "range": {"introduced": "2.0", "fixed": "3"},
        }
        body = {"day": 0, "ecosystem": "heron", "package": "client", "version": "1.0"}
        cases = (
            None,
            [requirement, requirement],
            [{**requirement, "package": "client"}],
            [{**requirement, "ecosystem": "crane"}],
            [{**requirement, "range": {"introduced": "2.0", "fixed": "0!2"}}],
            [{**requirement, "range": {"introduced": "not-version", "fixed": None}}],
            [{**requirement, "package": f"item-{index}"} for index in range(11)],
        )
        for index, requires in enumerate(cases):
            result = self.request(
                "POST", "/releases", "feed", {**body, "requires": requires}, str(index)
            )
            self.assert_error(result, 422, "validation_failed")
        body["requires"] = [requirement]
        self.assertEqual(
            self.request("POST", "/releases", "feed", body, "valid-dependency"),
            (201, {"release": body}),
        )

    def test_via_walks_installed_edges_even_if_a_range_does_not_hold(self):
        def dependency(target, introduced=None):
            return {
                "package": target,
                "range": {"introduced": introduced, "fixed": None},
            }

        graph = {
            "api": [dependency("bridge")],
            "bridge": [dependency("lib-a", "2.0.0")],
            "lib-a": [dependency("bridge")],
            "worker": [dependency("lib-a")],
            "cycle-a": [dependency("cycle-b")],
            "cycle-b": [dependency("cycle-a")],
        }
        for package, requires in graph.items():
            self.assertEqual(
                self.release("1.0.0", package=package, requires=requires)[0], 201
            )
        self.advisory("A-lib")
        self.assertEqual(
            self.request(
                "POST",
                "/advisories",
                "feed",
                {
                    "day": 0,
                    "advisory_id": "A-cycle",
                    "package": "cycle-a",
                    "ranges": [{"introduced": None, "fixed": None}],
                    "severity": 10,
                    "likelihood": 0,
                },
                "cycle",
            )[0],
            201,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/deployments/d.a/scans",
                "scanner",
                {
                    "day": 0,
                    "packages": [
                        {"package": package, "version": "1.0.0"} for package in graph
                    ],
                },
                "graph",
            )[0],
            200,
        )
        _, response = self.request("GET", "/exposures", "ops")
        self.assertEqual(
            {row["advisory_id"]: row["via"] for row in response["exposures"]},
            {"A-cycle": [], "A-lib": ["api", "worker"]},
        )

    def test_history_uses_final_same_day_reopening_and_original_weights(self):
        self.release("1.0.0")
        self.release("2.0.0")
        self.release(
            "1.0.0",
            package="api",
            requires=[
                {
                    "package": "lib-a",
                    "range": {"introduced": None, "fixed": None},
                }
            ],
        )
        self.release("1.1.0", package="api")
        self.advisory("A", fixed="2.0.0")

        def scan(day, api, lib, key):
            self.assertEqual(
                self.request(
                    "POST",
                    "/deployments/d.a/scans",
                    "scanner",
                    {
                        "day": day,
                        "packages": [
                            {"package": "api", "version": api},
                            {"package": "lib-a", "version": lib},
                        ],
                    },
                    key,
                )[0],
                200,
            )

        scan(1, "1.0.0", "1.0.0", "initial")
        self.assertEqual(
            self.request(
                "POST",
                "/deployments/d.a/changes",
                "ops",
                {
                    "day": 2,
                    "criticality": 5,
                    "windows": [2],
                },
                "new-window",
            )[0],
            200,
        )
        scan(2, "1.1.0", "2.0.0", "closed")
        scan(2, "1.1.0", "1.0.0", "reopened")
        self.assertEqual(
            self.request("POST", "/advisories/A/exploited", "feed", {"day": 4}, "flag")[
                0
            ],
            200,
        )
        scan(5, "1.0.0", "1.0.0", "different-provenance")
        self.assert_error(self.scan(100, "7.0.0"), 409, "unknown_release")
        self.assertEqual(self.release("3.0.0", day=20)[0], 201)

        def get(path, caller="ops"):
            status, payload = self.request("GET", path, caller)
            self.assertEqual(status, 200)
            return payload

        first = get("/deployments/d.a?as_of=0", "red")["deployment"]
        self.assertIsNone(first["last_scan_day"])
        self.assertEqual((first["criticality"], first["windows"]), (3, [0, 2, 6]))
        second = get("/deployments/d.a?as_of=2")["deployment"]
        self.assertEqual(
            (second["criticality"], second["windows"], second["last_scan_day"]),
            (5, [2], 2),
        )
        checks = {
            "/exposures?as_of=1": get("/exposures?as_of=1"),
            "/exposures?as_of=2&ecosystem=plain&limit=1": get(
                "/exposures?as_of=2&ecosystem=plain&limit=1"
            ),
            "/deployments/d.a?as_of=1": get("/deployments/d.a?as_of=1"),
            "/summary?as_of=3": get("/summary?as_of=3"),
        }
        old = checks["/exposures?as_of=1"]["exposures"][0]
        new = checks["/exposures?as_of=2&ecosystem=plain&limit=1"]["exposures"][0]
        self.assertEqual(
            (old["via"], old["fix_by"], old["exploited"]), (["api"], 8, False)
        )
        self.assertEqual(
            (new["via"], new["opened_day"], new["fix_by"]), (["lib-a"], 2, 9)
        )
        changed = get("/exposures?as_of=5")["exposures"][0]
        self.assertEqual(
            (changed["via"], changed["opened_day"], changed["fix_by"]), (["api"], 2, 9)
        )
        self.assertEqual(get("/summary?as_of=1")["risk"], 270)
        self.assertEqual(checks["/summary?as_of=3"]["risk"], 450)
        self.assertEqual(get("/summary?as_of=9")["risk"], 4500)
        self.assertEqual(get("/summary?as_of=10")["risk"], 22500)
        self.assertEqual(
            get("/exposures?as_of=2&after=d.a%2FA"),
            {"exposures": [], "has_more": False},
        )
        self.assert_error(
            self.request("GET", "/deployments/d.b?as_of=bad", "red"), 404, "not_found"
        )
        for path in (
            "/summary?as_of=100",
            "/summary?as_of=",
            "/summary?as_of=1&as_of=2",
        ):
            self.assert_error(
                self.request("GET", path, "ops"), 422, "validation_failed"
            )

        large_day = 2**80 + 13
        self.assertEqual(self.release("4.0.0", day=large_day)[0], 201)
        self.assertEqual(get(f"/summary?as_of={large_day - 1}")["day"], large_day - 1)
        snapshot = get("/_test/export")
        self.stop()
        self.start()
        self.assertEqual({path: get(path) for path in checks}, checks)
        self.assertEqual(
            self.request("POST", "/_test/reset", body=reset_data()), (204, None)
        )
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        self.assertEqual({path: get(path) for path in checks}, checks)

    def test_concurrent_acceptance_retries_and_conflicts(self):
        self.release("1.0.0")
        self.advisory("A")
        self.scan(0, "1.0.0")
        body = {"day": 0, "deployment_id": "d.a", "advisory_id": "A"}
        concurrent = Barrier(50)

        def accept(until):
            concurrent.wait(timeout=5)
            return self.request(
                "POST",
                "/acceptances",
                "red",
                {**body, "until": until},
                "decision",
                raw=True,
            )

        with ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(accept, [20, 21] * 25))
        winning = [reply for reply in results if reply[0] == 201]
        self.assertEqual(len(winning), 25)
        self.assertTrue(all(reply == winning[0] for reply in winning))
        refused = [reply for reply in results if reply[0] == 409]
        self.assertEqual(len(refused), 25)
        self.assertTrue(
            all(
                json.loads(reply[1])["error"]["code"] == "idempotency_key_reuse"
                for reply in refused
            )
        )
        accepted = json.loads(winning[0][1])["acceptance"]["until"]
        self.assertEqual(
            self.request(
                "POST", "/acceptances", "ops", {**body, "until": 22}, "decision"
            )[0],
            201,
        )
        self.release("2.0.0", 1)
        self.stop()
        self.start()
        self.assertEqual(
            self.request(
                "POST",
                "/acceptances",
                "red",
                {**body, "until": accepted},
                "decision",
                raw=True,
            ),
            winning[0],
        )
        self.assertEqual(
            self.request("GET", "/exposures", "red")[1]["exposures"][0][
                "accepted_until"
            ],
            22,
        )

    def test_an_unexecuted_plan_does_not_change_installed_state(self):
        for version in ("1.0.0", "2.0.0"):
            self.release(version)
        self.advisory("A")
        self.scan(0, "1.0.0")

        def plan(day):
            return self.request(
                "POST",
                "/plans",
                "ops",
                {"day": day, "slots": 1},
                f"plan/{day}",
                raw=True,
            )

        first = plan(0)
        second = plan(2)
        upgrade = [
            {
                "deployment_id": "d.a",
                "ecosystem": "plain",
                "package": "lib-a",
                "version": "2.0.0",
            }
        ]
        for result in (first, second):
            self.assertEqual(result[0], 201)
            self.assertEqual(json.loads(result[1])["plan"]["upgrades"], upgrade)
        unchanged = self.request("GET", "/deployments/d.a", "ops")[1]["deployment"]
        self.assertEqual(
            (unchanged["last_scan_day"], unchanged["packages"][0]["version"]),
            (0, "1.0.0"),
        )
        self.assertEqual(
            self.request("GET", "/exposures", "ops")[1]["exposures"][0]["opened_day"], 0
        )
        self.assertEqual(self.scan(6, "2.0.0")[0], 200)
        self.assertEqual(self.request("GET", "/exposures", "ops")[1]["exposures"], [])
        self.assertEqual(plan(0), first)

    def test_concurrent_retries_commit_one_plan(self):
        barrier = Barrier(50)

        def plan(index):
            barrier.wait(timeout=5)
            return self.request(
                "POST", "/plans", "ops", {"day": 7, "slots": 0}, "same-plan"
            )

        with ThreadPoolExecutor(max_workers=50) as pool:
            outcomes = list(pool.map(plan, range(50)))
        self.assertEqual(
            outcomes, [(201, {"plan": {"day": 7, "slots": 0, "upgrades": []}})] * 50
        )
        body = {"day": 7, "slots": 0}
        response = 201, encode({"plan": {**body, "upgrades": []}})
        _, snapshot = self.request("GET", "/_test/export")
        self.stop()
        self.start()

        def assert_plan_preserved():
            self.assertEqual(
                self.request("POST", "/plans", "ops", body, "same-plan", raw=True),
                response,
            )
            self.assert_error(
                self.request("POST", "/plans", "ops", body, "new-key"),
                409,
                "already_planned",
            )

        assert_plan_preserved()
        self.assertEqual(
            self.request("POST", "/_test/reset", body=reset_data()), (204, None)
        )
        self.assertEqual(
            self.request("POST", "/_test/import", body=snapshot), (204, None)
        )
        assert_plan_preserved()


if __name__ == "__main__":
    unittest.main()
