"""Stage 2 API, migration and inherited contract checks against disposable services."""

from __future__ import annotations

import argparse
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s1"))
from acceptance import HEAVY_TESTS, Stage1, docker_restart
from http_check import Http, advisory, deployment, fleet, release


ECOSYSTEMS = ("crane", "heron", "plain", "wren")
PACKAGE = "shared-lib"
VERSION_ORDER = {
    "plain": ["0.0.0", "0.0.9", "0.0.10", "0.9.0", "1.0.0", "1.1.0"],
    "wren": ["1.0.0-A", "1.0.0-Z", "1.0.0-a", "1.0.0-a.a", "1.0.0-a.0",
             "1.0.0-0", "1.0.0-2", "1.0.0-10", "1.0.0+build.000000000000", "1.0.1"],
    "heron": ["0.0.0.0.0", "2.0.dev1", "2.0.dev10", "2.0a0", "2.0b0", "2.0rc1",
              "2.0", "2.0.post0", "2.0.post10", "2.0.0.0.1", "1!0.0"],
    "crane": ["1~~0", "1~", "1", "1A", "1a", "1.", "1.02", "1.10", "1+",
              "2-~", "2", "2-1", "2-A", "2-.", "1:0"],
}
ALIASES = [
    ("wren", "1.2.3-rc.2+first", "1.2.3-rc.2+0000.001", "1.2.3-rc.2+next"),
    ("heron", "2.0", "0!2.0.0", "2.0.0.0.0"),
    ("crane", "1.2", "0:1.002-000", "0001.2-0"),
]
INVALID_VERSIONS = {
    "plain": ["1", "1.2", "1.2.3+build", "1.2.3-rc", "01.0.0", "1000000000.0.0", "1.2.3\n"],
    "wren": ["1.0", "1.00.0", "1.0.0-", "1.0.0+", "1.0.0-x..y", "1.0.0-x+y+z",
             "1.0.0-01", "1.0.0-1000000000", "1.0.0-X_1", "1.0.0+é", "1.0.0+build\n"],
    "heron": ["01!2", "2!", "!2", "2.01", "1.2.3.4.5.6", "2.0rc", "2.0RC1",
              "2.0.post01", "2.0.dev0a1", "2.0a1.post0", "2.0rc1000000000", "2.0\n"],
    "crane": ["1:~0", "~1", "00:1", "1-", "1-2-3", "1_2", "1:2:3", "1-0000000000",
              "1.0000000000", "2-1\n"],
}
PROTOCOL_TESTS = ("test_ordering_and_ranges", "test_aliases_and_literal_spelling",
                  "test_validation_and_precedence", "test_default_ecosystem",
                  "test_ecosystem_identity_and_paging",
                  "test_grouped_slots_yanks_and_freezes", "test_independent_plain_slots",
                  "test_group_identity_includes_ecosystem", "test_simultaneous_yank_retries",
                  "test_stage2_restart_and_roundtrip",
                  "test_stage1_migration")
OPTIONAL_IN_SMOKE = {"test_stage2_restart_and_roundtrip", "test_stage1_migration"}


def named(ecosystem, package=PACKAGE):
    return {"ecosystem": ecosystem, "package": package}


def versioned(ecosystem, version, package=PACKAGE):
    return {**named(ecosystem, package), "version": version}


def plain_projection(value):
    if isinstance(value, list):
        return [plain_projection(row) for row in value]
    if isinstance(value, dict):
        return {key: plain_projection(item) for key, item in value.items() if key != "ecosystem"}
    return value


class Stage1Projection(Http):
    """Project the added plain package tag out of unchanged Stage 1 answer fields."""

    def request(self, method, path, **kwargs):
        reply = super().request(method, path, **kwargs)
        if not path.startswith("/_test/"):
            return replace(reply, body=plain_projection(reply.body))
        return reply


