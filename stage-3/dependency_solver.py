"""Solve simultaneous release requirements for one installed deployment."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from versioning import version_key


Package = tuple[str, str]
Version = tuple
Plan = dict[Package, int]


@dataclass(frozen=True, slots=True)
class _Requirement:
    package: Package
    introduced: Version | None
    fixed: Version | None

    def holds(self, version: Version) -> bool:
        return (self.introduced is None or self.introduced <= version) and (
            self.fixed is None or version < self.fixed
        )


@dataclass(frozen=True, slots=True)
class _Release:
    version: Version
    requires: tuple[_Requirement, ...] = ()


def available_on(row: dict, day: int) -> bool:
    yanked = row.get("yanked_day")
    return row["day"] <= day and (yanked is None or day < yanked)


class ReleaseCatalog:
    """Keep installed release metadata and the ordered eligible target list."""

    def __init__(self, day: int, releases: Iterable[dict]):
        installed: dict[Package, dict[Version, _Release]] = defaultdict(dict)
        eligible: dict[Package, list[_Release]] = defaultdict(list)
        related: set[Package] = set()
        for row in releases:
            if row["day"] > day:
                continue
            ecosystem = row.get("ecosystem", "plain")
            package = ecosystem, row["package"]
            version = version_key(ecosystem, row["version"])
            requirements = []
            for entry in row.get("requires", ()):
                needed = ecosystem, entry["package"]
                bounds = entry["range"]
                start, end = bounds["introduced"], bounds["fixed"]
                requirements.append(
                    _Requirement(
                        needed,
                        None if start is None else version_key(ecosystem, start),
                        None if end is None else version_key(ecosystem, end),
                    )
                )
                related.update((package, needed))
            release = _Release(version, tuple(requirements))
            installed[package][version] = release
            if available_on(row, day):
                eligible[package].append(release)
        self.installed = installed
        self.targets = {
            package: tuple(sorted(choices, key=lambda release: release.version))
            for package, choices in eligible.items()
        }
        self.related = related

    def deployment(self, rows: Iterable[dict]) -> "Deployment":
        installed = {}
        for row in rows:
            package = row.get("ecosystem", "plain"), row["package"]
            if package in self.related:
                key = version_key(package[0], row["version"])
                release = self.installed.get(package, {}).get(key)
                installed[package] = release if release is not None else _Release(key)
        return Deployment(installed, self.targets)


class Deployment:
    """A deployment's fixed starting versions and independent legal additions."""

    def __init__(
        self,
        installed: dict[Package, _Release],
        targets: dict[Package, tuple[_Release, ...]],
    ):
        self.installed = dict(sorted(installed.items()))
        self.targets = targets

    def _release(self, package: Package, plan: Plan) -> _Release:
        if package in plan:
            return self.targets[package][plan[package]]
        return self.installed[package]

    def _violation(self, plan: Plan) -> tuple[Package, _Requirement] | None:
        # Unrelated, already broken requirements do not constrain a change.
        for package in self.installed:
            release = self._release(package, plan)
            for wanted in release.requires:
                needed = wanted.package
                if package in plan or needed in plan:
                    if needed not in self.installed or not wanted.holds(
                        self._release(needed, plan).version
                    ):
                        return package, wanted
        return None

    def legal(self, plan: Plan) -> bool:
        return self._violation(plan) is None

    def can_add(self, existing: Plan, package: Package, target: int) -> bool:
        if package in existing:
            return False
        return package not in self.installed or self.legal(
            {**existing, package: target}
        )

    def _repairs(
        self, existing: Plan, source: Package, wanted: _Requirement
    ) -> Iterable[tuple[Package, int]]:
        needed = wanted.package
        if source in existing:
            if needed in existing or needed not in self.installed:
                return
            running = self.installed[needed].version
            for target, release in enumerate(self.targets.get(needed, ())):
                if running < release.version and wanted.holds(release.version):
                    yield needed, target
            return

        # The upgraded requirement target is fixed. A newer client can change
        # the range or remove the requirement entirely.
        version = self._release(needed, existing).version
        running = self.installed[source].version
        for target, release in enumerate(self.targets.get(source, ())):
            if running < release.version and all(
                row.package != needed or row.holds(version) for row in release.requires
            ):
                yield source, target

    def complete(
        self,
        existing: Plan,
        package: Package,
        targets: Iterable[int],
        price: Callable[[Package, int], int],
        slots: int,
        *,
        fewest: bool = True,
    ) -> Plan | None:
        """Return a legal addition that upgrades the specified root package.

        Every violated requirement has a fixed upgraded endpoint. Any legal
        extension must modify the other endpoint, so only those targets need
        to be searched. Previously chosen upgrades are fixed across the search.
        """
        if package in existing:
            return None
        best: Plan | None = None
        seen: set[tuple[tuple[Package, int], ...]] = set()
        plan = existing.copy()
        added: Plan = {}

        def search(cost: int) -> bool:
            nonlocal best
            if cost > slots or (best is not None and len(added) >= len(best)):
                return False
            state = tuple(sorted(added.items()))
            if state in seen:
                return False
            seen.add(state)
            violation = self._violation(plan)
            if violation is None:
                best = added.copy()
                return not fewest or len(best) == 1
            for repaired, target in self._repairs(plan, *violation):
                plan[repaired] = added[repaired] = target
                stop = search(cost + price(repaired, target))
                del plan[repaired], added[repaired]
                if stop:
                    return True
            return False

        for target in targets:
            plan[package] = added[package] = target
            if search(price(package, target)):
                break
        return best
