"""Unit tests for the planner snapshot interface."""

import copy
import random
import unittest
from unittest.mock import patch

import planner


def release(version, package="libz"):
    return {"package": package, "version": version, "day": 0}


def advisory(advisory_id, ranges, severity=70, exploited_day=None, package="libz"):
    return {
        "advisory_id": advisory_id,
        "package": package,
        "severity": severity,
        "likelihood": 120,
        "published_day": 0,
        "exploited_day": exploited_day,
        "ranges": [{"introduced": start, "fixed": end} for start, end in ranges],
    }


def deployment(deployment_id, version, windows=(0,), criticality=1, package="libz"):
    return {
        "deployment_id": deployment_id,
        "team_id": "t1",
        "criticality": criticality,
        "windows": list(windows),
        "packages": [{"package": package, "version": version}],
        "last_scan_day": 0,
    }


def exposure(deployment_id, advisory_id, version="1.0.0", fix_by=30, package="libz"):
    return {
        "deployment_id": deployment_id,
        "advisory_id": advisory_id,
        "package": package,
        "version": version,
        "opened_day": 0,
        "fix_by": fix_by,
        "exploited": False,
        "overdue": False,
    }


def upgrade(deployment_id, version, package="libz"):
    return {"deployment_id": deployment_id, "package": package, "version": version}


def affected(version, ranges):
    value = tuple(map(int, version.split(".")))
    for row in ranges:
        start, end = row["introduced"], row["fixed"]
        lower = tuple(map(int, start.split("."))) if start is not None else None
        upper = tuple(map(int, end.split("."))) if end is not None else None
        if (lower is None or lower <= value) and (upper is None or value < upper):
            return True
    return False


