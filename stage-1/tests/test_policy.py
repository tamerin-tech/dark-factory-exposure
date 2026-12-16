import copy
import unittest
from unittest.mock import patch

import policy


def deployment(deployment_id, packages, *, criticality=1, windows=(5,)):
    return {
        "deployment_id": deployment_id,
        "criticality": criticality,
        "windows": list(windows),
        "packages": [
            {"package": name, "version": version} for name, version in packages.items()
        ],
    }


def releases(package, *versions):
    return [{"package": package, "version": version, "day": 0} for version in versions]


def advisory(advisory_id, package, severity, *ranges, exploited_day=None):
    return {
        "advisory_id": advisory_id,
        "package": package,
        "severity": severity,
        "ranges": [{"introduced": start, "fixed": stop} for start, stop in ranges],
        "published_day": 0,
        "exploited_day": exploited_day,
    }


def exposure(deployment_id, advisory, *, fix_by=20):
    return {
        "deployment_id": deployment_id,
        "package": advisory["package"],
        "advisory_id": advisory["advisory_id"],
        "fix_by": fix_by,
    }


def upgrade(deployment_id, package, version):
    return {"deployment_id": deployment_id, "package": package, "version": version}


class PolicyTests(unittest.TestCase):
    def test_baseline_uses_oldest_fix_with_numeric_versions_and_union_of_ranges(self):
        a = advisory("a", "lib", 70, (None, "1.10.0"), ("1.10.0", "1.11.0"))
        result = policy.choose_upgrades(
            12,
            1,
            [deployment("d", {"lib": "1.9.0"})],
            releases("lib", "1.12.0", "1.9.0", "1.10.0", "1.11.0"),
            [a],
            [exposure("d", a)],
            policy="baseline",
        )
        self.assertEqual(result, [upgrade("d", "lib", "1.11.0")])

    def test_baseline_uses_weight_and_advisory_id_for_order(self):
        a = advisory("z", "a", 50, (None, "2.0.0"), exploited_day=12)
        b = advisory("a", "b", 100, (None, "2.0.0"), exploited_day=13)
        c = advisory("0", "c", 100, (None, "2.0.0"))
        installs = {name: "1.0.0" for name in "abc"}
        rows = [
            exposure("d", a, fix_by=12),
            exposure("d", b, fix_by=12),
            exposure("d", c, fix_by=11),
        ]
        versions = [
            row for name in installs for row in releases(name, "1.0.0", "2.0.0")
        ]
        result = policy.choose_upgrades(
            12,
            2,
            [deployment("d", installs)],
            versions,
            [a, b, c],
            rows,
            policy="baseline",
        )
        self.assertEqual(
            result, [upgrade("d", "c", "2.0.0"), upgrade("d", "a", "2.0.0")]
        )

    def test_candidate_combines_closures_and_avoids_new_exposures(self):
        high = advisory("single", "single", 80, (None, "2.0.0"))
        first = advisory("first", "multi", 50, (None, "2.0.0"))
        second = advisory("second", "multi", 40, (None, "2.0.0"))
        regression = advisory("new", "multi", 100, ("3.0.0", None))
        installs = [deployment("d", {"multi": "1.0.0", "single": "1.0.0"})]
        versions = releases("single", "1.0.0", "2.0.0") + releases(
            "multi", "1.0.0", "2.0.0", "3.0.0"
        )
        active = [exposure("d", a) for a in (high, first, second)]
        snapshot = (installs, versions, [high, first, second, regression], active)
        unchanged = copy.deepcopy(snapshot)
        self.assertEqual(
            policy.choose_upgrades(12, 1, *snapshot, policy="candidate"),
            [upgrade("d", "multi", "2.0.0")],
        )
        self.assertEqual(
            policy.choose_upgrades(12, 1, *snapshot, policy="baseline"),
            [upgrade("d", "single", "2.0.0")],
        )
        self.assertEqual(snapshot, unchanged)

    def test_candidate_keeps_original_deadline_when_advisory_still_applies(self):
        kept = advisory("kept", "lib", 80, (None, "2.0.0"), ("3.0.0", None))
        closed = advisory("closed", "lib", 20, (None, "2.0.0"))
        newly_open = advisory("new", "lib", 90, ("2.0.0", "3.0.0"))
        installs = [
            deployment("overdue", {"lib": "1.0.0"}),
            deployment("within-deadline", {"lib": "1.0.0"}),
        ]
        active = [
            exposure("overdue", kept, fix_by=39),
            exposure("overdue", closed, fix_by=180),
            exposure("within-deadline", kept, fix_by=40),
            exposure("within-deadline", closed, fix_by=180),
        ]
        result = policy.choose_upgrades(
            40,
            2,
            installs,
            releases("lib", "1.0.0", "2.0.0", "3.0.0"),
            [kept, closed, newly_open],
            active,
            policy="candidate",
        )
        self.assertEqual(
            result,
            [
                upgrade("overdue", "lib", "2.0.0"),
                upgrade("within-deadline", "lib", "3.0.0"),
            ],
        )

    def test_both_policies_cover_all_closures_within_windows_and_slots(self):
        a = advisory("a", "lib", 0, (None, "2.0.0"))
        b = advisory("b", "unfixable", 99, (None, None))
        versions = releases("lib", "1.0.0", "2.0.0") + releases(
            "unfixable", "1.0.0", "2.0.0"
        )
        versions.append({"package": "lib", "version": "3.0.0", "day": 13})
        installs = [
            deployment("d2", {"lib": "1.0.0", "unfixable": "1.0.0"}),
            deployment("d1", {"lib": "1.0.0"}),
            deployment("out", {"lib": "1.0.0"}, windows=(6,)),
        ]
        rows = [
            exposure("d2", a),
            exposure("out", a),
            exposure("d2", b),
            exposure("d1", a),
        ]
        for name in ("baseline", "candidate"):
            with self.subTest(policy=name):
                self.assertEqual(
                    policy.choose_upgrades(
                        12, 0, installs, versions, [a, b], rows, policy=name
                    ),
                    [],
                )
                self.assertEqual(
                    policy.choose_upgrades(
                        12, 10, installs, versions, [a, b], rows, policy=name
                    ),
                    [upgrade("d1", "lib", "2.0.0"), upgrade("d2", "lib", "2.0.0")],
                )

    def test_invalid_proposal_falls_back_to_starting_policy(self):
        a = advisory("a", "lib", 80, (None, "2.0.0"))
        installs = [deployment("d", {"lib": "1.0.0"})]
        versions = releases("lib", "1.0.0", "2.0.0", "3.0.0")
        active = [exposure("d", a)]
        invalid = [
            None,
            [],
            [upgrade("d", "lib", "4.0.0")],
            [upgrade("d", "lib", "1.0.0")],
            [upgrade("other", "lib", "2.0.0")],
            [upgrade("d", "other", "2.0.0")],
            [upgrade("d", "lib", "2.0.0"), upgrade("d", "lib", "3.0.0")],
        ]
        for proposal in invalid:
            with (
                self.subTest(proposal=proposal),
                patch.object(policy, "_candidate", return_value=proposal),
            ):
                self.assertEqual(
                    policy.choose_upgrades(
                        12, 2, installs, versions, [a], active, policy="candidate"
                    ),
                    [upgrade("d", "lib", "2.0.0")],
                )


if __name__ == "__main__":
    unittest.main()
