"""Unit tests for the planner snapshot interface."""

import copy
import random
import unittest
from unittest.mock import patch

import planner


def release(version, package="libz", ecosystem="plain"):
    return {"ecosystem": ecosystem, "package": package, "version": version, "day": 0}


def advisory(
    advisory_id,
    ranges,
    severity=70,
    exploited_day=None,
    package="libz",
    ecosystem="plain",
):
    return {
        "advisory_id": advisory_id,
        "ecosystem": ecosystem,
        "package": package,
        "severity": severity,
        "likelihood": 120,
        "published_day": 0,
        "exploited_day": exploited_day,
        "ranges": [{"introduced": start, "fixed": end} for start, end in ranges],
    }


def deployment(
    deployment_id,
    version,
    windows=(0,),
    criticality=1,
    package="libz",
    ecosystem="plain",
):
    return {
        "deployment_id": deployment_id,
        "team_id": "t1",
        "criticality": criticality,
        "windows": list(windows),
        "packages": [{"ecosystem": ecosystem, "package": package, "version": version}],
        "last_scan_day": 0,
    }


def exposure(
    deployment_id,
    advisory_id,
    version="1.0.0",
    fix_by=30,
    package="libz",
    ecosystem="plain",
):
    return {
        "deployment_id": deployment_id,
        "advisory_id": advisory_id,
        "ecosystem": ecosystem,
        "package": package,
        "version": version,
        "opened_day": 0,
        "fix_by": fix_by,
        "exploited": False,
        "overdue": False,
    }


