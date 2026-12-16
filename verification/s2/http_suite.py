"""Independent Stage 2 API, migration and Stage 1 regression checks."""

import argparse
import concurrent.futures
import copy
import importlib.util
import json
import sys
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

_stage1 = Path(__file__).resolve().parents[1] / "s1" / "http_suite.py"
_spec = importlib.util.spec_from_file_location("stage1_http", _stage1)
s1 = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = s1
_spec.loader.exec_module(s1)

ECOSYSTEMS = ("crane", "heron", "plain", "wren")


def named(ecosystem, package):
    return {"ecosystem": ecosystem, "package": package}


def artifact(ecosystem, package, version, day=0):
    return {**named(ecosystem, package), "version": version, "day": day}


def reading(day, *packages):
    return {"day": day, "packages": [
        {**named(ecosystem, package), "version": version}
        for ecosystem, package, version in packages
    ]}


def alert(ecosystem, package, name, introduced=None, fixed=None, **fields):
    return {**s1.advisory(name, package=package, ranges=[s1.ranged(introduced, fixed)],
                          **fields), "ecosystem": ecosystem}


class Contract(s1.StageCase):
    def release(self, ecosystem, package, version, day=0):
        body = artifact(ecosystem, package, version, day)
        self.assertEqual({"release": body}, self.post("/releases", "feed", body, 201))

    def test_01_namespaces_spelling_and_paging(self):
        spellings = {
            "crane": ("2:001.00-000", "2:1.0"),
            "heron": ("0!2.1.0", "2.1"),
            "plain": ("2.1.0", "2.1.0"),
            "wren": ("2.1.0+build.0007", "2.1.0+scan"),
        }
        for ecosystem, (published, reported) in spellings.items():
            self.release(ecosystem, "shared", published)
            self.denied("/releases", "feed", artifact(ecosystem, "shared", reported),
                        409, "already_released")
            item = alert(ecosystem, "shared", f"case:{ecosystem}", introduced=published)
            saved = self.post("/advisories", "feed", item, 201)["advisory"]
            self.assertEqual(item["ranges"], saved["ranges"])
            self.assertEqual(ecosystem, saved["ecosystem"])
            self.assertEqual(saved, self.get(f"/advisories/case:{ecosystem}")["advisory"])
        reported = [(eco, "shared", spellings[eco][1]) for eco in reversed(ECOSYSTEMS)]
        body = reading(1, *reported)
        after = self.post("/deployments/D.z/scans", "scanner", body)["deployment"]
        ordered = list(reversed(body["packages"]))
        self.assertEqual(ordered, after["packages"])
        self.assertEqual(ordered, self.state()["packages"])
        for row in ordered:
            ecosystem = row["ecosystem"]
            page = self.exposures(ecosystem=ecosystem, limit=1)
            self.assertEqual(1, len(page))
            self.assertEqual(row, {field: page[0][field] for field in row})
            self.assertEqual(1, page[0]["opened_day"])
            self.assertEqual([], self.exposures(
                ecosystem=ecosystem, after=f"D.z/case:{ecosystem}",
            ))
        listed = self.get("/exposures", limit=2)
        self.assertTrue(listed["has_more"])
        self.assertEqual(["crane", "heron"], [row["ecosystem"] for row in listed["exposures"]])
        second = self.get("/exposures", limit=2, after="D.z/case:heron")
        self.assertFalse(second["has_more"])
        self.assertEqual(["plain", "wren"], [row["ecosystem"] for row in second["exposures"]])
        self.error(self.ask("GET", "/exposures?ecosystem=plain&deployment_id=D.z", "B"),
                   404, "not_found")
        default_body = s1.release("just-plain", "1.0.0", 2)
        self.assertEqual({"release": {"ecosystem": "plain", **default_body}},
                         self.post("/releases", "feed", default_body, 201))
        self.denied("/deployments/D.z/scans", "scanner", reading(2,
                    ("heron", "just-plain", "1.0.0")), 409, "unknown_release")
        self.assertEqual(ordered, self.state()["packages"])
        self.denied("/deployments/D.z/scans", "scanner", reading(2,
                    ("wren", "shared", spellings["wren"][0]), ("wren", "shared", spellings["wren"][1])),
                    422, "validation_failed")

    def test_02_version_orders_and_equivalences(self):
        ladders = {
            "wren": (
                "1.0.0--", "1.0.0-0a", "1.0.0-A", "1.0.0-a", "1.0.0-a.a", "1.0.0-a.1",
                "1.0.0-a.2", "1.0.0-a.10", "1.0.0-1", "1.0.0-11", "1.0.0",
                "1.10.0",
            ),
            "heron": (
                "1.2.dev0", "1.2.dev15", "1.2a0", "1.2b0", "1.2rc0", "1.2rc10",
                "1.2", "1.2.post0", "1.2.post10", "1.2.0.0.1", "1!0",
            ),
            "crane": (
                "1~~", "1~", "1~A", "1-~", "1", "1-0001", "1-2", "1-010", "1A",
                "1a", "1.", "1+", "2", "09", "10", "999999999:0",
            ),
        }
        aliases = {
            "wren": ("1.0.0", "1.0.0+" + "0" * 58),
            "heron": ("1.2", "0!1.2.0.0.0"),
            "crane": ("1", "0:000000001-000000000"),
        }
        for ecosystem, versions in ladders.items():
            for version in reversed(versions):
                self.release(ecosystem, "ordered", version)
            previous_version, alias = aliases[ecosystem]
            self.denied("/releases", "feed", artifact(ecosystem, "ordered", alias),
                        409, "already_released")
            self.denied("/advisories", "feed", alert(ecosystem, "ordered", f"{ecosystem}-same",
                        previous_version, alias), 422, "validation_failed")
            for index, (low, high) in enumerate(zip(versions, versions[1:])):
                with self.subTest(ecosystem=ecosystem, interval=index):
                    name = f"{ecosystem}.{index}"
                    self.post("/advisories", "feed", alert(ecosystem, "ordered", name, low, high), 201)
                    self.denied("/advisories", "feed", alert(ecosystem, "ordered", f"x-{name}", high, low),
                                422, "validation_failed")
                    self.post("/deployments/D.z/scans", "scanner", reading(0, (ecosystem, "ordered", low)))
                    self.assertEqual([name], [row["advisory_id"] for row in self.exposures(ecosystem=ecosystem)])
            self.post("/deployments/D.z/scans", "scanner", reading(0, (ecosystem, "ordered", versions[-1])))
            self.assertEqual([], self.exposures(ecosystem=ecosystem))
            self.post("/deployments/D.z/scans", "scanner", reading(0, (ecosystem, "ordered", alias)))
            self.assertEqual(alias, self.state()["packages"][0]["version"])
        self.denied("/releases", "feed", artifact("crane", "ordered", "1a0"),
                    409, "already_released")
        for ecosystem, longest, digit in (
            ("wren", "1.0.0+" + "x" * 58, "x"),
            ("heron", "999999999!" + ".".join(["999999999"] * 5) + "rc123", "4"),
            ("crane", "1" + "~" * 63, "~"),
        ):
            self.assertEqual(64, len(longest))
            self.release(ecosystem, "ceiling", longest)
            self.denied("/releases", "feed", artifact(ecosystem, "ceiling", longest + digit),
                        422, "validation_failed")

    def test_03_version_ecosystem_and_nested_validation(self):
        invalid = {
            "plain": ("1", "01.0.0", "0.1.0\n", "1.0.0-rc", "9999999999.0.0"),
            "wren": ("01.0.0", "1.0.0-a.01", "1.0.0-9999999999", "1.0.0+", "1.0.0+foo..bar",
                     "1.0.0-rc_a", "1.0.0+" + "x" * 59, "1.0.0\n", "1.0.0+aé"),
            "heron": ("01!1", "1.01", "1.2.3.4.5.6", "1.2.rc1", "1.2RC1", "1.2rc01",
                      "1.2rc1.post3", "1.2+local", "1.2.post", "1.2a9999999999", "1.2\n"),
            "crane": ("001:1", "a1", "1-2-3", "1-", "1.2345678901", "1-0000000000",
                      "2:1_2", "1:2:3", "1" + "~" * 64, "1.2\n", "١.2"),
        }
        for ecosystem, versions in invalid.items():
            for index, value in enumerate([None, False, 2, [], {}, "", *versions]):
                with self.subTest(ecosystem=ecosystem, invalid_case=index):
                    self.denied("/releases", "feed", artifact(ecosystem, "broken", value),
                                422, "validation_failed")
                    self.denied("/yanks", "feed", artifact(ecosystem, "broken", value),
                                422, "validation_failed")
                    self.denied("/deployments/D.z/scans", "scanner",
                                reading(0, (ecosystem, "broken", value)), 422, "validation_failed")
                    if value is not None:
                        for introduced, fixed in ((value, None), (None, value)):
                            self.denied("/advisories", "feed",
                                        alert(ecosystem, "broken", "broken", introduced, fixed),
                                        422, "validation_failed")
        for index, value in enumerate((None, "", "Plain", "wren\n", "x" * 65, 0, False, {}, [])):
            with self.subTest(invalid_ecosystem=index):
                self.denied("/releases", "feed", artifact(value, "broken", "1.0.0"),
                            422, "validation_failed")
                self.denied("/yanks", "feed", artifact(value, "broken", "1.0.0"),
                            422, "validation_failed")
                self.denied("/advisories", "feed", alert(value, "broken", "broken"),
                            422, "validation_failed")
                self.denied("/deployments/D.z/scans", "scanner",
                            reading(0, (value, "broken", "1.0.0")), 422, "validation_failed")
                if isinstance(value, str):
                    query = urlencode({"ecosystem": value})
                    self.error(self.ask("GET", "/exposures?" + query, "ops"), 422, "validation_failed")
        self.assertEqual(0, self.get("/summary")["day"])
        self.assertEqual([], self.state()["packages"])

    def test_04_grouped_slots_yanks_and_inclusive_freezes(self):
        fleet = [s1.deployment("A1"), s1.deployment("A2"), s1.deployment("B1", "B"),
                 s1.deployment("B2", "B", windows=[0])]
        self.reset(self.reset_body(fleet))
        for version in ("1.9", "2.0"):
            self.release("heron", "same", version)
        self.post("/advisories", "feed", alert("heron", "same", "fleet", fixed="2"), 201)
        for row in fleet:
            self.post(f"/deployments/{row['deployment_id']}/scans", "scanner",
                      reading(0, ("heron", "same", "1.9.0")))
        for role, first, last in (("A", 1, 2), ("ops", 2, 3)):
            body = {"deployment_id": "A2", "from": first, "until": last, "day": 0}
            self.assertEqual({"freeze": body}, self.post("/freezes", role, body, 201))
        before = self.post("/plans", "ops", {"day": 0, "slots": 2}, 201)["plan"]
        self.assertEqual(["A1", "A2", "B1", "B2"], sorted(row["deployment_id"] for row in before["upgrades"]))
        expected = [{"deployment_id": name, **named("heron", "same"), "version": "2.0"}
                    for name in ("A1", "B1")]
        for day in (1, 2, 3):
            plan = self.post("/plans", "ops", {"day": day, "slots": 2}, 201)["plan"]
            self.assertEqual(expected, sorted(plan["upgrades"], key=lambda row: row["deployment_id"]))
        self.assertEqual(4, len(self.exposures()))
        plan = self.post("/plans", "ops", {"day": 4, "slots": 2}, 201)["plan"]
        self.assertEqual(["A1", "A2", "B1"], sorted(row["deployment_id"] for row in plan["upgrades"]))
        self.assertEqual({"2.0"}, {row["version"] for row in plan["upgrades"]})
        yank = artifact("heron", "same", "0!2.0.0", 5)
        key = s1.fresh()
        first = self.ask("POST", "/yanks", "feed", yank, key=key)
        self.assertEqual({"yank": artifact("heron", "same", "2.0", 5)}, self.decoded(first, 200))
        self.denied("/yanks", "feed", artifact("heron", "same", "2", 5), 409, "already_yanked")
        self.denied("/yanks", "feed", artifact("wren", "same", "2.0.0", 5), 409, "unknown_release")
        self.assertEqual([], self.post("/plans", "ops", {"day": 5, "slots": 5}, 201)["plan"]["upgrades"])
        scanned = self.post("/deployments/A1/scans", "scanner", reading(6, ("heron", "same", "2.0.0")))
        self.assertEqual("2.0.0", scanned["deployment"]["packages"][0]["version"])
        self.assertEqual(3, len(self.exposures()))
        self.assertEqual(first, self.ask("POST", "/yanks", "feed", yank, key=key))

    def test_05_freeze_and_yank_ordered_failures(self):
        self.release("heron", "held", "2.0", 5)
        body = {"deployment_id": "D.z", "from": 5, "until": 5, "day": 5}
        for role, status, code in ((None, 401, "unauthenticated"), ("feed", 403, "forbidden"),
                                   ("scanner", 403, "forbidden"), ("B", 404, "not_found")):
            self.denied("/freezes", role, body, status, code)
        first_key = s1.fresh()
        self.post("/freezes", "A", body, 201, key=first_key)
        self.denied("/freezes", "A", {**body, "day": 4}, 409, "idempotency_key_reuse", key=first_key)
        self.denied("/freezes", "A", {**body, "from": 4}, 422, "validation_failed", key=first_key)
        self.denied("/freezes", "ops", {**body, "deployment_id": "missing"}, 404, "not_found")
        self.post("/freezes", "ops", {**body, "until": 9}, 201, key=first_key)
        self.denied("/yanks", "feed", artifact("heron", "missing", "1", 4), 409, "stale_time")
        self.denied("/yanks", "ops", artifact("heron", "held", "2", 5), 403, "forbidden")
        self.denied("/yanks", None, artifact("heron", "held", "2", 5), 401, "unauthenticated")
        key = s1.fresh()
        missing = artifact("heron", "missing", "1", 5)
        first = self.ask("POST", "/yanks", "feed", missing, key=key)
        self.error(first, 409, "unknown_release")
        self.release("heron", "missing", "1", 6)
        self.assertEqual(first, self.ask("POST", "/yanks", "feed", missing, key=key))
        self.denied("/yanks", "feed", {**missing, "day": 6}, 409, "idempotency_key_reuse", key=key)
        self.denied("/yanks", "feed", {**missing, "day": 6, "extra": 1}, 422,
                    "validation_failed", key=key)
        choice = self.post("/yanks", "feed", {**missing, "day": 6}, key=s1.fresh())
        self.assertEqual(6, choice["yank"]["day"])

        for path, role, valid, examples in (
            ("/freezes", "A", body, {
                "deployment_id": [None, False, "", "d\n", "d/", "x" * 65],
                "day": [None, False, -1, 5.0, "5"], "from": [None, [], False, -1, 4, 5.0, "5"],
                "until": [None, [], True, -1, 4, 5.0, "5"],
            }),
            ("/yanks", "feed", artifact("heron", "held", "2", 6), {
                "day": [None, False, -1, 6.0, "6"], "package": [None, 1, "", "A", "x\n", "x" * 65],
            }),
        ):
            required = tuple(key for key in valid if key != "ecosystem")
            for label, modified in s1.variants(valid, required, examples):
                with self.subTest(path=path, change=label):
                    self.denied(path, role, modified, 422, "validation_failed")
            for wrong_key in (None, "", "k" * 201):
                self.error(self.ask("POST", path, role, valid, key=wrong_key), 422, "validation_failed")
            for malformed in (b"", b"{", b"[]", b"null", b"false"):
                self.error(self.ask("POST", path, role, raw=malformed, key=s1.fresh()),
                           422, "validation_failed")

    def test_06_stage2_export_preserves_new_effects_and_refusals(self):
        self.release("wren", "example", "0.0.0+original")
        self.release("wren", "example", "1.0.0+from-feed")
        self.release("wren", "example", "2.0.0+from-feed")
        self.post("/advisories", "feed", alert("wren", "example", "old", fixed="1.0.0"), 201)
        self.post("/deployments/D.z/scans", "scanner", reading(0, ("wren", "example", "0.0.0+scan")))
        remembered = []
        for path, role, body, expected in (
            ("/freezes", "A", {"deployment_id": "D.z", "from": 2, "until": 4, "day": 0}, 201),
            ("/yanks", "feed", artifact("wren", "example", "1.0.0+equivalent", 0), 200),
            ("/yanks", "feed", artifact("wren", "example", "1.0.0+same", 1), 409),
        ):
            key = s1.fresh()
            reply = self.ask("POST", path, role, body, key=key)
            self.decoded(reply, expected)
            remembered.append((path, role, body, key, reply))
        self.assertEqual([], self.post("/plans", "ops", {"day": 2, "slots": 3}, 201)["plan"]["upgrades"])
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        self.reset(self.fixture)
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        for path, role, body, key, reply in remembered:
            self.assertEqual(reply, self.ask("POST", path, role, body, key=key))
        self.assertEqual([], self.post("/plans", "ops", {"day": 4, "slots": 3}, 201)["plan"]["upgrades"])
        self.assertEqual([{"deployment_id": "D.z", **named("wren", "example"),
                           "version": "2.0.0+from-feed"}],
                         self.post("/plans", "ops", {"day": 5, "slots": 3}, 201)["plan"]["upgrades"])

    def test_07_stage1_bytes_and_historical_replies(self):
        if not s1.OPTIONS.previous_url:
            self.skipTest("requires a separately running copy of the accepted Stage 1 service")
        target = self.service
        self.service = s1.Service(s1.OPTIONS.previous_url)
        self.reset(self.fixture)
        cases = (
            ("/releases", "feed", s1.release(version="1.9.0"), 201),
            ("/releases", "feed", s1.release(version="1.10.0"), 201),
            ("/advisories/legacy/exploited", "feed", {"day": 0}, 404),
            ("/advisories", "feed", s1.advisory("legacy", day=1), 201),
            ("/deployments/D.z/scans", "scanner", s1.scan([("example", "1.9.0")], 2), 200),
            ("/advisories/legacy/exploited", "feed", {"day": 3}, 200),
            ("/deployments/D.z/changes", "ops", {"day": 4, "criticality": 5, "windows": [4, 5]}, 200),
            ("/plans", "ops", {"day": 4, "slots": 2}, 201),
            ("/deployments/D.z/scans", "scanner", s1.scan([("later", "1.0.0")], 4), 409),
            ("/tokens", "ops", {"role": "feed", "token": s1.fresh(), "day": 5}, 200),
        )
        remembered = []
        for path, role, body, status in cases:
            key = s1.fresh()
            reply = self.ask("POST", path, role, body, key=key)
            self.decoded(reply, status)
            remembered.append((path, role, body, key, reply))
        prior_feed = self.roles["feed"]
        self.roles["feed"] = cases[-1][2]["token"]
        self.post("/releases", "feed", s1.release("later", "1.0.0", 7), 201)
        legacy_summary = self.get("/summary")
        legacy_deployment = self.state()
        legacy_advisory = self.get("/advisories/legacy")["advisory"]
        legacy_exposures = self.exposures()
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        self.service = target
        self.decoded(self.ask("POST", "/_test/import", raw=archive[1]), 204)
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
        self.assertEqual(legacy_summary, self.get("/summary"))
        legacy_deployment["packages"] = [{"ecosystem": "plain", **row}
                                          for row in legacy_deployment["packages"]]
        self.assertEqual(legacy_deployment, self.state())
        self.assertEqual({"ecosystem": "plain", **legacy_advisory},
                         self.get("/advisories/legacy")["advisory"])
        self.assertEqual([{"ecosystem": "plain", **row} for row in legacy_exposures], self.exposures())
        for path, role, body, key, reply in remembered:
            with self.subTest(path=path, legacy_status=reply[0]):
                self.assertEqual(reply, self.ask("POST", path, role, body, key=key))
        path, role, body, key, _ = remembered[0]
        self.denied(path, role, {**body, "ecosystem": "plain"}, 409, "idempotency_key_reuse", key=key)
        self.roles["rotated"] = prior_feed
        self.error(self.ask("POST", "/releases", "rotated", s1.release(day=7), key=s1.fresh()),
                   401, "unauthenticated")
        self.denied("/plans", "ops", {"day": 4, "slots": 1}, 409, "stale_time")
        self.denied("/tokens", "ops", {"role": "feed", "token": prior_feed, "day": 7}, 409, "token_taken")
        current = json.loads(archive[1])
        if isinstance(current, dict):
            fields = [(len(value), key) for key, value in current.items() if isinstance(value, str) and value]
            if fields:
                _, key = max(fields)
                corrupt = copy.copy(current)
                corrupt[key] = ("A" if current[key][0] != "A" else "B") + current[key][1:]
                self.error(self.ask("POST", "/_test/import", body=corrupt), 422, "validation_failed")
                self.assertEqual(legacy_summary, self.get("/summary"))
        self.release("heron", "example", "1.9", 8)
        changed = self.post("/deployments/D.z/scans", "scanner",
                            reading(8, ("plain", "example", "1.9.0"), ("heron", "example", "1.9")))
        self.assertEqual(["heron", "plain"], [row["ecosystem"] for row in changed["deployment"]["packages"]])
        self.assertEqual(legacy_exposures[0]["fix_by"], self.exposures()[0]["fix_by"])

    def test_08_grouped_starting_policy_can_reuse_a_target(self):
        if not s1.OPTIONS.baseline:
            self.skipTest("requires the Stage 2 starting policy selected")
        self.reset(self.reset_body([s1.deployment("a", criticality=5), s1.deployment("b")]))
        for version in ("1.0", "2.0", "3.0"):
            self.release("heron", "stack", version)
        self.post("/advisories", "feed", alert("heron", "stack", "higher", "2", "3", severity=95), 201)
        self.post("/advisories", "feed", alert("heron", "stack", "lower", None, "2", severity=71), 201)
        self.post("/deployments/a/scans", "scanner", reading(0, ("heron", "stack", "2.0.0")))
        self.post("/deployments/b/scans", "scanner", reading(0, ("heron", "stack", "1")))
        self.assertEqual([{"deployment_id": name, **named("heron", "stack"), "version": "3.0"}
                          for name in ("a", "b")],
                         self.post("/plans", "ops", {"day": 0, "slots": 1}, 201)["plan"]["upgrades"])

    def test_09_simultaneous_new_mutations(self):
        at_capacity = s1.OPTIONS.group == "full"
        if at_capacity:
            teams = ("A", *[f"group-{index:02}" for index in range(1, 20)])
            fleet = [s1.deployment(f"rack-{index:03}", teams[index % len(teams)])
                     for index in range(300)]
            self.reset(self.reset_body(fleet, teams))
            hot = [("crane", "heron", "wren")[index % 3] for index in range(29)] + ["plain"]
            ecosystems = hot + [ECOSYSTEMS[index % 4] for index in range(70)]

            def version(ecosystem, number):
                return f"0.{number}" if ecosystem in ("crane", "heron") else f"0.0.{number}"

            installed = []
            for index, ecosystem in enumerate(ecosystems):
                package = f"p{index:03}"
                for number in range(30):
                    self.release(ecosystem, package, version(ecosystem, number))
                if index < 30:
                    installed.append((ecosystem, package, version(ecosystem, 28)))
            for index in range(600):
                ecosystem, package, _ = installed[index % 30]
                advisory = alert(ecosystem, package, f"volume-{index:03}",
                                 fixed=version(ecosystem, 29))
                self.post("/advisories", "feed", advisory, 201)
            for row in fleet:
                self.post(f"/deployments/{row['deployment_id']}/scans", "scanner",
                          reading(0, *installed))
            self.assertEqual(180000, self.get("/summary")["open_exposures"])
            day, package, published, alias, deployment_id = 179, "p000", "0.29", "0.29-00", "rack-000"
            for prior in range(day):
                self.post("/plans", "ops", {"day": prior, "slots": 0}, 201)
        else:
            day, package, published, alias, deployment_id = 0, "large", "1.0-0", "1.0-00", "D.z"
            self.release("crane", package, published)
        acknowledged = []
        for path, role, left, right, success in (
            ("/yanks", "feed", artifact("crane", package, published, day),
             artifact("crane", package, alias, day), 200),
            ("/freezes", "A", {"deployment_id": deployment_id, "from": day, "until": day + 2, "day": day},
             {"deployment_id": deployment_id, "from": day, "until": day + 3, "day": day}, 201),
        ):
            count = 50
            barrier = threading.Barrier(count)
            key = s1.fresh()

            def call(index):
                barrier.wait(timeout=5)
                body = left if index % 2 == 0 else right
                return self.ask("POST", path, role, body, key=key)

            with concurrent.futures.ThreadPoolExecutor(max_workers=count) as pool:
                replies = list(pool.map(call, range(count)))
            self.assertEqual(1, len(set(replies[::2])))
            self.assertEqual(1, len(set(replies[1::2])))
            groups = (replies[0], replies[1])
            self.assertEqual([success, 409], sorted(reply[0] for reply in groups))
            for reply in groups:
                if reply[0] == 409:
                    self.error(reply, 409, "idempotency_key_reuse")
            acknowledged.extend((path, role, key, body, reply)
                                for body, reply in zip((left, right), groups, strict=True))
        if at_capacity:
            plan = self.post("/plans", "ops", {"day": day, "slots": 1000}, 201)["plan"]
            expected = {(row["deployment_id"], ecosystem, package_name, version(ecosystem, 29))
                        for row in fleet if row["deployment_id"] != deployment_id
                        for ecosystem, package_name, _ in installed if package_name != package}
            actual = [(row["deployment_id"], row["ecosystem"], row["package"], row["version"])
                      for row in plan["upgrades"]]
            self.assertEqual(len(expected), len(actual))
            self.assertEqual([], sorted(expected - set(actual))[:3], "legal closers missing")
            self.assertEqual([], sorted(set(actual) - expected)[:3], "illegal upgrades included")
            grouped = {(ecosystem, package_name, release)
                       for _, ecosystem, package_name, release in actual if ecosystem != "plain"}
            plain = sum(ecosystem == "plain" for _, ecosystem, _, _ in actual)
            self.assertEqual(327, plain + len(grouped))
            self.assertEqual(180000, self.get("/summary")["open_exposures"])
            if s1.OPTIONS.container:
                s1.FailureBattery.hard_restart(self)
            for path, role, key, body, reply in acknowledged:
                self.assertEqual(reply, self.ask("POST", path, role, body, key=key))

    def test_10_maximum_stage1_archive(self):
        if s1.OPTIONS.group != "full" or not s1.OPTIONS.previous_url:
            self.skipTest("requires full mode and the frozen Stage 1 service")
        receiver = self.service
        self.service = s1.Service(s1.OPTIONS.previous_url)
        teams = tuple(f"team-{n:02}" for n in range(20))
        fleet = [s1.deployment(f"legacy-{n:03}", teams[n % len(teams)]) for n in range(300)]
        self.reset(self.reset_body(fleet, teams))
        for index in range(100):
            for version in range(30):
                self.post("/releases", "feed", s1.release(f"legacy-{index:03}", f"0.0.{version}"), 201)
        for index in range(600):
            item = s1.advisory(f"notice-{index:03}", package=f"legacy-{index % 30:03}",
                               ranges=[s1.ranged(fixed="0.0.29")])
            self.post("/advisories", "feed", item, 201)
        record = s1.scan([(f"legacy-{index:03}", "0.0.28") for index in range(30)])
        for row in fleet:
            self.post(f"/deployments/{row['deployment_id']}/scans", "scanner", record)
        body = {"day": 0, "slots": 1000}
        key = s1.fresh()
        historic = self.ask("POST", "/plans", "ops", body, key=key)
        self.assertEqual(1000, len(self.decoded(historic, 201)["plan"]["upgrades"]))
        for day in range(1, 180):
            self.post("/plans", "ops", {"day": day, "slots": 0}, 201)
        summary = self.get("/summary")
        self.assertEqual(180000, summary["open_exposures"])
        self.assertEqual(179, summary["day"])
        archive = self.ask("GET", "/_test/export")
        self.assertEqual(200, archive[0])
        self.service = receiver
        barrier = threading.Barrier(50)

        def restore(_index):
            barrier.wait(timeout=5)
            return self.ask("POST", "/_test/import", raw=archive[1])

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            self.assertTrue(all(reply == (204, b"") for reply in pool.map(restore, range(50))))
        self.assertEqual(summary, self.get("/summary"))
        records = self.exposures(limit=500)
        self.assertEqual(500, len(records))
        self.assertEqual({"plain"}, {row["ecosystem"] for row in records})
        self.assertEqual(historic, self.ask("POST", "/plans", "ops", body, key=key))
        if s1.OPTIONS.container:
            s1.FailureBattery.hard_restart(self)
            self.assertEqual(summary, self.get("/summary"))
            self.assertEqual(historic, self.ask("POST", "/plans", "ops", body, key=key))
        print(f"Maximum Stage 1 archive {len(archive[1])} bytes, historical plan {len(historic[1])} bytes",
              flush=True)