class Stage2(Stage1):
    def publish(self, ecosystem, version, day=0, package=PACKAGE):
        body = {**versioned(ecosystem, version, package), "day": day}
        self.assertEqual(self.check(self.api.post("/releases", "f0", body), 201), {"release": body})

    def notify(self, ecosystem, name, *, fixed=None, introduced=None, day=0, severity=90,
               package=PACKAGE):
        body = {**advisory(name, package, day=day, severity=severity,
                           ranges=[{"introduced": introduced, "fixed": fixed}]),
                "ecosystem": ecosystem}
        reply = self.check(self.api.post("/advisories", "f0", body), 201)
        expected = {key: value for key, value in body.items() if key != "day"}
        expected.update(published_day=day, exploited_day=None)
        self.assertEqual(reply, {"advisory": expected})
        return body

    def scan_rows(self, deployment_id, day, rows):
        answer = self.check(self.api.post(f"/deployments/{deployment_id}/scans", "s0",
                                          {"day": day, "packages": rows}), 200)["deployment"]
        self.assertEqual(answer["last_scan_day"], day)
        self.assertEqual(answer["packages"], sorted(rows, key=lambda row: (row["ecosystem"], row["package"])))

    def freeze(self, name, start, until, day, actor="o0", key=None):
        body = {"deployment_id": name, "from": start, "until": until, "day": day}
        options = {} if key is None else {"key": key}
        result = self.check(self.api.post("/freezes", actor, body, **options), 201)
        self.assertEqual(result, {"freeze": body})

    def plan(self, day, slots, key=None):
        body = {"day": day, "slots": slots}
        options = {} if key is None else {"key": key}
        result = self.check(self.api.post("/plans", "o0", body, **options), 201)["plan"]
        self.assertEqual({k: result[k] for k in body}, body)
        self.assertIs(type(result["upgrades"]), list)
        return result["upgrades"]

    def assert_upgrades(self, upgrades, expected):
        actual = []
        for row in upgrades:
            self.assertEqual(set(row), {"deployment_id", "ecosystem", "package", "version"})
            actual.append(tuple(row[key] for key in ("deployment_id", "ecosystem", "package", "version")))
        self.assertCountEqual(actual, expected)

    def test_ordering_and_ranges(self):
        for ecosystem, versions in VERSION_ORDER.items():
            self.reset()
            for version in reversed(versions):
                self.publish(ecosystem, version)
            for n, (lower, upper) in enumerate(zip(versions, versions[1:])):
                self.notify(ecosystem, f"A.{n:02}", introduced=lower, fixed=upper)
            for n, spelling in enumerate(versions):
                self.scan_rows("D:a", n, [versioned(ecosystem, spelling)])
                observed = self.exposures(ecosystem=ecosystem)["exposures"]
                expected = [] if n == len(versions) - 1 else [{
                    **versioned(ecosystem, spelling), "deployment_id": "D:a", "advisory_id": f"A.{n:02}",
                    "opened_day": n, "fix_by": n + 7, "overdue": False, "exploited": False,
                }]
                with self.subTest(ecosystem=ecosystem, n=n):
                    self.assertEqual(observed, expected)

    def test_aliases_and_literal_spelling(self):
        for ecosystem, spelling, alias, newer_alias in ALIASES:
            self.reset()
            self.publish(ecosystem, spelling)
            duplicate = {**versioned(ecosystem, alias), "day": 1}
            self.error(self.api.post("/releases", "f0", duplicate), 409, "already_released")
            same_range = {**named(ecosystem), "advisory_id": "same", "severity": 90, "likelihood": 0,
                          "ranges": [{"introduced": spelling, "fixed": alias}], "day": 0}
            self.error(self.api.post("/advisories", "f0", same_range), 422, "validation_failed")
            body = self.notify(ecosystem, "A:one", introduced=alias)
            self.scan_rows("D:a", 1, [versioned(ecosystem, alias)])
            self.scan_rows("D:a", 2, [versioned(ecosystem, newer_alias)])
            info = self.exposures()["exposures"]
            self.assertEqual(len(info), 1)
            self.assertEqual((info[0]["version"], info[0]["opened_day"], info[0]["fix_by"]),
                             (newer_alias, 1, 8))
            saved = self.get("/advisories/A:one")["advisory"]
            self.assertEqual(saved["ranges"], body["ranges"])
            yank = {**versioned(ecosystem, alias), "day": 2}
            first = self.check(self.api.post("/yanks", "f0", yank, key="y"), 200)
            self.assertEqual(first, {"yank": {**yank, "version": spelling}})
            self.error(self.api.post("/yanks", "f0", {**yank, "version": newer_alias}),
                       409, "already_yanked")
            self.error(self.api.post("/yanks", "f0", {**yank, "version": newer_alias}, key="y"),
                       409, "idempotency_key_reuse")
            self.error(self.api.post("/releases", "f0", {**duplicate, "day": 2}),
                       409, "already_released")
            self.scan_rows("D:a", 3, [versioned(ecosystem, newer_alias)])
            self.assertEqual(self.check(self.api.post("/yanks", "f0", yank, key="y"), 200), first)

        good_64 = "1.0.0+" + "x" * 58
        self.publish("wren", good_64, day=3, package="long")
        self.error(self.api.post("/releases", "f0",
                                 {**versioned("wren", good_64 + "x", "long"), "day": 3}),
                   422, "validation_failed")

    def test_validation_and_precedence(self):
        good = {**versioned("heron", "2.0"), "day": 0}
        good_advisory = {**advisory("A", PACKAGE, ranges=[{"introduced": None, "fixed": "2.0"}]),
                         "ecosystem": "heron"}
        for invalid in (None, [], {}, True, 0, "", "Wren", "plain\n", "heron "):
            with self.subTest(ecosystem=type(invalid).__name__):
                for endpoint, actor, body in (("/releases", "f0", good), ("/yanks", "f0", good),
                                               ("/advisories", "f0", good_advisory)):
                    self.error(self.api.post(endpoint, actor, {**body, "ecosystem": invalid}),
                               422, "validation_failed")
                self.error(self.api.post("/deployments/D:a/scans", "s0", {
                    "day": 0, "packages": [{**versioned("heron", "2.0"), "ecosystem": invalid}],
                }), 422, "validation_failed")
        for ecosystem, versions in INVALID_VERSIONS.items():
            for n, invalid in enumerate([*versions, "x" * 65, False, {}, []]):
                with self.subTest(ecosystem=ecosystem, invalid_index=n):
                    invalid_package = versioned(ecosystem, invalid)
                    for path in ("/releases", "/yanks"):
                        self.error(self.api.post(path, "f0", {**invalid_package, "day": 0}),
                                   422, "validation_failed")
                    self.error(self.api.post("/deployments/D:a/scans", "s0",
                                             {"day": 0, "packages": [invalid_package]}),
                               422, "validation_failed")
                    for field in ("introduced", "fixed"):
                        ranges = {"introduced": None, "fixed": None, field: invalid}
                        body = {**good_advisory, "ecosystem": ecosystem, "ranges": [ranges]}
                        self.error(self.api.post("/advisories", "f0", body), 422, "validation_failed")
        for invalid in ("", "nonesuch", "Crane", "wren\n"):
            self.error(self.api.get("/exposures?" + urlencode({"ecosystem": invalid}), "o0"),
                       422, "validation_failed")
        for path, actor, body in (("/yanks", "f0", good),
                                   ("/freezes", "o0", {"deployment_id": "D:a", "from": 1, "until": 2, "day": 1})):
            for v in (None, True, [], 1, {"unexpected": 1}):
                self.error(self.api.post(path, actor, v), 422, "validation_failed")
            self.error(self.api.post(path, actor, dict(body, more=None)), 422, "validation_failed")
            for member in body:
                if member != "ecosystem":
                    self.error(self.api.post(path, actor, {k: v for k, v in body.items() if k != member}),
                               422, "validation_failed")
            for key in (None, "", "k" * 201):
                self.error(self.api.post(path, actor, body, key=key), 422, "validation_failed")
            self.error(self.api.post(path, "s0", raw=b"{"), 403, "forbidden")
            self.error(self.api.post(path, None, raw=b"{"), 401, "unauthenticated")
        body = {"deployment_id": "D:a", "from": 1, "until": 2, "day": 1}
        for field, alternatives in {"deployment_id": ["", "d" * 65, "D:a\n", False, {}],
                                    "day": [True, -1, 1.0, "1"],
                                    "from": [0, 1.0, True, None], "until": [0, 2.0, True, None]}.items():
            for alternative in alternatives:
                self.error(self.api.post("/freezes", "o0", {**body, field: alternative}),
                           422, "validation_failed")
        self.error(self.api.post("/freezes", "u0", {**body, "deployment_id": "D.b"}), 404, "not_found")
        self.error(self.api.post("/freezes", "o0", {**body, "deployment_id": "missing"}), 404, "not_found")
        self.error(self.api.post("/yanks", "f0", good), 409, "unknown_release")
        self.freeze("D:a", 1, 2, 1, key="f")
        self.error(self.api.post("/freezes", "o0", {**body, "day": 0}, key="f"),
                   409, "idempotency_key_reuse")
        self.error(self.api.post("/freezes", "o0", {**body, "day": 0, "until": -1}, key="f"),
                   422, "validation_failed")
        self.error(self.api.post("/freezes", "o0", {**body, "day": 0, "deployment_id": "missing"}),
                   409, "stale_time")
        self.error(self.api.post("/yanks", "f0", good), 409, "stale_time")
        self.summary(1)

    def test_default_ecosystem(self):
        body = release("default-lib", "2.0.0", 1)
        refused = self.api.post("/yanks", "f0", body, key="missing")
        self.error(refused, 409, "unknown_release")
        self.assertEqual(self.check(self.api.post("/releases", "f0", body), 201),
                         {"release": {**body, "ecosystem": "plain"}})
        old = release("default-lib", "1.0.0", 1)
        self.check(self.api.post("/releases", "f0", old), 201)
        observed = self.api.post("/yanks", "f0", body, key="missing")
        self.assertEqual((observed.status, observed.body), (refused.status, refused.body))
        item = {"package": old["package"], "version": old["version"]}
        scan = self.check(self.api.post("/deployments/D:a/scans", "s0",
                                        {"day": 1, "packages": [item]}), 200)
        self.assertEqual(scan["deployment"]["packages"], [{**item, "ecosystem": "plain"}])
        info = self.check(self.api.post("/advisories", "f0", advisory(
            "A:default", old["package"], day=1, ranges=[{"introduced": None, "fixed": "2.0.0"}],
        )), 201)
        self.assertEqual(info["advisory"]["ecosystem"], "plain")
        self.assertEqual(len(self.exposures(ecosystem="plain")["exposures"]), 1)
        self.assertEqual(self.exposures(ecosystem="wren")["exposures"], [])
        self.assertEqual(self.check(self.api.post("/yanks", "f0", body), 200),
                         {"yank": {**body, "ecosystem": "plain"}})
        self.assertEqual(self.plan(1, slots=3), [])

    def test_ecosystem_identity_and_paging(self):
        versions = {"crane": "1~", "heron": "1rc1", "plain": "1.0.0", "wren": "1.0.0-0"}
        for ecosystem, version in versions.items():
            self.publish(ecosystem, version)
        self.check(self.api.post("/releases", "f0", release("default", "1.0.0")), 201)
        self.assertEqual(self.get("/deployments/D:a")["deployment"]["packages"], [])
        rows = [versioned(ecosystem, version) for ecosystem, version in reversed(list(versions.items()))]
        self.scan_rows("D:a", 0, rows)
        self.scan_rows("D.b", 0, rows)
        self.error(self.api.post("/deployments/D:a/scans", "s0", {
            "day": 0, "packages": [rows[0], dict(rows[0])],
        }), 422, "validation_failed")
        for number, ecosystem in enumerate(reversed(ECOSYSTEMS)):
            self.notify(ecosystem, f"A:{number}")
        for ecosystem in ECOSYSTEMS:
            team = self.exposures("u0", ecosystem=ecosystem)
            self.assertFalse(team["has_more"])
            self.assertEqual([(row["deployment_id"], row["ecosystem"]) for row in team["exposures"]],
                             [("D:a", ecosystem)])
        all_rows = self.exposures()["exposures"]
        self.assertEqual(len(all_rows), 8)
        heron = [(row["deployment_id"], row["advisory_id"]) for row in all_rows if row["ecosystem"] == "heron"]
        first = self.exposures(limit=1, ecosystem="heron")
        self.assertTrue(first["has_more"])
        self.assertEqual((first["exposures"][0]["deployment_id"], first["exposures"][0]["advisory_id"]), heron[0])
        final = self.exposures(limit=1, ecosystem="heron", after="/".join(heron[0]))
        self.assertIs(final["has_more"], False)
        self.assertEqual((final["exposures"][0]["deployment_id"], final["exposures"][0]["advisory_id"]), heron[1])
        self.error(self.api.get("/exposures?ecosystem=heron&deployment_id=D.b", "u0"), 404, "not_found")
        self.summary(0, count=8, risk=1440)

    def test_grouped_slots_yanks_and_freezes(self):
        names = ["d1", "d2", "d3", "d4", "late"]
        self.reset(fleet([deployment(name, windows=[6] if name == "late" else range(7)) for name in names]))
        for version in ("2.0", "1rc0", "2.1"):
            self.publish("heron", version)
        self.notify("heron", "A", fixed="2.0", severity=0)
        for name in names:
            self.scan_rows(name, 0, [versioned("heron", "0!1.0rc0")])
        self.freeze("d1", 1, 2, 0, actor="u0", key="renew")
        self.freeze("d1", 2, 3, 0, actor="o0", key="renew")
        self.freeze("d2", 4, 4, 0, actor="o0")
        for day, expected_names in ((1, ["d2", "d3", "d4"]), (2, ["d2", "d3", "d4"]),
                                    (3, ["d2", "d3", "d4"]), (4, ["d1", "d3", "d4"])):
            if day == 1:
                yank_body = {**versioned("heron", "0!2"), "day": 1}
                yank = self.check(self.api.post("/yanks", "f0", yank_body, key="kept"), 200)
                self.assertEqual(yank, {"yank": {**yank_body, "version": "2.0"}})
            upgrades = self.plan(day, slots=2)
            self.assert_upgrades(upgrades, [(name, "heron", PACKAGE, "2.1") for name in expected_names])
            self.assertEqual(self.get("/deployments/d3")["deployment"]["packages"],
                             [versioned("heron", "0!1.0rc0")])
        self.assertEqual(self.check(self.api.post("/yanks", "f0", yank_body, key="kept"), 200), yank)
        self.freeze("d1", 1, 2, 0, actor="u0", key="renew")
        self.scan_rows("d3", 4, [versioned("heron", "2.0.0")])
        self.assertEqual(self.exposures(deployment_id="d3")["exposures"], [])

    def test_independent_plain_slots(self):
        self.reset(fleet([deployment(name) for name in ("P", "Q", "R", "S")]))
        for ecosystem in ("plain", "wren"):
            for version in ("1.0.0", "2.0.0"):
                self.publish(ecosystem, version)
            self.notify(ecosystem, f"A.{ecosystem}", fixed="2.0.0")
        for name in ("P", "Q", "R"):
            self.scan_rows(name, 0, [versioned("plain", "1.0.0")])
        self.scan_rows("S", 0, [versioned("wren", "1.0.0")])
        upgrades = self.plan(1, slots=2)
        self.assertEqual(len(upgrades), 2)
        self.assertEqual(len({row["deployment_id"] for row in upgrades}), 2)
        for row in upgrades:
            self.assertEqual(row["ecosystem"], "wren" if row["deployment_id"] == "S" else "plain")
            self.assertEqual(row["version"], "2.0.0")

    def test_group_identity_includes_ecosystem(self):
        for ecosystem in ("crane", "heron"):
            self.publish(ecosystem, "1.0")
            self.publish(ecosystem, "2.0")
            self.notify(ecosystem, f"A.{ecosystem}", fixed="2.0")
        for name in ("D:a", "D.b"):
            self.scan_rows(name, 0, [versioned("heron", "1.0"), versioned("crane", "1.0")])
        upgrades = self.plan(1, slots=1)
        self.assertTrue(upgrades)
        self.assertEqual({(row["package"], row["version"]) for row in upgrades}, {(PACKAGE, "2.0")})
        self.assertEqual(len({row["ecosystem"] for row in upgrades}), 1)
        self.assertEqual(len({row["deployment_id"] for row in upgrades}), len(upgrades))
        both_groups = self.plan(2, slots=3)
        self.assert_upgrades(both_groups, [
            (deployment_id, ecosystem, PACKAGE, "2.0")
            for deployment_id in ("D:a", "D.b") for ecosystem in ("crane", "heron")
        ])

    def test_simultaneous_yank_retries(self):
        for spelling in ("2.0", "3.0"):
            self.publish("heron", spelling)
        barrier = threading.Barrier(50)
        bodies = [{**versioned("heron", spelling), "day": 1} for spelling in ("2.0", "3.0")]

        def send(index):
            barrier.wait(timeout=6)
            return self.api.post("/yanks", "f0", bodies[index % 2], key="shared")

        with ThreadPoolExecutor(max_workers=50) as pool:
            replies = list(pool.map(send, range(50)))
        winners = [index for index, reply in enumerate(replies) if reply.status == 200]
        self.assertEqual(len(winners), 25)
        winner = winners[0] % 2
        for index, reply in enumerate(replies):
            if index % 2 == winner:
                self.assertEqual(self.check(reply, 200), {"yank": bodies[winner]})
            else:
                self.error(reply, 409, "idempotency_key_reuse")
        self.assertLessEqual(max(reply.seconds for reply in replies), 0.5)
        self.error(self.api.post("/yanks", "f0", bodies[winner]), 409, "already_yanked")
        self.check(self.api.post("/yanks", "f0", bodies[1 - winner]), 200)

    def test_stage2_restart_and_roundtrip(self):
        for spelling in ("1.0", "2.0", "3.0"):
            self.publish("heron", spelling)
        self.notify("heron", "A", fixed="2.0")
        self.scan_rows("D:a", 0, [versioned("heron", "0!1.0.0")])
        self.scan_rows("D.b", 0, [versioned("heron", "1")])
        self.freeze("D:a", 1, 2, 0, actor="u0", key="freeze")
        yank = {**versioned("heron", "0!2"), "day": 0}
        replay = self.check(self.api.post("/yanks", "f0", yank, key="yank"), 200)
        plan = self.plan(1, 2, key="plan")
        self.assert_upgrades(plan, [("D.b", "heron", PACKAGE, "3.0")])
        export = self.check(self.api.get("/_test/export"), 200)
        self.restart()
        self.freeze("D:a", 1, 2, 0, actor="u0", key="freeze")
        self.assertEqual(self.check(self.api.post("/yanks", "f0", yank, key="yank"), 200), replay)
        self.assertEqual(self.plan(1, 2, key="plan"), plan)
        self.check(self.peer.post("/_test/import", body=export), 204)
        self.assertEqual(self.check(self.peer.get("/exposures", "o0"), 200), self.exposures())
        self.assertEqual(self.check(self.peer.post("/yanks", "f0", yank, key="yank"), 200), replay)
        self.assertEqual(self.check(self.peer.post("/plans", "o0", {"day": 1, "slots": 2}, key="plan"),
                                    201)["plan"]["upgrades"], plan)
        expected = self.plan(2, 2)
        returned = self.check(self.peer.post("/plans", "o0", {"day": 2, "slots": 2}), 201)
        self.assertEqual(returned["plan"]["upgrades"], expected)
        self.assert_upgrades(expected, [("D.b", "heron", PACKAGE, "3.0")])

    def test_stage1_migration(self):
        self.check(self.previous.post("/_test/reset", body=fleet()), 204)
        old_scan = {"day": 0, "packages": [{"package": PACKAGE, "version": "1.0.0"}]}
        rejected = {"day": 4, "packages": [{"package": "later-lib", "version": "1.0.0"}]}
        advisory_body = advisory("A", PACKAGE, day=0, ranges=[{"introduced": None, "fixed": "2.0.0"}])
        accepted = [
            ("/releases", "f0", release(PACKAGE, "1.0.0"), "release-old", 201),
            ("/releases", "f0", release(PACKAGE, "2.0.0"), "release-new", 201),
            ("/advisories", "f0", advisory_body, "advisory", 201),
            ("/deployments/D:a/scans", "s0", old_scan, "scan", 200),
            ("/deployments/D:a/changes", "o0", {"criticality": 5, "day": 1}, "changes", 200),
            ("/advisories/A/exploited", "f0", {"day": 2}, "flag", 200),
            ("/tokens", "o0", {"role": "feed", "token": "f1", "day": 3}, "rotate", 200),
            ("/plans", "o0", {"slots": 2, "day": 3}, "plan", 201),
            ("/deployments/D:a/scans", "s0", rejected, "rejected", 409),
        ]
        saved = [self.check(self.previous.post(path, actor, body, key=key), code)
                 for path, actor, body, key, code in accepted]
        state = self.check(self.previous.get("/_test/export"), 200)
        self.check(self.api.post("/_test/import", body=state), 204)
        self.summary(3, count=1, exploited=1, risk=4500)
        exposures = self.exposures()["exposures"]
        self.assertEqual(exposures, [{
            **versioned("plain", "1.0.0"), "deployment_id": "D:a", "advisory_id": "A",
            "opened_day": 0, "fix_by": 7, "overdue": False, "exploited": True,
        }])
        self.assertEqual(self.get("/advisories/A")["advisory"]["ecosystem"], "plain")
        self.assertEqual(self.get("/deployments/D:a", "u0")["deployment"]["packages"],
                         [versioned("plain", "1.0.0")])
        self.error(self.api.post("/releases", "f0", release("later-lib", "1.0.0", 4)),
                   401, "unauthenticated")
        self.check(self.api.post("/releases", "f1", release("later-lib", "1.0.0", 4)), 201)
        for (path, actor, body, key, code), value in zip(accepted, saved):
            if actor == "f0":
                actor = "f1"
            with self.subTest(path=path, key=key):
                self.assertEqual(self.check(self.api.post(path, actor, body, key=key), code), value)
        self.error(self.api.post("/tokens", "o0", {"role": "scanner", "token": "f0", "day": 4}),
                   409, "token_taken")
        plan = self.plan(4, 2)
        self.assert_upgrades(plan, [("D:a", "plain", PACKAGE, "2.0.0")])
        self.scan_rows("D:a", 4, [versioned("plain", "2.0.0")])
        self.summary(4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--previous-url")
    parser.add_argument("--peer-url")
    parser.add_argument("--container-id")
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--test", action="append", choices=PROTOCOL_TESTS)
    args = parser.parse_args()

    selected = args.test or [name for name in PROTOCOL_TESTS
                             if args.mode == "full" or name not in OPTIONAL_IN_SMOKE]
    if "test_stage1_migration" in selected and not args.previous_url:
        parser.error("Stage 1 migration requires --previous-url")
    if "test_stage2_restart_and_roundtrip" in selected and not (args.container_id and args.peer_url):
        parser.error("Stage 2 durability requires --container-id and --peer-url")
    Stage2.api = Http(args.url)
    Stage2.peer = Http(args.peer_url) if args.peer_url else None
    Stage2.previous = Http(args.previous_url) if args.previous_url else None
    Stage2.restart = lambda self: docker_restart(self.api, args.container_id)
    suite = unittest.TestSuite(Stage2(name) for name in selected)
    if args.test is None:
        Stage1.api = Stage1Projection(args.url)
        Stage1.peer = Stage1Projection(args.peer_url) if args.peer_url else None
        Stage1.restart = lambda self: docker_restart(self.api, args.container_id)
        previous_tests = unittest.defaultTestLoader.getTestCaseNames(Stage1)
        suite.addTests(Stage1(name) for name in previous_tests if args.mode == "full" or name not in HEAVY_TESTS)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
