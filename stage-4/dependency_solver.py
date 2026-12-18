"""Solve simultaneous release requirements for one installed deployment."""

from bisect import bisect_left, bisect_right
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
        self.keys = {
            package: tuple(row.version for row in rows)
            for package, rows in self.targets.items()
        }
        self.requiring = {
            package
            for package, rows in self.targets.items()
            if any(row.requires for row in rows)
        }
        self.related = related
        self.deployments: dict[tuple[tuple[Package, Version], ...], Deployment] = {}

    def deployment(self, rows: Iterable[dict]) -> "Deployment":
        versions = []
        for row in rows:
            package = row.get("ecosystem", "plain"), row["package"]
            if package in self.related:
                key = version_key(package[0], row["version"])
                versions.append((package, key))
        identity = tuple(sorted(versions))
        if identity not in self.deployments:
            installed = {
                package: self.installed.get(package, {}).get(key, _Release(key))
                for package, key in identity
            }
            self.deployments[identity] = Deployment(
                installed, self.targets, self.keys, self.requiring
            )
        return self.deployments[identity]


class Deployment:
    """A deployment's fixed starting versions and independent legal additions."""

    def __init__(
        self,
        installed: dict[Package, _Release],
        targets: dict[Package, tuple[_Release, ...]],
        keys: dict[Package, tuple[Version, ...]],
        requiring: set[Package],
    ):
        self.installed = installed
        self.targets = targets
        self.keys = keys
        self.requiring = requiring
        self.newer = {
            package: bisect_right(keys.get(package, ()), release.version)
            for package, release in installed.items()
        }
        self.singles: dict[
            tuple[Package, int, tuple[tuple[Package, int], ...]],
            range | tuple[int, ...],
        ] = {}
        self.legal_plans: dict[tuple[tuple[Package, int], ...], bool] = {}

    def _release(self, package: Package, plan: Plan) -> _Release:
        if package in plan:
            return self.targets[package][plan[package]]
        return self.installed[package]

    def _violations(self, plan: Plan) -> Iterable[tuple[Package, _Requirement]]:
        # Unrelated, already broken requirements do not constrain a change.
        for package in self.installed:
            release = self._release(package, plan)
            for wanted in release.requires:
                needed = wanted.package
                if package in plan or needed in plan:
                    if needed not in self.installed or not wanted.holds(
                        self._release(needed, plan).version
                    ):
                        yield package, wanted

    def legal(self, plan: Plan) -> bool:
        identity = tuple(
            sorted(
                (name, target)
                for name, target in plan.items()
                if name in self.installed
            )
        )
        if not identity:
            return True
        if identity not in self.legal_plans:
            self.legal_plans[identity] = (
                next(iter(self._violations(plan)), None) is None
            )
        return self.legal_plans[identity]

    def single_targets(
        self, existing: Plan, package: Package, first: int
    ) -> range | tuple[int, ...]:
        """Eligible targets whose own and reverse requirements already hold."""
        keys = self.keys[package]
        if package not in self.installed:
            return range(first, len(keys))
        identity = (
            package,
            first,
            tuple(
                sorted(
                    (name, version)
                    for name, version in existing.items()
                    if name in self.installed
                )
            ),
        )
        if identity in self.singles:
            return self.singles[identity]

        current = {name: self._release(name, existing) for name in self.installed}
        last = len(keys)
        for release in current.values():
            for wanted in release.requires:
                if wanted.package != package:
                    continue
                if wanted.introduced is not None:
                    first = max(first, bisect_left(keys, wanted.introduced))
                if wanted.fixed is not None:
                    last = min(last, bisect_left(keys, wanted.fixed))
        result: range | tuple[int, ...] = range(first, last)
        if package in self.requiring:
            releases = self.targets[package]
            result = tuple(
                index
                for index in result
                if all(
                    wanted.package in current
                    and wanted.holds(current[wanted.package].version)
                    for wanted in releases[index].requires
                )
            )
        self.singles[identity] = result
        return result

    def _repairs(
        self, existing: Plan, source: Package, wanted: _Requirement
    ) -> Iterable[tuple[Package, int]]:
        needed = wanted.package
        if source in existing:
            if needed in existing or needed not in self.installed:
                return
            keys = self.keys.get(needed, ())
            first, end = self.newer[needed], len(keys)
            if wanted.introduced is not None:
                first = max(first, bisect_left(keys, wanted.introduced))
            if wanted.fixed is not None:
                end = bisect_left(keys, wanted.fixed)
            for target in range(first, end):
                yield needed, target
            return

        # The upgraded requirement target is fixed. A newer client can change
        # the range or remove the requirement entirely.
        version = self._release(needed, existing).version
        releases = self.targets.get(source, ())
        for target in range(self.newer[source], len(releases)):
            if all(
                row.package != needed or row.holds(version)
                for row in releases[target].requires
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
        cheapest: bool = False,
        minimum_cost: Callable[[Package], int] | None = None,
        visit: Callable[[], bool] | None = None,
        target_loss: Callable[[Package, int], int] | None = None,
    ) -> Plan | None:
        """Return a legal addition that upgrades the specified root package.

        Every violated requirement has a fixed upgraded endpoint. Any legal
        extension must modify the other endpoint, so only those targets need
        to be searched. Previously chosen upgrades are fixed across the search.
        Proposal checks can stop through ``visit`` and keep the best legal
        candidate found so far. ``target_loss`` orders otherwise viable repairs.
        """
        if package in existing:
            return None
        best: Plan | None = None
        best_rank: tuple[int, int] | None = None
        seen: set[tuple[tuple[Package, int], ...]] = set()
        plan = existing.copy()
        added: Plan = {}

        def rank(cost: int, size: int) -> tuple[int, int]:
            return cost if cheapest else 0, size

        def search(cost: int) -> bool:
            nonlocal best, best_rank
            if visit is not None and not visit():
                return True
            if cost > slots or (
                best_rank is not None and rank(cost, len(added)) >= best_rank
            ):
                return False
            state = tuple(sorted(added.items()))
            if state in seen:
                return False
            seen.add(state)
            first = None
            mandatory = set()
            for violation in self._violations(plan):
                source, wanted = violation
                free = wanted.package if source in plan else source
                if (
                    free in plan
                    or free not in self.newer
                    or self.newer[free] == len(self.keys.get(free, ()))
                ):
                    return False
                mandatory.add(free)
                if first is None:
                    first = violation
            if first is None:
                best = added.copy()
                best_rank = rank(cost, len(best))
                return not fewest or best_rank == (0, 1)
            # Distinct unassigned endpoints are all mandatory. An incumbent
            # with no more changes already settles this branch's minimum.
            cost_bound = cost
            if minimum_cost is not None:
                cost_bound += sum(minimum_cost(name) for name in mandatory)
            lower_bound = rank(cost_bound, len(added) + len(mandatory))
            if cost_bound > slots or (
                best_rank is not None and lower_bound >= best_rank
            ):
                return False
            repairs = self._repairs(plan, *first)
            if target_loss is not None:
                repairs = sorted(repairs, key=lambda row: (target_loss(*row), -row[1]))
            for repaired, target in repairs:
                plan[repaired] = added[repaired] = target
                stop = search(cost + price(repaired, target))
                del plan[repaired], added[repaired]
                if stop:
                    return True
                if best_rank is not None and lower_bound >= best_rank:
                    break
            return False

        for target in targets:
            plan[package] = added[package] = target
            if search(price(package, target)):
                break
        return best