def upgrade(deployment_id, version, package="libz", ecosystem="plain"):
    return {
        "deployment_id": deployment_id,
        "ecosystem": ecosystem,
        "package": package,
        "version": version,
    }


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

    def test_grouped_gain_outweighs_one_higher_priority_plain_upgrade(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("plain", "1.0.0", criticality=5),
                deployment("a", "1.0.0+one", criticality=3, ecosystem="wren"),
                deployment("b", "1.0.0+two", criticality=3, ecosystem="wren"),
            ],
            "releases": [
                release("1.0.0"),
                release("2.0.0"),
                release("1.0.0", ecosystem="wren"),
                release("2.0.0+stable", ecosystem="wren"),
            ],
            "advisories": [
                advisory("A", [(None, "2.0.0")], 90),
                advisory("W", [(None, "2.0.0")], 90, ecosystem="wren"),
            ],
            "exposures": [
                exposure("plain", "A"),
                exposure("a", "W", ecosystem="wren"),
                exposure("b", "W", ecosystem="wren"),
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("plain", "2.0.0")],
        )
        self.assertEqual(
            planner.choose_upgrades(**scenario),
            [
                upgrade("a", "2.0.0+stable", ecosystem="wren"),
                upgrade("b", "2.0.0+stable", ecosystem="wren"),
            ],
        )

    def test_safe_members_and_spare_groups_follow_repairs(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("repair", "1", ecosystem="heron"),
                deployment("share", "2.0.0", ecosystem="heron"),
                deployment("spare", "1.0.0"),
            ],
            "releases": [
                release("1.0.0"),
                release("2.0.0"),
                release("2.0", ecosystem="heron"),
                release("3.0", ecosystem="heron"),
            ],
            "advisories": [advisory("fix", [(None, "2")], ecosystem="heron")],
            "exposures": [exposure("repair", "fix", "1", ecosystem="heron")],
        }
        repaired = [
            upgrade("repair", "3.0", ecosystem="heron"),
            upgrade("share", "3.0", ecosystem="heron"),
        ]
        self.assertEqual(planner.choose_upgrades(**scenario), repaired)
        scenario["slots"] = 2
        self.assertEqual(
            planner.choose_upgrades(**scenario), repaired + [upgrade("spare", "2.0.0")]
        )
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("repair", "2.0", ecosystem="heron")],
        )

    def test_spare_capacity_favors_the_longer_maintenance_gap(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("a", "1.0.0", windows=(0, 1), criticality=2),
                deployment("b", "1.0.0", windows=(0,)),
            ],
            "releases": [release("1.0.0"), release("2.0.0")],
            "advisories": [],
            "exposures": [],
        }
        self.assertEqual(planner.choose_upgrades(**scenario), [upgrade("b", "2.0.0")])
        self.assertEqual(planner.choose_upgrades(**scenario, policy="baseline"), [])

    def test_paid_group_can_preserve_an_existing_exposure(self):
        advisories = [
            advisory("fix", [(None, "2")], 90, ecosystem="heron"),
            advisory("keep", [("2", None)], 10, ecosystem="heron"),
            advisory("avoid-2", [("2", "2.5")], 40, ecosystem="heron"),
        ]
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("repair", "1", ecosystem="heron"),
                deployment("share", "2.5", ecosystem="heron"),
            ],
            "releases": [
                release(version, ecosystem="heron") for version in ("1", "2", "3")
            ],
            "advisories": advisories,
            "exposures": [
                exposure("repair", "fix", "1", ecosystem="heron"),
                exposure("share", "keep", "2.5", ecosystem="heron"),
            ],
        }
        repaired = upgrade("repair", "3", ecosystem="heron")
        self.assertEqual(
            planner.choose_upgrades(**scenario),
            [repaired, upgrade("share", "3", ecosystem="heron")],
        )
        advisories.append(advisory("avoid-3", [("3", None)], 5, ecosystem="heron"))
        self.assertEqual(planner.choose_upgrades(**scenario), [repaired])

    def test_baseline_at_capacity_skips_exposures_without_paid_targets(self):
        deployments = [
            deployment("a", "1.0.0", ecosystem="heron"),
            deployment("b", "1.0", ecosystem="heron"),
            deployment("frozen", "1", ecosystem="heron", criticality=5),
        ]
        scenario = {
            "day": 35,
            "slots": 1,
            "deployments": deployments,
            "releases": [
                release(version, ecosystem="heron") for version in ("2.0", "3.0.0")
            ],
            "advisories": [
                advisory("A", [(None, "3")], 80, ecosystem="heron"),
                advisory("B", [(None, "2"), ("3", None)], 90, ecosystem="heron"),
            ],
            "exposures": [
                exposure("a", "A", fix_by=34, ecosystem="heron"),
                exposure("a", "B", fix_by=35, ecosystem="heron"),
                exposure("b", "A", fix_by=35, ecosystem="heron"),
                exposure("b", "B", fix_by=35, ecosystem="heron"),
                exposure("frozen", "A", fix_by=34, ecosystem="heron"),
                exposure("frozen", "B", fix_by=35, ecosystem="heron"),
            ],
            "freezes": [
                {"deployment_id": "frozen", "from": 34, "until": 35, "day": 30}
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [
                upgrade("a", "3.0.0", ecosystem="heron"),
                upgrade("b", "3.0.0", ecosystem="heron"),
            ],
        )

    def test_repair_priority_accounts_for_future_freezes(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("a", "1.0.0", windows=(0, 1)),
                deployment("b", "1.0.0", windows=(0,)),
            ],
            "releases": [release("1.0.0"), release("2.0.0")],
            "advisories": [advisory("fix", [(None, "2.0.0")])],
            "exposures": [exposure(name, "fix") for name in ("a", "b")],
        }
        self.assertEqual(planner.choose_upgrades(**scenario), [upgrade("b", "2.0.0")])
        scenario["freezes"] = [
            {"deployment_id": "a", "from": 1, "until": 6, "day": 0},
        ]
        self.assertEqual(planner.choose_upgrades(**scenario), [upgrade("a", "2.0.0")])

    def test_observed_exploitation_informs_the_waiting_cost(self):
        scenario = {
            "day": 7,
            "slots": 1,
            "deployments": [
                deployment("a", "1.0.0", package="unflagged"),
                deployment("b", "1.0.0", package="flagged"),
            ],
            "releases": [
                release(version, package)
                for package in ("unflagged", "flagged")
                for version in ("1.0.0", "2.0.0")
            ],
            "advisories": [
                advisory("A", [(None, "2.0.0")], 100, package="unflagged"),
                advisory("B", [(None, "2.0.0")], 11, 6, package="flagged"),
            ],
            "exposures": [
                exposure("a", "A", package="unflagged"),
                exposure("b", "B", package="flagged"),
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("b", "2.0.0", package="flagged")],
        )
        # With no swap budget the earlier estimate still uses the observed flag.
        with patch.object(planner, "_ROLLOUT_BUDGET", 0):
            self.assertEqual(
                planner.choose_upgrades(**scenario),
                [upgrade("a", "2.0.0", package="unflagged")],
            )

    def test_waiting_cost_counts_fix_by_crossings_on_a_common_scale(self):
        self.assertEqual(planner._projected_loss(10, 100, 10, 1, 1), 100)
        self.assertEqual(planner._projected_loss(10, 100, 10, 1, 2), 300)
        self.assertEqual(planner._projected_loss(10, 100, 10, 2, 2), 800)
        self.assertEqual(planner._projected_loss(10, 100, 10, 2, 4), 1000)

    def test_repair_cost_counts_owed_days_until_the_next_feasible_window(self):
        deployments = [deployment("d", "1.0.0", windows=(0,))]
        releases = [release("1.0.0"), release("2.0.0")]
        advisories = [advisory("a", [(None, "2.0.0")])]
        pairs, _, _ = planner._pairs(
            0,
            deployments,
            releases,
            advisories,
            [exposure("d", "a", fix_by=2)],
            (),
            True,
        )
        key = "d", "plain", "libz"
        groups = planner._candidate_groups(0, pairs, 3, forecasts={key: 1})
        self.assertEqual(groups["plain", "libz", 1, "d"][0].benefit, 70 * (3 + 4 * 5))

    def test_exploit_incidence_uses_time_at_risk_in_each_age_band(self):
        observations = [
            {"published_day": 0, "exploited_day": 2},
            {"published_day": 0, "exploited_day": 4},
            {"published_day": 0, "exploited_day": None},
            {"published_day": 8, "exploited_day": None},
        ]
        incidence = planner._observed_exploits(10, observations)
        self.assertEqual(incidence.risk_scale(0, 3), 304)
        self.assertEqual(incidence.risk_scale(5, 3), 340)

    def test_recent_incidence_counts_only_days_at_risk_in_two_weeks(self):
        observations = [
            {"published_day": 14, "exploited_day": 18},
            {"published_day": 0, "exploited_day": 2},
            {"published_day": 10, "exploited_day": None},
            {"published_day": 0, "exploited_day": None},
        ]
        incidence = planner._recent_exploits(21, observations)
        assert incidence is not None
        self.assertEqual(incidence.scale, 56)
        self.assertEqual(incidence.risk_scale(3, 4), 83)
        self.assertIsNone(planner._recent_exploits(21, observations[1:]))

    def test_flags_use_observation_day_for_forecast_and_effective_day_for_risk(self):
        row = {
            **advisory("fix", [(None, "2.0.0")], exploited_day=1),
            "exploited_observed_day": 22,
        }
        releases = ("1.0.0", "2.0.0")
        before = planner._catalog(21, "plain", releases, [row])
        after = planner._catalog(22, "plain", releases, [row])
        self.assertEqual(before.advisories["fix"].daily_weight, row["severity"])
        self.assertEqual(after.advisories["fix"].daily_weight, 10 * row["severity"])
        self.assertIsNone(planner._recent_exploits(22, [row]))
        recent = planner._recent_exploits(23, [row])
        assert recent is not None
        self.assertEqual(recent.late_flags, 1)

    def test_weekly_swap_prices_the_day_a_second_repair_can_move_to(self):
        scenario = {
            "day": 0,
            "slots": 1,
            "deployments": [
                deployment("a", "1.0.0", windows=(0, 1), criticality=2),
                deployment("b", "1.0.0", windows=(0, 1)),
            ],
            "releases": [release("1.0.0"), release("2.0.0")],
            "advisories": [advisory("fix", [(None, "2.0.0")])],
            "exposures": [exposure(name, "fix") for name in ("a", "b")],
        }
        self.assertEqual(planner.choose_upgrades(**scenario), [upgrade("a", "2.0.0")])
        with patch.object(planner, "_ROLLOUT_BUDGET", 0):
            self.assertEqual(
                planner.choose_upgrades(**scenario), [upgrade("b", "2.0.0")]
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


def requirement(package, start=None, fixed=None):
    return {"package": package, "range": {"introduced": start, "fixed": fixed}}


def inventory_row(name, packages, ecosystem="plain"):
    return {
        **deployment(name, "1.0.0"),
        "packages": [
            {"package": package, "version": version, "ecosystem": ecosystem}
            for package, version in packages.items()
        ],
    }


class DependencyPlannerTest(unittest.TestCase):
    def test_support_target_keeps_the_cost_of_owed_exposures(self):
        deployments = [deployment("d", "1.0.0")]
        releases = [release(version) for version in ("1.0.0", "2.0.0", "3.0.0")]
        advisories = [advisory("a", [(None, "3.0.0")])]
        row = exposure("d", "a", fix_by=10)
        _, inventory, _ = planner._pairs(
            14, deployments, releases, advisories, [row], (), True
        )
        pair = inventory["d", "plain", "libz"]
        losses = planner._support_losses(14, pair)
        self.assertEqual(losses[1:3], (350, 0))

        row["accepted_until"] = 14
        _, inventory, _ = planner._pairs(
            14, deployments, releases, advisories, [row], (), True
        )
        pair = inventory["d", "plain", "libz"]
        self.assertEqual(planner._support_losses(14, pair)[1:3], (0, 0))

    def test_rank_cache_shares_matches_after_a_distinct_accepted_exposure(self):
        deployments = [deployment(dep, "1.0.0") for dep in ("a", "b", "c")]
        advisories = [advisory(name, [(None, "2.0.0")]) for name in ("a1", "a2")]
        exposures = [
            exposure(dep, name) for dep in ("a", "b", "c") for name in ("a1", "a2")
        ]
        exposures[0]["accepted_until"] = 0
        pairs, _, _ = planner._pairs(
            0, deployments, [release("2.0.0")], advisories, exposures, (), False
        )
        ranks = planner._ranked_exposures(0, pairs)
        self.assertEqual(ranks["a", "plain", "libz"], [(-70, "a2")])
        self.assertIs(ranks["b", "plain", "libz"], ranks["c", "plain", "libz"])

    def test_acceptance_excludes_a_repair_root_and_allows_required_support(self):
        lib = exposure("d", "lib")
        accepted = {**exposure("d", "helper", package="helper"), "accepted_until": 7}
        scenario = {
            "day": 7,
            "slots": 2,
            "deployments": [inventory_row("d", {"libz": "1.0.0", "helper": "1.0.0"})],
            "releases": [
                release("1.0.0"),
                release("1.0.0", "helper"),
                release("2.0.0", "helper"),
                {**release("2.0.0"), "requires": [requirement("helper", "2.0.0")]},
            ],
            "advisories": [
                advisory("lib", [(None, "2.0.0")], severity=40),
                advisory("helper", [(None, "2.0.0")], severity=99, package="helper"),
            ],
            "policy": "baseline",
        }
        self.assertEqual(planner.choose_upgrades(**scenario, exposures=[accepted]), [])
        self.assertEqual(
            planner.choose_upgrades(**scenario, exposures=[accepted, lib]),
            [upgrade("d", "2.0.0"), upgrade("d", "2.0.0", package="helper")],
        )
        self.assertEqual(
            planner.choose_upgrades(
                **scenario, exposures=[{**accepted, "accepted_until": 6}]
            ),
            [upgrade("d", "2.0.0", package="helper")],
        )

    def test_group_estimate_prices_an_extra_slot_for_a_support_upgrade(self):
        deployments = [inventory_row("d", {"libz": "1.0.0", "helper": "1.0.0"})]
        releases = [
            release("1.0.0"),
            release("2.0.0"),
            {**release("3.0.0"), "requires": [requirement("helper", "2.0.0")]},
            release("1.0.0", "helper"),
            release("2.0.0", "helper"),
        ]
        advisories = [advisory("fix", [(None, "2.0.0")])]
        pairs, _, _ = planner._pairs(
            0, deployments, releases, advisories, [exposure("d", "fix")], (), True
        )
        relation = planner._DeploymentPlans(
            1, deployments, planner.ReleaseCatalog(0, releases)
        )
        preferred = planner._candidate_groups(0, pairs, 1, relation=relation)
        key = "d", "plain", "libz"
        pick = next(iter(preferred.values()))[0]
        self.assertEqual(pairs[key].catalog.versions[pick.target], "2.0.0")

    def test_clients_and_library_have_to_move_together(self):
        scenario = {
            "day": 0,
            "deployments": [
                inventory_row("d", dict.fromkeys(("libz", "client", "worker"), "1.0.0"))
            ],
            "advisories": [advisory("fix", [(None, "1.1.0")])],
            "exposures": [exposure("d", "fix")],
            "releases": [
                release("1.0.0"),
                release("1.1.0"),
                release("2.0.0"),
                {
                    **release("1.0.0", "client"),
                    "requires": [
                        requirement("libz", fixed="1.1.0"),
                    ],
                },
                {
                    **release("1.0.0", "worker"),
                    "requires": [
                        requirement("libz", fixed="1.1.0"),
                    ],
                },
                {
                    **release("2.0.0", "client"),
                    "requires": [
                        requirement("libz", "1.1.0"),
                    ],
                },
                {
                    **release("2.0.0", "worker"),
                    "requires": [
                        requirement("libz", "1.1.0", "2.0.0"),
                    ],
                },
            ],
        }
        for policy in ("baseline", "optimized"):
            self.assertEqual(
                planner.choose_upgrades(**scenario, slots=2, policy=policy), []
            )
            self.assertCountEqual(
                planner.choose_upgrades(**scenario, slots=3, policy=policy),
                [
                    upgrade("d", "1.1.0"),
                    upgrade("d", "2.0.0", "client"),
                    upgrade("d", "2.0.0", "worker"),
                ],
            )
            self.assertEqual(
                planner.choose_upgrades(
                    **scenario,
                    slots=3,
                    policy=policy,
                    freezes=[{"deployment_id": "d", "from": 0, "until": 0, "day": 0}],
                ),
                [],
            )

    def test_baseline_chooses_minimum_bundle_across_eligible_root_versions(self):
        scenario = {
            "day": 0,
            "slots": 3,
            "deployments": [
                inventory_row("d", dict.fromkeys(("libz", "b", "c"), "1.0.0"))
            ],
            "advisories": [advisory("fix", [(None, "2.0.0")])],
            "exposures": [exposure("d", "fix")],
            "releases": [
                release("1.0.0"),
                release("1.0.0", "b"),
                release("1.0.0", "c"),
                {
                    **release("2.0.0"),
                    "requires": [
                        requirement("b", "2.0.0"),
                        requirement("c", "2.0.0"),
                    ],
                },
                {**release("3.0.0"), "requires": [requirement("b", "2.0.0")]},
                release("2.0.0", "b"),
                release("2.0.0", "c"),
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("d", "3.0.0"), upgrade("d", "2.0.0", "b")],
        )

    def test_grouped_cycles_use_yanked_installations_and_paid_capacity(self):
        ecosystem = "heron"
        scenario = {
            "day": 0,
            "slots": 2,
            "deployments": [
                inventory_row(
                    name, {"libz": "1.0.0", "client": "1.0", "broken": "1"}, ecosystem
                )
                for name in ("a", "b")
            ],
            "advisories": [advisory("fix", [(None, "2")], ecosystem=ecosystem)],
            "exposures": [
                exposure(name, "fix", "1.0.0", ecosystem=ecosystem)
                for name in ("a", "b")
            ],
            "releases": [
                release("1", ecosystem=ecosystem),
                {
                    **release("1", "client", ecosystem),
                    "yanked_day": 0,
                    "requires": [
                        requirement("libz", fixed="2"),
                    ],
                },
                {
                    **release("2.0", ecosystem=ecosystem),
                    "requires": [
                        requirement("client", "2.0.0"),
                    ],
                },
                {
                    **release("2.0.0", "client", ecosystem),
                    "requires": [
                        requirement("libz", "2"),
                    ],
                },
                {
                    **release("1", "broken", ecosystem),
                    "requires": [
                        requirement("absent"),
                    ],
                },
            ],
        }
        self.assertCountEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [
                pick
                for name in ("a", "b")
                for pick in (
                    upgrade(name, "2.0", ecosystem=ecosystem),
                    upgrade(name, "2.0.0", "client", ecosystem),
                )
            ],
        )

    def test_baseline_retries_an_earlier_exposure_after_a_legal_single(self):
        scenario = {
            "day": 0,
            "slots": 2,
            "deployments": [inventory_row("d", {"libz": "1.0.0", "helper": "1.0.0"})],
            "advisories": [
                advisory("urgent", [(None, "2.0.0")], 100),
                advisory("less", [(None, "2.0.0")], 40, package="helper"),
            ],
            "exposures": [
                exposure("d", "urgent"),
                exposure("d", "less", package="helper"),
            ],
            "releases": [
                release("1.0.0"),
                release("1.0.0", "helper"),
                release("2.0.0", "helper"),
                {**release("2.0.0"), "requires": [requirement("helper", "2.0.0")]},
            ],
        }
        self.assertEqual(
            planner.choose_upgrades(**scenario, policy="baseline"),
            [upgrade("d", "2.0.0", "helper"), upgrade("d", "2.0.0")],
        )


if __name__ == "__main__":
    unittest.main()
