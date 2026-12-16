"""Search and verify simultaneous upgrades on one deployment."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from versions import parse_version


Package = tuple[str, str]
Bound = tuple | None
Requirement = tuple[Bound, Bound]


@dataclass(eq=False)
class Release:
    version: str
    order: tuple
    requires: dict[Package, Requirement]


def holds(release, wanted):
    if release is None:
        return False
    lower, upper = wanted
    return (lower is None or lower <= release.order) and (
        upper is None or release.order < upper
    )


class Catalog:
    def __init__(self, day, releases):
        self.all: dict[Package, dict[tuple, Release]] = {}
        self.targets: dict[Package, list[Release]] = {}
        self.spelling: dict[Package, dict[str, Release]] = {}
        self.orders: dict[Package, list[tuple]] = {}
        self.neighbors: dict[Package, set[Package]] = {}
        self.components: dict[Package, tuple[Package, ...]] = {}
        self.equivalents: dict[Release, tuple] = {}
        thresholds: dict[Package, set[tuple]] = {}
        requirements_by_shape: dict[tuple, dict[Package, Requirement]] = {}
        for row in releases:
            if row["day"] > day:
                continue
            ecosystem, name = row["ecosystem"], row["package"]
            key = (ecosystem, name)
            version = row["version"]
            order = parse_version(ecosystem, version)
            shape = (
                key,
                tuple(
                    (
                        requirement["package"],
                        requirement["range"]["introduced"],
                        requirement["range"]["fixed"],
                    )
                    for requirement in row.get("requires", ())
                ),
            )
            requires = requirements_by_shape.get(shape)
            if requires is None:
                requires = {}
                for target_name, lower, upper in shape[1]:
                    target = (ecosystem, target_name)
                    bounds = (
                        parse_version(ecosystem, lower) if lower is not None else None,
                        parse_version(ecosystem, upper) if upper is not None else None,
                    )
                    requires[target] = bounds
                    thresholds.setdefault(target, set()).update(
                        value for value in bounds if value is not None
                    )
                    self.neighbors.setdefault(key, set()).add(target)
                    self.neighbors.setdefault(target, set()).add(key)
                requirements_by_shape[shape] = requires
            release = Release(version, order, requires)
            self.all.setdefault(key, {})[order] = release
            if not row.get("yanked", False):
                self.targets.setdefault(key, []).append(release)
                self.spelling.setdefault(key, {})[version] = release
        for key, targets in self.targets.items():
            targets.sort(key=lambda release: release.order)
            self.orders[key] = [release.order for release in targets]
            breaks = sorted(thresholds.get(key, ()))
            for release in targets:
                self.equivalents[release] = (
                    bisect_right(breaks, release.order),
                    tuple(sorted(release.requires.items())),
                )

    def component(self, package):
        if package not in self.components:
            seen = {package}
            pending = [package]
            while pending:
                more = self.neighbors.get(pending.pop(), set()) - seen
                pending.extend(more)
                seen.update(more)
            component = tuple(sorted(seen))
            for name in component:
                self.components[name] = component
        return self.components[package]

    def requirements_always_hold(self, deployments, day):
        """Certify that every combination of installed and newer releases is legal."""
        checked_layouts = set()
        bounds_by_source: dict[tuple, dict[Package, Requirement]] = {}
        for deployment in deployments:
            if day % 7 not in deployment["windows"]:
                continue
            layout = tuple(
                (row["ecosystem"], row["package"], row["version"])
                for row in deployment["packages"]
            )
            if layout in checked_layouts:
                continue
            checked_layouts.add(layout)
            possible = {
                (ecosystem, package): parse_version(ecosystem, version)
                for ecosystem, package, version in layout
            }
            for source, current in possible.items():
                key = (source, current)
                if key not in bounds_by_source:
                    targets = self.targets.get(source, ())
                    first = bisect_right(self.orders.get(source, ()), current)
                    installed = self.all.get(source, {}).get(current)
                    reachable = list(targets[first:])
                    if installed is not None:
                        reachable.append(installed)
                    bounds: dict[Package, Requirement] = {}
                    for release in reachable:
                        for target, (low, high) in release.requires.items():
                            lower, upper = bounds.get(target, (None, None))
                            if low is not None and (lower is None or low > lower):
                                lower = low
                            if high is not None and (upper is None or high < upper):
                                upper = high
                            bounds[target] = (lower, upper)
                    bounds_by_source[key] = bounds
                for target, (lower, upper) in bounds_by_source[key].items():
                    oldest = possible.get(target)
                    if oldest is None or (lower is not None and oldest < lower):
                        return False
                    orders = self.orders.get(target)
                    newest = max(oldest, orders[-1]) if orders else oldest
                    if upper is not None and newest >= upper:
                        return False
        return True


class Deployment:
    def __init__(self, catalog, packages, *, compatible=False):
        self.catalog = catalog
        self.compatible = compatible
        self.running: dict[Package, Release] = {}
        self.selected: dict[Package, Release] = {}
        self.incoming: dict[Package, set[Package]] = {}
        self.start: dict[Package, int] = {}
        self.singletons: dict[tuple[Package, int], list[int]] = {}
        self.hard_domains: dict[Package, tuple[int, int]] = {}
        for installed in packages:
            ecosystem = installed["ecosystem"]
            key = (ecosystem, installed["package"])
            order = parse_version(ecosystem, installed["version"])
            # The live API supplies the catalog entry, even for yanked versions.
            release = catalog.all.get(key, {}).get(order)
            if release is None:
                release = Release(installed["version"], order, {})
            self.running[key] = release
            self.start[key] = bisect_right(catalog.orders.get(key, ()), order)
            if not compatible:
                for target in release.requires:
                    self.incoming.setdefault(target, set()).add(key)

    def newer(self, package):
        if package in self.selected or package not in self.running:
            return ()
        return self.catalog.targets.get(package, [])[self.start[package] :]

    def _version(self, package, added):
        return (
            added.get(package)
            or self.selected.get(package)
            or self.running.get(package)
        )

    def _incoming_domain(self, package, *, fixed_only):
        orders = self.catalog.orders[package]
        first, end = self.start[package], len(orders)
        for source in self.incoming.get(package, ()):
            if (
                fixed_only
                and source not in self.selected
                and self.start[source] < len(self.catalog.orders.get(source, ()))
            ):
                continue
            requiring = self.selected.get(source) or self.running[source]
            lower, upper = requiring.requires[package]
            if lower is not None:
                first = max(first, bisect_left(orders, lower))
            if upper is not None:
                end = min(end, bisect_left(orders, upper))
        return first, end

    def root_domain(self, package):
        if package not in self.hard_domains:
            self.hard_domains[package] = self._incoming_domain(package, fixed_only=True)
        return self.hard_domains[package]

    def legal_singletons(self, package, first_fix):
        cache_key = (package, first_fix)
        if cache_key in self.singletons:
            return self.singletons[cache_key]
        first, end = self._incoming_domain(package, fixed_only=False)
        targets = self.catalog.targets[package]
        legal = [
            index
            for index in range(max(first, first_fix), end)
            if self.compatible
            or all(
                holds(self.selected.get(target) or self.running.get(target), required)
                for target, required in targets[index].requires.items()
            )
        ]
        self.singletons[cache_key] = legal
        return legal

    def _compatible_with_fixed(self, package, release, added):
        for target, requirement in release.requires.items():
            if target not in self.running:
                return False
            fixed = added.get(target) or self.selected.get(target)
            if fixed is not None and not holds(fixed, requirement):
                return False
        for source, fixed in added.items():
            if package in fixed.requires and not holds(
                release, fixed.requires[package]
            ):
                return False
        for source in self.incoming.get(package, ()):
            fixed = self.selected.get(source)
            if fixed is not None and not holds(release, fixed.requires[package]):
                return False
        return True

    def needs_repairs(self, added):
        """Return forced upgrades, or None when a requirement cannot be repaired."""
        if self.compatible:
            return {}
        forced: dict[Package, list[tuple]] = {}
        for source, release in added.items():
            for target, requirement in release.requires.items():
                if holds(self._version(target, added), requirement):
                    continue
                if (
                    target in added
                    or target in self.selected
                    or target not in self.running
                ):
                    return None
                forced.setdefault(target, []).append((None, requirement))

        for target, release in added.items():
            for source in self.incoming.get(target, ()):
                if source in added:
                    continue
                requiring = self.selected.get(source) or self.running[source]
                wanted = requiring.requires[target]
                if holds(release, wanted):
                    continue
                if source in self.selected:
                    return None
                forced.setdefault(source, []).append((target, release))
        return forced

    def _repair_choices(self, package, constraints, added, price, remaining):
        for release in self.newer(package):
            if price(package, release) > remaining:
                continue
            if all(
                holds(release, value)
                if target is None
                else target not in release.requires
                or holds(value, release.requires[target])
                for target, value in constraints
            ) and self._compatible_with_fixed(package, release, added):
                yield release

    def apply(self, bundle):
        if self.compatible:
            self.selected.update(bundle)
            return
        self.singletons.clear()
        self.hard_domains.clear()
        for package, release in bundle.items():
            for target in self.running[package].requires:
                sources = self.incoming[target]
                sources.remove(package)
                if not sources:
                    del self.incoming[target]
            for target in release.requires:
                self.incoming.setdefault(target, set()).add(package)
            self.selected[package] = release

    def smallest_bundle(self, package, roots, price, remaining, *, budget=None):
        """Repair any new incompatibility until the whole set is simultaneously legal."""
        smallest: dict[Package, Release] | None = None

        def search(added, left):
            nonlocal smallest
            if budget is not None:
                if budget[0] == 0:
                    return
                budget[0] -= 1
            if smallest is not None and len(added) >= len(smallest):
                return
            forced = self.needs_repairs(added)
            if forced is None:
                return
            if not forced:
                smallest = added.copy()
                return
            if smallest is not None and len(added) + len(forced) >= len(smallest):
                return

            # Each violation has a fixed endpoint. The other must move in any completion.
            chosen, alternatives = None, None
            for key, constraints in sorted(forced.items()):
                choices = list(
                    self._repair_choices(key, constraints, added, price, left)
                )
                if not choices:
                    return
                if alternatives is None or len(choices) < len(alternatives):
                    chosen, alternatives = key, choices
            tried = set()
            for release in alternatives or ():
                cost = price(chosen, release)
                if budget is None:
                    signature = (self.catalog.equivalents[release], cost)
                    if signature in tried:
                        continue
                    tried.add(signature)
                added[chosen] = release
                search(added, left - cost)
                del added[chosen]
                if budget is not None and budget[0] == 0:
                    break

        tried_roots = set()
        for release in roots:
            cost = price(package, release)
            if cost > remaining:
                continue
            if budget is None:
                # All requirements see these releases identically at the same slot cost.
                signature = (self.catalog.equivalents[release], cost)
                if signature in tried_roots:
                    continue
                tried_roots.add(signature)
            search({package: release}, remaining - cost)
            if (smallest is not None and len(smallest) == 1) or (
                budget is not None and budget[0] == 0
            ):
                break
        return smallest
