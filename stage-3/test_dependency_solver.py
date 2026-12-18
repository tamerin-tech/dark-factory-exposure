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
