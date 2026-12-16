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


def release(ecosystem, name, version, *requires, yanked=False):
    return {
        **package(ecosystem, name, version),
        "day": 0,
        "requires": [
            {"package": target, "range": {"introduced": low, "fixed": high}}
            for target, low, high in requires
        ],
        "yanked": yanked,
    }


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
    def test_shared_exposure_rows_preserve_flat_plan_order(self):
        class ExposureGroups:
            def __init__(self, groups):
                self.groups = groups

            def __iter__(self):
                raise AssertionError("shared rows were flattened")

        inventory = [package("wren", "lib", "1.0.0")]
        fleet = [
            deployment("out", inventory, windows=(6,)),
            deployment("a", inventory),
            deployment("b", inventory, criticality=2),
        ]
        available = releases("wren", "lib", "1.0.0", "2.0.0", "3.0.0")
        active = advisory("active", "wren", "lib", 80, (None, "2.0.0"))
        accepted = advisory("accepted", "wren", "lib", 90, (None, "3.0.0"))
        shared_rows = (
            exposure("out", active),
            {**exposure("out", accepted, fix_by=7), "accepted_until": 12},
        )
        flat = [
            {**row, "deployment_id": d["deployment_id"]}
            for d in fleet
            for row in shared_rows
        ]
        grouped = ExposureGroups([(d["deployment_id"], shared_rows) for d in fleet])
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                old = plan((fleet, available, [active, accepted], flat), 1, mode)
                new = plan((fleet, available, [active, accepted], grouped), 1, mode)
                self.assertEqual(new, old)

    def test_starting_policy_ignores_acceptance_through_its_last_day(self):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "lib")]
        available = releases("plain", "app", "1.0.0", "2.0.0") + releases(
            "plain", "lib", "1.0.0", "2.0.0"
        )
        accepted = advisory("accepted", "plain", "app", 100, (None, "2.0.0"))
        active = advisory("active", "plain", "lib", 50, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory, windows=(5, 6))],
            available,
            [accepted, active],
            [
                {**exposure("d", accepted, fix_by=7), "accepted_until": 12},
                exposure("d", active),
            ],
        )
        self.assertEqual(plan(snapshot, 1), [upgrade("d", "plain", "lib", "2.0.0")])
        self.assertEqual(plan(snapshot, 2), [upgrade("d", "plain", "lib", "2.0.0")])
        self.assertEqual(
            plan(snapshot, 1, day=13), [upgrade("d", "plain", "app", "2.0.0")]
        )

    def test_candidate_does_not_charge_retained_accepted_risk(self):
        inventory = [package("plain", "lib", "1.0.0")]
        available = releases("plain", "lib", "1.0.0", "2.0.0", "3.0.0")
        active = advisory("active", "plain", "lib", 80, (None, "2.0.0"))
        accepted = advisory("accepted", "plain", "lib", 90, (None, "3.0.0"))
        introduced = advisory("introduced", "plain", "lib", 20, ("3.0.0", None))
        rows = [exposure("d", active), exposure("d", accepted, fix_by=7)]
        snapshot = (
            [deployment("d", inventory)],
            available,
            [active, accepted, introduced],
            rows,
        )
        self.assertEqual(
            plan(snapshot, 1, "candidate"), [upgrade("d", "plain", "lib", "3.0.0")]
        )
        rows[1]["accepted_until"] = 12
        self.assertEqual(
            plan(snapshot, 1, "candidate"), [upgrade("d", "plain", "lib", "2.0.0")]
        )

    def test_accepted_exposure_can_be_moved_as_required_bundle_support(self):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "lib")]
        available = releases("plain", "lib", "1.0.0", "2.0.0") + [
            release("plain", "app", "1.0.0", ("lib", None, "2.0.0")),
            release("plain", "app", "2.0.0", ("lib", "2.0.0", None)),
        ]
        accepted = advisory("accepted", "plain", "app", 100, (None, "2.0.0"))
        active = advisory("active", "plain", "lib", 50, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [accepted, active],
            [{**exposure("d", accepted), "accepted_until": 30}, exposure("d", active)],
        )
        expected = [upgrade("d", "plain", name, "2.0.0") for name in ("app", "lib")]
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                self.assertEqual(plan(snapshot, 1, mode), [])
                self.assertEqual(plan(snapshot, 2, mode), expected)

    def test_candidate_keeps_plan_order_with_certified_requirements(self):
        inventory = [package("wren", name, "1.0.0") for name in ("app", "lib")]
        available = [
            release("wren", "app", "1.0.0", ("lib", "1.0.0", None)),
            release("wren", "lib", "1.0.0"),
            release("wren", "lib", "2.0.0", ("app", "1.0.0", None)),
            release("wren", "lib", "3.0.0"),
        ]
        active = advisory("active", "wren", "lib", 80, (None, "2.0.0"))
        accepted = advisory("accepted", "wren", "lib", 90, (None, "3.0.0"))
        introduced = advisory("introduced", "wren", "lib", 20, ("3.0.0", None))
        deployments = [deployment("a", inventory), deployment("b", inventory)]
        snapshot = (
            deployments,
            available,
            [active, accepted, introduced],
            [
                row
                for dep in deployments
                for row in (
                    exposure(dep["deployment_id"], active),
                    {**exposure(dep["deployment_id"], accepted), "accepted_until": 30},
                )
            ],
        )
        self.assertTrue(
            policy.Catalog(12, available).requirements_always_hold(deployments, 12)
        )
        with patch.object(
            policy.Catalog, "requirements_always_hold", return_value=False
        ):
            reference = plan(snapshot, 1, "candidate")
        self.assertEqual(plan(snapshot, 1, "candidate"), reference)
        self.assertEqual(
            reference, [upgrade(dep, "wren", "lib", "2.0.0") for dep in "ab"]
        )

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

    def test_baseline_reuses_the_walk_when_every_requirement_always_holds(self):
        inventory = [package("wren", name, "1.0.0") for name in ("app", "lib")]
        available = releases("wren", "lib", "1.0.0", "2.0.0", "3.0.0") + [
            release("wren", "app", version, ("lib", "1.0.0", "4.0.0"))
            for version in ("1.0.0", "2.0.0")
        ]
        risks = [advisory(name, "wren", "lib", 80, (None, "2.0.0")) for name in "ab"]
        deployments = [deployment("a", inventory), deployment("b", inventory)]
        snapshot = (
            deployments,
            available,
            risks,
            [
                exposure(dep["deployment_id"], risk)
                for dep in deployments
                for risk in risks
            ],
        )
        self.assertTrue(
            policy.Catalog(12, available).requirements_always_hold(deployments, 12)
        )
        with patch.object(
            policy.Catalog, "requirements_always_hold", return_value=False
        ):
            reference = plan(snapshot, 1)
        self.assertEqual(plan(snapshot, 1), reference)
        self.assertEqual(
            reference, [upgrade(name, "wren", "lib", "2.0.0") for name in "ab"]
        )
        available.append(release("wren", "app", "3.0.0", ("lib", "1.0.0", "3.0.0")))
        self.assertFalse(
            policy.Catalog(12, available).requirements_always_hold(deployments, 12)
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


class DependencyTests(unittest.TestCase):
    def test_candidate_accounts_for_risk_opened_by_a_supporting_upgrade(self):
        deployments = [
            deployment(
                "bundle", [package("plain", name, "1.0.0") for name in ("app", "lib")]
            ),
            deployment("single", [package("plain", "other", "1.0.0")]),
        ]
        available = [
            release("plain", "app", "1.0.0", ("lib", None, "2.0.0")),
            release("plain", "app", "2.0.0", ("lib", "2.0.0", None)),
            *releases("plain", "lib", "1.0.0", "2.0.0"),
            *releases("plain", "other", "1.0.0", "2.0.0"),
        ]
        lib = advisory("lib-risk", "plain", "lib", 90, (None, "2.0.0"))
        other = advisory("other-risk", "plain", "other", 60, (None, "2.0.0"))
        introduced = advisory("app-risk", "plain", "app", 100, ("2.0.0", None))
        snapshot = (
            deployments,
            available,
            [lib, other, introduced],
            [exposure("bundle", lib), exposure("single", other)],
        )
        self.assertEqual(
            plan(snapshot, 2, "candidate"),
            [upgrade("single", "plain", "other", "2.0.0")],
        )

    def test_candidate_uses_the_best_compatible_alternative_to_blocked_target(self):
        inventory = [package("heron", "app", "1"), package("heron", "lib", "1")]
        available = releases("heron", "lib", "1", "2", "2.1", "3") + [
            release("heron", "app", "1", ("lib", None, "3")),
        ]
        risk = advisory("lib-risk", "heron", "lib", 90, (None, "2"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        self.assertEqual(plan(snapshot, 1), [upgrade("d", "heron", "lib", "2")])
        self.assertEqual(
            plan(snapshot, 1, "candidate"), [upgrade("d", "heron", "lib", "2.1")]
        )

    def test_baseline_repeats_singletons_after_a_supporting_upgrade(self):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "lib")]
        available = [
            release("plain", "app", "1.0.0"),
            release("plain", "app", "2.0.0", ("lib", "2.0.0", None)),
            release("plain", "lib", "1.0.0"),
            release("plain", "lib", "2.0.0"),
        ]
        app = advisory("app", "plain", "app", 90, (None, "2.0.0"))
        lib = advisory("lib", "plain", "lib", 70, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [app, lib],
            [exposure("d", app), exposure("d", lib)],
        )
        self.assertEqual(
            plan(snapshot, 2),
            [
                upgrade("d", "plain", "lib", "2.0.0"),
                upgrade("d", "plain", "app", "2.0.0"),
            ],
        )

    def test_an_earlier_upgrade_can_add_an_incoming_requirement(self):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "lib")]
        available = [
            release("plain", "app", "1.0.0"),
            release("plain", "app", "2.0.0", ("lib", None, "2.0.0")),
            release("plain", "lib", "1.0.0"),
            release("plain", "lib", "2.0.0"),
        ]
        app = advisory("app", "plain", "app", 90, (None, "2.0.0"))
        lib = advisory("lib", "plain", "lib", 70, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [app, lib],
            [exposure("d", app), exposure("d", lib)],
        )
        self.assertEqual(plan(snapshot, 2), [upgrade("d", "plain", "app", "2.0.0")])

    def test_simultaneous_bundle_repairs_every_incoming_requirement(self):
        inventory = [
            package("plain", name, "1.0.0") for name in ("api", "lib", "worker")
        ]
        available = [
            release("plain", "lib", "1.0.0"),
            release("plain", "lib", "1.1.0"),
            release("plain", "lib", "2.0.0"),
            release("plain", "api", "1.0.0", ("lib", None, "1.1.0")),
            release("plain", "worker", "1.0.0", ("lib", None, "1.1.0")),
            release("plain", "api", "2.0.0", ("lib", "1.1.0", None)),
            release("plain", "worker", "2.0.0", ("lib", "1.1.0", "2.0.0")),
        ]
        risk = advisory("lib-risk", "plain", "lib", 90, (None, "1.1.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        expected = [
            upgrade("d", "plain", "api", "2.0.0"),
            upgrade("d", "plain", "lib", "1.1.0"),
            upgrade("d", "plain", "worker", "2.0.0"),
        ]
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                self.assertEqual(plan(snapshot, 2, mode), [])
                self.assertEqual(plan(snapshot, 3, mode), expected)

    def test_baseline_minimizes_bundle_size_across_root_versions(self):
        inventory = [
            package("plain", name, "1.0.0") for name in ("app", "lib", "helper")
        ]
        available = (
            releases("plain", "lib", "1.0.0", "2.0.0")
            + releases("plain", "helper", "1.0.0", "2.0.0")
            + [
                release("plain", "app", "1.0.0"),
                release(
                    "plain",
                    "app",
                    "2.0.0",
                    ("lib", "2.0.0", None),
                    ("helper", "2.0.0", None),
                ),
                release("plain", "app", "3.0.0", ("lib", "2.0.0", None)),
            ]
        )
        risk = advisory("app-risk", "plain", "app", 80, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        self.assertEqual(
            plan(snapshot, 3),
            [
                upgrade("d", "plain", "app", "3.0.0"),
                upgrade("d", "plain", "lib", "2.0.0"),
            ],
        )

    def test_cycle_reuses_shared_slots_for_every_deployment(self):
        names = [f"ring-{index:02d}" for index in range(30)]
        inventory = [package("wren", name, "1.0.0") for name in names]
        available = []
        for name, required in zip(names, names[1:] + names[:1]):
            available.append(release("wren", name, "1.0.0", (required, None, "2.0.0")))
            available.append(release("wren", name, "2.0.0", (required, "2.0.0", None)))
        risks = [advisory(name, "wren", name, 90, (None, "2.0.0")) for name in names]
        deployment_ids = ("a", "b")
        snapshot = (
            [deployment(dep, inventory) for dep in deployment_ids],
            available,
            risks,
            [exposure(dep, risk) for dep in deployment_ids for risk in risks],
        )
        expected = [
            upgrade(dep, "wren", name, "2.0.0")
            for dep in deployment_ids
            for name in names
        ]
        for mode in ("baseline", "candidate"):
            with self.subTest(mode=mode):
                self.assertEqual(plan(snapshot, 29, mode), [])
                self.assertEqual(plan(snapshot, 31, mode), expected)

    def test_bundle_restarts_the_singleton_walk_on_its_deployment(self):
        inventory = [package("plain", name, "1.0.0") for name in "abcde"]
        available = [release("plain", "c", "1.0.0")]
        for name, required in (("a", "b"), ("b", "a"), ("d", "e"), ("e", "d")):
            available.append(release("plain", name, "1.0.0", (required, None, "2.0.0")))
            available.append(release("plain", name, "2.0.0", (required, "2.0.0", None)))
        available.append(release("plain", "c", "2.0.0", ("b", "2.0.0", None)))
        risks = [
            advisory(name, "plain", name, severity, (None, "2.0.0"))
            for name, severity in (("a", 90), ("d", 80), ("c", 70))
        ]
        snapshot = (
            [deployment("dep", inventory)],
            available,
            risks,
            [exposure("dep", risk) for risk in risks],
        )
        self.assertEqual(
            plan(snapshot, 4),
            [upgrade("dep", "plain", name, "2.0.0") for name in "abc"],
        )

    def test_yanked_running_alias_still_imposes_its_requirements(self):
        inventory = [
            package("wren", "app", "1.0.0+scan"),
            package("wren", "lib", "1.0.0"),
        ]
        available = [
            release(
                "wren", "app", "1.0.0+published", ("lib", None, "2.0.0"), yanked=True
            ),
            release("wren", "app", "2.0.0", yanked=True),
            release("wren", "lib", "1.0.0"),
            release("wren", "lib", "2.0.0"),
        ]
        risk = advisory("lib-risk", "wren", "lib", 90, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        self.assertEqual(plan(snapshot, 20), [])
        self.assertEqual(plan(snapshot, 20, "candidate"), [])

    def test_bundle_uses_a_previously_selected_shared_slot(self):
        available = [
            release("wren", "lib", "1.0.0"),
            release("wren", "lib", "2.0.0"),
            release("wren", "app", "1.0.0", ("lib", None, "2.0.0")),
            release("wren", "app", "2.0.0", ("lib", "2.0.0", None)),
        ]
        free = deployment("a", [package("wren", "lib", "1.0.0")], criticality=2)
        constrained = deployment(
            "b", [package("wren", "app", "1.0.0"), package("wren", "lib", "1.0.0")]
        )
        risk = advisory("lib-risk", "wren", "lib", 50, (None, "2.0.0"))
        snapshot = (
            [free, constrained],
            available,
            [risk],
            [exposure("a", risk), exposure("b", risk)],
        )
        first = [upgrade("a", "wren", "lib", "2.0.0")]
        self.assertEqual(plan(snapshot, 1), first)
        self.assertEqual(
            plan(snapshot, 2),
            first
            + [
                upgrade("b", "wren", "app", "2.0.0"),
                upgrade("b", "wren", "lib", "2.0.0"),
            ],
        )

    def test_preexisting_broken_requirement_between_unchanged_packages_is_allowed(self):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "other")]
        available = [
            release("plain", "app", "1.0.0", ("missing", None, None)),
            release("plain", "other", "1.0.0"),
            release("plain", "other", "2.0.0"),
        ]
        risk = advisory("other-risk", "plain", "other", 60, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        self.assertEqual(plan(snapshot, 1), [upgrade("d", "plain", "other", "2.0.0")])

    def test_search_backtracks_a_supporting_version_that_creates_an_impossible_requirement(
        self,
    ):
        inventory = [package("plain", name, "1.0.0") for name in ("app", "lib")]
        available = [
            release("plain", "app", "1.0.0"),
            release("plain", "app", "2.0.0", ("lib", "2.0.0", None)),
            release("plain", "lib", "1.0.0"),
            release("plain", "lib", "2.0.0", ("missing", None, None)),
            release("plain", "lib", "3.0.0", ("app", "2.0.0", None)),
        ]
        risk = advisory("app-risk", "plain", "app", 60, (None, "2.0.0"))
        snapshot = (
            [deployment("d", inventory)],
            available,
            [risk],
            [exposure("d", risk)],
        )
        self.assertEqual(
            plan(snapshot, 2),
            [
                upgrade("d", "plain", "app", "2.0.0"),
                upgrade("d", "plain", "lib", "3.0.0"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
