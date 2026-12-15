"""Independent exhaustive oracle for small Stage 3 dependency plans."""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass


NAMES = ("app", "core", "kit", "worker")
DEPLOYMENTS = ("d1", "d2")
LEVELS = (1, 2, 3)


def spelling(ecosystem, level):
    return f"{level}.0.0" if ecosystem == "plain" else f"{level}.0"


@dataclass
class Problem:
    ecosystem: str
    requirements: dict
    installed: dict
    blocked: set
    yanked: set
    fixes: dict
    slots: int

    def choices(self, name, running):
        return [level for level in LEVELS if level > running and (name, level) not in self.yanked]

    def cost(self, upgrades):
        if self.ecosystem == "plain":
            return len(upgrades)
        return len({(name, level) for _, name, level in upgrades})

    def legal(self, upgrades):
        if self.cost(upgrades) > self.slots:
            return False
        if len({(dep, name) for dep, name, _ in upgrades}) != len(upgrades):
            return False
        for dep, name, level in upgrades:
            if dep not in self.installed or dep in self.blocked:
                return False
            if name not in self.installed[dep] or level not in self.choices(name, self.installed[dep][name]):
                return False
        for dep, packages in self.installed.items():
            changed = {name: level for deployment, name, level in upgrades if deployment == dep}
            final = {**packages, **changed}
            for holder, version in final.items():
                for target, lower, upper in self.requirements[(holder, version)]:
                    if holder not in changed and target not in changed:
                        continue
                    if target not in final:
                        return False
                    if not lower <= final[target] < upper:
                        return False
        return True

    def extra_closer(self, upgrades):
        used = {(dep, name) for dep, name, _ in upgrades}
        for dep, packages in self.installed.items():
            if dep in self.blocked:
                continue
            names = [name for name in packages if (dep, name) not in used]
            versions = [(None, *self.choices(name, packages[name])) for name in names]
            for options in itertools.product(*versions):
                extra = [(dep, name, level) for name, level in zip(names, options) if level is not None]
                closes = any(name in self.fixes and packages[name] < self.fixes[name] <= level
                             for _, name, level in extra)
                if closes and self.legal([*upgrades, *extra]):
                    return extra
        return None


def examples(seed=641492, count=32):
    rng = random.Random(seed)
    for serial in range(count):
        ecosystem = "heron" if serial % 2 else "plain"
        requirements = {}
        for name in NAMES:
            alternatives = [other for other in NAMES if other != name]
            for level in LEVELS:
                requirements[(name, level)] = [
                    (target, lower, upper)
                    for target in rng.sample(alternatives, rng.randrange(3))
                    for lower in [rng.randint(1, 3)]
                    for upper in [rng.randint(lower + 1, 4)]
                ]
        installed = {dep: {name: rng.randint(1, 2) for name in NAMES if rng.randrange(4)}
                     for dep in DEPLOYMENTS}
        blocked = {dep for dep in DEPLOYMENTS if rng.randrange(6) == 0}
        yanked = {(name, level) for name in NAMES for level in LEVELS if rng.randrange(8) == 0}
        fixes = {name: rng.randint(2, 3) for name in NAMES if rng.randrange(5)}
        yield Problem(ecosystem, requirements, installed, blocked, yanked, fixes, rng.randrange(7))
