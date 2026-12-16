import copy
import unittest
from unittest.mock import patch

import policy


def package(ecosystem, name, version):
    return {"ecosystem": ecosystem, "package": name, "version": version}


def deployment(deployment_id, packages, *, criticality=1, windows=(5,)):
    return {
        "deployment_id": deployment_id,
        "criticality": criticality,
        "windows": list(windows),
        "packages": packages,
    }


def releases(ecosystem, name, *versions):
    return [{**package(ecosystem, name, version), "day": 0} for version in versions]


def advisory(advisory_id, ecosystem, name, severity, *ranges, exploited_day=None):
    return {
        "advisory_id": advisory_id,
        "ecosystem": ecosystem,
        "package": name,
        "severity": severity,
        "ranges": [{"introduced": start, "fixed": stop} for start, stop in ranges],
        "published_day": 0,
        "exploited_day": exploited_day,
    }


def exposure(deployment_id, advisory, *, fix_by=30):
    return {
        "deployment_id": deployment_id,
        "ecosystem": advisory["ecosystem"],
        "package": advisory["package"],
        "advisory_id": advisory["advisory_id"],
        "fix_by": fix_by,
    }


def upgrade(deployment_id, ecosystem, name, version):
    return {"deployment_id": deployment_id, **package(ecosystem, name, version)}


def plan(snapshot, slots, mode="baseline", day=12):
    return policy.choose_upgrades(day, slots, *snapshot, policy=mode)


