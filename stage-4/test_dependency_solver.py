"""Exercise dependency completion against small exhaustive selections."""

from itertools import product
import random
import unittest

from dependency_solver import ReleaseCatalog


def text(version):
    return str(version) + ".0.0"


class DependencySolverTest(unittest.TestCase):
    def test_minimum_completion_agrees_with_exhaustive_search(self):
        randomizer = random.Random(90173)
        names = ("a", "b", "c", "d")
        packages = [("plain", name) for name in names]
        for attempt in range(160):
            edges = {}
            for name, version in product(names, (1, 2, 3)):
                possible = [other for other in (*names, "missing") if other != name]
                requirements = {}
                for target in randomizer.sample(possible, randomizer.randrange(3)):
                    bound = randomizer.randrange(1, 4)
                    requirements[target] = (bound, bound + randomizer.randrange(1, 3))
                edges[name, version] = requirements
            releases = [
                {
                    "package": name,
                    "version": text(version),
                    "day": 0,
                    "requires": [
                        {
                            "package": target,
                            "range": {
                                "introduced": text(start),
                                "fixed": text(end),
                            },
                        }
                        for target, (start, end) in wants.items()
                    ],
                }
                for (name, version), wants in edges.items()
            ]
            deployment = ReleaseCatalog(0, releases).deployment(
                [{"package": name, "version": text(1)} for name in names]
            )
            costs = {
                (package, version): randomizer.randrange(2)
                for package, version in product(packages, (2, 3))
            }
            slots = randomizer.randrange(4)
            minimum = None
            for candidate in product((1, 2, 3), repeat=len(names)):
                if candidate[0] == 1:
                    continue
                versions = dict(zip(names, candidate))
                changed = {name for name, value in versions.items() if value > 1}
                if (
                    sum(costs[("plain", name), versions[name]] for name in changed)
                    > slots
                ):
                    continue
                if any(
                    (name in changed or target in changed)
                    and not start <= versions.get(target, 0) < end
                    for name, value in versions.items()
                    for target, (start, end) in edges[name, value].items()
                ):
                    continue
                if minimum is None or len(changed) < minimum:
                    minimum = len(changed)
            found = deployment.complete(
                {},
                packages[0],
                (1, 2),
                lambda package, index: costs[package, index + 1],
                slots,
            )
            with self.subTest(attempt=attempt, slots=slots):
                self.assertEqual(None if found is None else len(found), minimum)
                if found is not None:
                    self.assertTrue(deployment.legal(found))
                self.assertEqual(
                    tuple(deployment.single_targets({}, packages[0], 1)),
                    tuple(
                        index
                        for index in (1, 2)
                        if deployment.legal({packages[0]: index})
                    ),
                )

    def test_many_independent_reverse_requirements_bound_the_search(self):
        library = ("heron", "lib")
        clients = [f"client-{index}" for index in range(12)]
        releases = [
            {"ecosystem": "heron", "package": "lib", "version": str(number), "day": 0}
            for number in (1, 2, 3)
        ]
        for client in clients:
            for number in range(1, 10):
                bounds = (
                    {"introduced": None, "fixed": "2"}
                    if number == 1
                    else {"introduced": "2", "fixed": None}
                )
                releases.append(
                    {
                        "ecosystem": "heron",
                        "package": client,
                        "version": str(number),
                        "day": 0,
                        "requires": [{"package": "lib", "range": bounds}],
                    }
                )
        installed = [
            {"ecosystem": "heron", "package": name, "version": "1.0"}
            for name in ("lib", *clients)
        ]
        installation = ReleaseCatalog(0, releases).deployment(installed)
        calls = 0

        def price(_package, _index):
            nonlocal calls
            calls += 1
            if calls > 150:
                self.fail("revisited combinations after finding the minimum")
            return 1

        found = installation.complete({}, library, (1, 2), price, 13)
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(len(found), 13)
        self.assertTrue(installation.legal(found))
        self.assertIsNone(
            installation.complete(
                {},
                library,
                (1, 2),
                price,
                12,
                minimum_cost=lambda _: 1,
            )
        )
        unavailable_client = max(clients)
        stranded = ReleaseCatalog(
            0,
            [
                row
                for row in releases
                if row["package"] != unavailable_client or row["version"] == "1"
            ],
        ).deployment(installed)
        calls = 0
        self.assertIsNone(stranded.complete({}, library, (1, 2), price, 13))
        self.assertEqual(calls, 2)

    def test_fixed_targets_cannot_be_changed_to_resolve_a_conflict(self):
        packages = [("plain", package) for package in ("a", "b")]
        rows = [
            {"package": "a", "version": text(1), "day": 0},
            {
                "package": "a",
                "version": text(2),
                "day": 0,
                "requires": [
                    {"package": "b", "range": {"introduced": None, "fixed": text(3)}},
                ],
            },
            {"package": "b", "version": text(1), "day": 0},
            {"package": "b", "version": text(3), "day": 0},
        ]
        deployment = ReleaseCatalog(0, rows).deployment(
            [{"package": name, "version": text(1)} for _, name in packages]
        )
        self.assertIsNone(
            deployment.complete({packages[0]: 1}, packages[1], (1,), lambda *_: 0, 0)
        )

    def test_proposal_can_prefer_paid_groups_without_changing_the_baseline(self):
        library, helper = ("heron", "lib"), ("heron", "helper")
        releases = [
            {"ecosystem": "heron", "package": name, "version": version, "day": 0}
            for name, version in (
                ("lib", "1"),
                ("lib", "3"),
                ("helper", "1"),
                ("helper", "2"),
                ("helper", "3"),
            )
        ]
        releases.append(
            {
                "ecosystem": "heron",
                "package": "lib",
                "version": "2",
                "day": 0,
                "requires": [
                    {"package": "helper", "range": {"introduced": "2", "fixed": None}}
                ],
            }
        )
        deployment = ReleaseCatalog(0, releases).deployment(
            [row for row in releases if row["version"] == "1"]
        )

        def price(package, target):
            return int(package == library and target == 2)

        self.assertEqual(
            deployment.complete({}, library, (1, 2), price, 1), {library: 2}
        )
        self.assertEqual(
            deployment.complete({}, library, (1, 2), price, 1, cheapest=True),
            {library: 1, helper: 1},
        )
        self.assertEqual(
            deployment.complete(
                {},
                library,
                (1, 2),
                price,
                1,
                cheapest=True,
                target_loss=lambda _package, target: int(target == 1),
            ),
            {library: 1, helper: 2},
        )
        self.assertEqual(
            deployment.complete(
                {},
                library,
                (1, 2),
                price,
                1,
                cheapest=True,
                target_loss=lambda _package, _target: 0,
            ),
            {library: 1, helper: 2},
        )
        self.assertIsNone(
            deployment.complete(
                {}, library, (1, 2), price, 1, cheapest=True, visit=lambda: False
            )
        )