class PlannerTest(unittest.TestCase):
    def test_baseline_orders_ties_and_uses_oldest_numeric_target(self):
        scenario = {
            "day": 7,
            "slots": 2,
            "deployments": [
                deployment("z", "1.9.0"),
                deployment("a", "1.9.0"),
                deployment("excluded", "1.9.0", windows=(1,), criticality=5),
            ],
            "releases": list(map(release, ["2.0.0", "1.9.0", "1.11.0", "1.10.0"])),
            "advisories": [
                advisory("B", [(None, "1.11.0")]),
                advisory("A", [(None, "1.10.0")]),
            ],
            "exposures": [
                exposure(dep, adv, "1.9.0")
                for dep in ("z", "a", "excluded")
                for adv in ("B", "A")
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("a", "1.10.0"), upgrade("z", "1.10.0")],
        )

    def test_fix_day_is_inclusive_and_exploitation_uses_the_plan_day(self):
        advisories = [
            advisory("A", [(None, "2.0.0")], 80, 7, "a"),
            advisory("B", [(None, "2.0.0")], 90, None, "b"),
        ]
        exposures = [
            exposure("a", "A", fix_by=7, package="a"),
            exposure("b", "B", fix_by=6, package="b"),
        ]
        scenario = {
            "day": 7,
            "slots": 1,
            "deployments": [
                deployment("a", "1.0.0", package="a"),
                deployment("b", "1.0.0", package="b"),
            ],
            "releases": [release(v, p) for p in ("a", "b") for v in ("1.0.0", "2.0.0")],
            "advisories": advisories,
            "exposures": exposures,
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("a", "2.0.0", "a")],
        )
        advisories[0]["exploited_day"] = None
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("b", "2.0.0", "b")],
        )
        exposures[1]["fix_by"] = 7
        advisories[1]["severity"] = 80
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("a", "2.0.0", "a")],
        )

    def test_overlapping_ranges_and_zero_weight_still_use_one_slot(self):
        scenario = {
            "day": 0,
            "slots": 1000,
            "deployments": [deployment("d", "1.0.0")],
            "releases": list(map(release, ["1.0.0", "2.0.0", "3.0.0", "4.0.0"])),
            "advisories": [
                advisory("A", [(None, "3.0.0"), ("2.0.0", "4.0.0"), ("5.0.0", None)], 0)
            ],
            "exposures": [exposure("d", "A")],
        }
        before = copy.deepcopy(scenario)
        for policy in ("baseline", "optimized"):
            self.assertEqual(
                planner.choose_upgrades(**scenario, policy=policy),
                [upgrade("d", "4.0.0")],
            )
            self.assertEqual(scenario, before)
        scenario["slots"] = 0
        self.assertEqual(planner.choose_upgrades(**scenario), [])

    def test_optimized_target_accounts_for_all_closures_and_openings(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [deployment("d", "1.0.0")],
            "releases": list(map(release, ["1.0.0", "2.0.0", "3.0.0"])),
            "advisories": [
                advisory("A", [(None, "2.0.0")], 90),
                advisory("B", [(None, "3.0.0")], 80),
                advisory("C", [("2.0.0", "3.0.0")], 100, 0),
            ],
            "exposures": [exposure("d", name) for name in ("A", "B")],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("d", "2.0.0")],
        )
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="optimized"),
            [upgrade("d", "3.0.0")],
        )
        with patch.object(planner, "_optimized_choices", return_value=[]):
            self.assertEqual(
                planner.choose_upgrades(**scenario, policy="optimized"),
                [upgrade("d", "2.0.0")],
            )

    def test_optimized_schedule_accounts_for_a_less_frequent_window(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("frequent", "1.0.0", windows=(0, 1), criticality=5),
                deployment("infrequent", "1.0.0", windows=(0, 6), criticality=4),
                deployment("bridge", "1.0.0", windows=(1, 6)),
            ],
            "releases": [release("1.0.0"), release("2.0.0")],
            "advisories": [advisory("A", [(None, "2.0.0")], 90)],
            "exposures": [
                exposure(name, "A") for name in ("frequent", "infrequent", "bridge")
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("frequent", "2.0.0")],
        )
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="optimized"),
            [upgrade("infrequent", "2.0.0")],
        )

    def test_spare_slots_use_safe_targets_after_all_repairs(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("repair", "1.0.0"),
                deployment("prevent", "1.0.0", criticality=5, package="libc"),
                deployment("closed-window", "1.0.0", windows=(1,), package="libc"),
            ],
            "releases": [
                release(version, package)
                for package, count in (("libz", 2), ("libc", 3))
                for version in (f"{part}.0.0" for part in range(1, count + 1))
            ],
            "advisories": [
                advisory("A", [(None, "2.0.0")]),
                advisory("B", [("3.0.0", None)], package="libc"),
            ],
            "exposures": [exposure("repair", "A")],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario), [upgrade("repair", "2.0.0")]
        )
        scenario["slots"] = 3
        self.assertEqual(
            planner.choose_upgrades(**scenario),
            [upgrade("repair", "2.0.0"), upgrade("prevent", "2.0.0", "libc")],
        )
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("repair", "2.0.0")],
        )

    def test_randomized_baseline_and_optimized_fill(self):
        randomizer = random.Random(9476)
        versions = [f"1.{n}.0" for n in range(12)]
        for run in range(40):
            rows = []
            for index in range(9):
                ranges = []
                for _ in range(randomizer.randint(1, 4)):
                    left, right = sorted(
                        randomizer.sample(range(-1, len(versions) + 1), 2)
                    )
                    ranges.append(
                        (
                            None if left == -1 else versions[left],
                            None if right == len(versions) else versions[right],
                        )
                    )
                rows.append(advisory(f"a{index}", ranges, randomizer.randint(0, 100)))
            deployments, exposures, expected = [], [], []
            selectable: dict[str, set[str]] = {}
            for index in range(10):
                name = f"d{index}"
                running_index = randomizer.randrange(len(versions))
                current = versions[running_index]
                deployments.append(deployment(name, current))
                for row in rows:
                    if not affected(current, row["ranges"]):
                        continue
                    advisory_id = row["advisory_id"]
                    exposures.append(exposure(name, advisory_id, current))
                    targets = [
                        version
                        for version in versions[running_index + 1 :]
                        if not affected(version, row["ranges"])
                    ]
                    if targets:
                        expected.append(
                            (-row["severity"], name, advisory_id, targets[0])
                        )
                        selectable.setdefault(name, set()).update(targets)

            slots = randomizer.randint(1, len(deployments))
            seen = set()
            baseline = []
            for _, name, _, target in sorted(expected):
                if name not in seen:
                    baseline.append(upgrade(name, target))
                    seen.add(name)
            scenario = {
                "day": 0,
                "slots": slots,
                "deployments": deployments,
                "releases": list(map(release, versions)),
                "advisories": rows,
                "exposures": exposures,
            }
            with self.subTest(run=run):
                self.assertEqual(
                    planner.choose_upgrades(**scenario, policy="baseline"),
                    baseline[:slots],
                )
                optimized = planner.choose_upgrades(**scenario)
                chosen = {item["deployment_id"]: item["version"] for item in optimized}
                self.assertEqual(
                    len(chosen.keys() & selectable.keys()), min(slots, len(selectable))
                )
                self.assertLessEqual(len(chosen), slots)
                self.assertEqual(len(optimized), len(chosen))
                installed = {
                    row["deployment_id"]: row["packages"][0]["version"]
                    for row in deployments
                }
                for name, target in chosen.items():
                    if name in selectable:
                        self.assertIn(target, selectable[name])
                    else:
                        self.assertGreater(
                            versions.index(target), versions.index(installed[name])
                        )
                        self.assertFalse(
                            any(
                                affected(installed[name], row["ranges"])
                                or affected(target, row["ranges"])
                                for row in rows
                            )
                        )


if __name__ == "__main__":
    unittest.main()