def plain_view(value):
    if isinstance(value, dict):
        return {key: plain_view(item) for key, item in value.items()
                if not (key == "ecosystem" and item == "plain" and "package" in value)}
    if isinstance(value, list):
        return [plain_view(item) for item in value]
    return value


class Stage1View(s1.Service):
    def request(self, method, path, *args, **kwargs):
        status, raw = super().request(method, path, *args, **kwargs)
        if not raw or path == "/health" or path.startswith("/_test/"):
            return status, raw
        return status, json.dumps(plain_view(json.loads(raw))).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--previous-url")
    parser.add_argument("--import-url")
    parser.add_argument("--container")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--group", choices=("contract", "smoke", "full"), default="smoke")
    parser.add_argument("--legacy", action="store_true", help="rerun the frozen Stage 1 tests")
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST")
    s1.OPTIONS = arguments = parser.parse_args()
    loader = unittest.TestLoader()
    s1.ready(s1.Service(arguments.url))
    if arguments.select:
        suite = unittest.TestSuite(loader.loadTestsFromName(name, module=__import__(__name__))
                                  for name in arguments.select)
    elif arguments.legacy:
        s1.Service = Stage1View
        suite = loader.loadTestsFromTestCase(s1.Contract)
        if arguments.group != "contract":
            suite.addTests(loader.loadTestsFromTestCase(s1.FailureBattery))
    else:
        suite = loader.loadTestsFromTestCase(Contract)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("Slowest response by route (seconds):")
    for route, seconds in sorted(s1.Service.timings.items()):
        print(f"  {route} {seconds:.6f}")
    return int(not result.wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