class PolicyTests(unittest.TestCase):
    def test_baseline_can_share_a_selected_version_after_using_last_slot(self):
        urgent = advisory("high", "heron", "libz", 100, ("1.5", "3.0"))
        regular = advisory("low", "heron", "libz", 20, (None, "2.0"))
        snapshot = (
            [
                deployment("high", [package("heron", "libz", "1.5")]),
                deployment("low", [package("heron", "libz", "1.0")]),
                deployment("out", [package("heron", "libz", "1.5")], windows=(6,)),
            ],
            releases("heron", "libz", "1.0", "1.5", "2.0", "3.0"),
            [urgent, regular],
            [
                exposure("high", urgent),
                exposure("high", regular),
                exposure("low", regular),
                exposure("out", urgent),
                exposure("out", regular),
            ],
        )
        self.assertEqual(
            plan(snapshot, 1),
            [
                upgrade("high", "heron", "libz", "3.0"),
                upgrade("low", "heron", "libz", "3.0"),
            ],
        )

    def test_baseline_uses_numeric_order_and_oldest_uncovered_release(self):
        row = advisory("a", "plain", "libz", 70, (None, "1.10.0"), ("1.10.0", "1.11.0"))
        snapshot = (
            [deployment("d", [package("plain", "libz", "1.9.0")])],
            releases("plain", "libz", "1.12.0", "1.9.0", "1.10.0", "1.11.0"),
            [row],
            [exposure("d", row)],
        )
        self.assertEqual(plan(snapshot, 1), [upgrade("d", "plain", "libz", "1.11.0")])

    def test_alternate_spelling_is_not_newer_and_target_keeps_release_spelling(self):
        row = advisory("a", "wren", "libz", 50, (None, "1.3.0+range"))
        snapshot = (
            [deployment("d", [package("wren", "libz", "1.2.0+scan")])],
            releases("wren", "libz", "1.2.0+feed", "1.3.0+release"),
            [row],
            [exposure("d", row)],
        )
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                self.assertEqual(
                    plan(snapshot, 1, mode),
                    [upgrade("d", "wren", "libz", "1.3.0+release")],
                )

    def test_running_version_can_be_missing_from_eligible_releases(self):
        row = advisory("a", "crane", "libz", 80, (None, "2:0.8"))
        snapshot = (
            [deployment("d", [package("crane", "libz", "2:0.7-00")])],
            releases("crane", "libz", "1:9.9", "2:0.8-001"),
            [row],
            [exposure("d", row)],
        )
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                self.assertEqual(
                    plan(snapshot, 1, mode),
                    [upgrade("d", "crane", "libz", "2:0.8-001")],
                )

    def test_grouped_slot_is_scoped_to_ecosystem_package_and_version(self):
        heron = advisory("heron", "heron", "libz", 70, (None, "2.0"))
        heron_new = advisory("heron-new", "heron", "libz", 80, ("2.0", "2.1"))
        crane = advisory("crane", "crane", "libz", 60, (None, "2.0"))
        snapshot = (
            [
                deployment(f"d{i}", [package("heron", "libz", "1.0")])
                for i in range(1, 4)
            ]
            + [
                deployment(
                    "d4",
                    [package("heron", "libz", "2.0"), package("crane", "libz", "1.0")],
                )
            ],
            releases("heron", "libz", "1.0", "2.0", "2.1")
            + releases("crane", "libz", "1.0", "2.0"),
            [heron, heron_new, crane],
            [exposure(f"d{i}", heron) for i in range(1, 4)]
            + [exposure("d4", heron_new), exposure("d4", crane)],
        )
        result = plan(snapshot, 3)
        expected = [upgrade(f"d{i}", "heron", "libz", "2.0") for i in range(1, 4)]
        expected += [
            upgrade("d4", "heron", "libz", "2.1"),
            upgrade("d4", "crane", "libz", "2.0"),
        ]
        self.assertCountEqual(result, expected)

    def test_candidate_combines_group_benefits_and_avoids_new_exposures(self):
        group = advisory("group", "heron", "libz", 60, (None, "2.0"))
        new = advisory("new", "heron", "libz", 100, ("3.0", None))
        plain = advisory("single", "plain", "libz", 80, (None, "2.0.0"))
        snapshot = (
            [
                deployment(
                    "d1",
                    [
                        package("heron", "libz", "1.0"),
                        package("plain", "libz", "1.0.0"),
                    ],
                ),
                deployment(
                    "d2",
                    [
                        package("heron", "libz", "1.0"),
                        package("plain", "libz", "1.0.0"),
                    ],
                ),
            ],
            releases("heron", "libz", "1.0", "2.0", "3.0")
            + releases("plain", "libz", "1.0.0", "2.0.0"),
            [group, new, plain],
            [exposure(dep, row) for dep in ("d1", "d2") for row in (group, plain)],
        )
        unchanged = copy.deepcopy(snapshot)
        self.assertEqual(plan(snapshot, 1), [upgrade("d1", "plain", "libz", "2.0.0")])
        self.assertEqual(
            plan(snapshot, 1, "candidate"),
            [
                upgrade("d1", "heron", "libz", "2.0"),
                upgrade("d2", "heron", "libz", "2.0"),
            ],
        )
        self.assertEqual(len(plan(snapshot, 3, "candidate")), 4)
        self.assertEqual(snapshot, unchanged)

    def test_candidate_keeps_fix_by_when_target_still_affected(self):
        kept = advisory("kept", "heron", "libz", 80, (None, "2"), ("3", None))
        closed = advisory("closed", "heron", "libz", 20, (None, "2"))
        fresh = advisory("new", "heron", "libz", 90, ("2", "3"))
        snapshot = (
            [
                deployment("overdue", [package("heron", "libz", "1")]),
                deployment("on-time", [package("heron", "libz", "1")]),
            ],
            releases("heron", "libz", "1", "2", "3"),
            [kept, closed, fresh],
            [
                exposure("overdue", kept, fix_by=39),
                exposure("on-time", kept, fix_by=40),
                exposure("overdue", closed, fix_by=180),
                exposure("on-time", closed, fix_by=180),
            ],
        )
        self.assertEqual(
            plan(snapshot, 2, "candidate", day=40),
            [
                upgrade("overdue", "heron", "libz", "2"),
                upgrade("on-time", "heron", "libz", "3"),
            ],
        )

    def test_candidate_shares_neutral_upgrades_and_preserves_closure_priority(self):
        closeable = advisory("close", "heron", "libz", 50, (None, "2"))
        regression = advisory("future", "crane", "worker", 90, ("3", None))
        snapshot = (
            [
                deployment("a", [package("heron", "libz", "1")]),
                deployment(
                    "b",
                    [package("heron", "libz", "2"), package("crane", "worker", "1")],
                ),
                deployment(
                    "c",
                    [
                        package("crane", "worker", "1"),
                        package("plain", "libz", "1.0.0"),
                    ],
                ),
            ],
            releases("heron", "libz", "1", "2", "3")
            + releases("crane", "worker", "1", "2", "3")
            + releases("plain", "libz", "1.0.0", "2.0.0"),
            [closeable, regression],
            [exposure("a", closeable)],
        )
        first_slot = [
            upgrade("a", "heron", "libz", "3"),
            upgrade("b", "heron", "libz", "3"),
        ]
        second_slot = [
            upgrade("b", "crane", "worker", "2"),
            upgrade("c", "crane", "worker", "2"),
        ]
        self.assertEqual(plan(snapshot, 1, "candidate"), first_slot)
        self.assertEqual(plan(snapshot, 2, "candidate"), first_slot + second_slot)
        self.assertEqual(plan(snapshot, 2), [upgrade("a", "heron", "libz", "2")])

    def test_candidate_can_preventively_upgrade_when_no_exposures_are_open(self):
        snapshot: tuple[list[dict], list[dict], list[dict], list[dict]] = (
            [deployment("d", [package("wren", "libz", "1.0.0")])],
            releases("wren", "libz", "1.0.0", "2.0.0"),
            [],
            [],
        )
        self.assertEqual(
            plan(snapshot, 1, "candidate"), [upgrade("d", "wren", "libz", "2.0.0")]
        )
        self.assertEqual(plan(snapshot, 1), [])

    def test_candidate_output_is_checked_before_falling_back_to_baseline(self):
        row = advisory("a", "heron", "libz", 50, (None, "2"))
        plain = advisory("p", "plain", "libz", 40, (None, "2.0.0"))
        snapshot = (
            [
                deployment(
                    "d",
                    [package("heron", "libz", "1"), package("plain", "libz", "1.0.0")],
                ),
                deployment("b", [package("heron", "libz", "1")]),
            ],
            releases("heron", "libz", "1", "2", "3")
            + releases("plain", "libz", "1.0.0", "2.0.0"),
            [row, plain],
            [exposure("d", row), exposure("b", row), exposure("d", plain)],
        )
        expected = [
            upgrade("b", "heron", "libz", "2"),
            upgrade("d", "heron", "libz", "2"),
        ]
        invalid = [
            None,
            [],
            [upgrade("d", "heron", "libz", "2.0")],
            [upgrade("d", "heron", "libz", "1")],
            [upgrade("outside", "heron", "libz", "2")],
            [upgrade("d", "heron", "libz", "2"), upgrade("d", "heron", "libz", "3")],
            [
                upgrade("b", "heron", "libz", "2"),
                upgrade("d", "plain", "libz", "2.0.0"),
            ],
        ]
        for proposal in invalid:
            with (
                self.subTest(proposal=proposal),
                patch.object(policy, "_candidate", return_value=proposal),
            ):
                self.assertEqual(plan(snapshot, 1, "candidate"), expected)
        self.assertEqual(plan(snapshot, 0, "candidate"), [])


if __name__ == "__main__":
    unittest.main()
