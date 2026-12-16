"""Deterministic maintenance planners with ecosystem-aware slots."""

from bisect import bisect_left, bisect_right, insort
from dataclasses import dataclass, field
from fractions import Fraction
from heapq import merge
from itertools import accumulate

from dependency_plan import Catalog, Deployment
from versions import parse_version


def _package_key(record):
    return record["ecosystem"], record["package"]


def _spans(ecosystem, versions, ranges):
    """Translate advisory ranges into disjoint half-open release index ranges."""
    spans = []
    for interval in ranges:
        low, high = interval["introduced"], interval["fixed"]
        start = (
            bisect_left(versions, parse_version(ecosystem, low))
            if low is not None
            else 0
        )
        stop = (
            bisect_left(versions, parse_version(ecosystem, high))
            if high is not None
            else len(versions)
        )
        if start < stop:
            spans.append((start, stop))

    merged: list[tuple[int, int]] = []
    for start, stop in sorted(spans):
        if merged and start <= merged[-1][1]:
            previous_start, previous_stop = merged[-1]
            merged[-1] = (previous_start, max(stop, previous_stop))
        else:
            merged.append((start, stop))
    return merged


@dataclass(eq=False)
class _Advisory:
    weight: int
    spans: tuple[tuple[int, int], ...]
    flag: int

    def first_uncovered(self, start):
        span = bisect_right(self.spans, (start, float("inf"))) - 1
        if span >= 0 and start < self.spans[span][1]:
            return self.spans[span][1]
        return start

    def oldest_shared_fix(self, start, selected):
        position = bisect_left(selected, start)
        while position < len(selected):
            target = selected[position]
            following = self.first_uncovered(target)
            if following == target:
                return target
            position = bisect_left(selected, following, position + 1)
        return None


class _Package:
    def __init__(self, ecosystem, releases, advisories, day):
        ordered = sorted(
            (parse_version(ecosystem, version), version) for version in releases
        )
        self.keys = [key for key, _ in ordered]
        self.releases = [version for _, version in ordered]
        self.index = {version: index for index, version in enumerate(self.releases)}
        self.advisories: dict[str, _Advisory] = {}
        size = len(ordered)
        coverage_events = [0] * (size + 1)
        risk_events = [0] * (size + 1)
        for bit, advisory in enumerate(advisories):
            spans = _spans(ecosystem, self.keys, advisory["ranges"])
            exploited_day = advisory["exploited_day"]
            exploited = exploited_day is not None and exploited_day <= day
            weight = advisory["severity"] * (10 if exploited else 1)
            flag = 1 << bit
            self.advisories[advisory["advisory_id"]] = _Advisory(
                weight, tuple(spans), flag
            )
            for start, stop in spans:
                coverage_events[start] ^= flag
                coverage_events[stop] ^= flag
                risk_events[start] += weight
                risk_events[stop] -= weight

        self.coverage: list[int] = []
        covered = 0
        for event in coverage_events[:-1]:
            covered ^= event
            self.coverage.append(covered)
        self.latest_with_coverage = {
            mask: index for index, mask in enumerate(self.coverage)
        }
        self.risk = list(accumulate(risk_events[:-1]))

        # A bit here means that every release at or above the index is affected.
        self.suffix_coverage = self.coverage.copy()
        self.lowest_risk = list(range(size))
        for index in range(size - 2, -1, -1):
            self.suffix_coverage[index] &= self.suffix_coverage[index + 1]
            later = self.lowest_risk[index + 1]
            if self.risk[later] <= self.risk[index]:
                self.lowest_risk[index] = later


@dataclass
class _Installation:
    package: _Package
    first: int
    criticality: int
    opened: int = 0
    accepted: int = 0
    exposures: list = field(default_factory=list)
    acceptances: list[_Advisory] = field(default_factory=list)
    preferred_fix: tuple[int, int] | None = None

    @property
    def can_close(self):
        return bool(self.opened & ~self.package.suffix_coverage[self.first])


def _add_exposure(day, installation, row):
    advisory_id = row["advisory_id"]
    advisory = installation.package.advisories[advisory_id]
    until = row.get("accepted_until")
    if until is not None and day <= until:
        installation.accepted |= advisory.flag
        installation.acceptances.append(advisory)
    else:
        installation.opened |= advisory.flag
        installation.exposures.append((advisory_id, advisory, row["fix_by"]))


def _attach_grouped_exposures(day, installed, groups, windowed):
    # Each shared row sequence describes the same inventory and ordered risks.
    compiled: dict[int, dict[tuple, _Installation]] = {}
    for deployment_id, rows in groups:
        if deployment_id not in windowed:
            continue
        identity = id(rows)
        if identity not in compiled:
            source: dict[tuple, _Installation] = {}
            for row in rows:
                key = _package_key(row)
                installation = installed.get((deployment_id, *key))
                if installation is not None:
                    _add_exposure(day, installation, row)
                    source[key] = installation
            compiled[identity] = source
            continue
        for key, source_installation in compiled[identity].items():
            installation = installed[(deployment_id, *key)]
            installation.opened = source_installation.opened
            installation.accepted = source_installation.accepted
            installation.exposures = source_installation.exposures
            installation.acceptances = source_installation.acceptances


def _installed_on_day(day, deployments, releases, advisories, exposures):
    release_groups: dict[tuple[str, str], list[str]] = {}
    for row in releases:
        if row["day"] <= day:
            release_groups.setdefault(_package_key(row), []).append(row["version"])
    advisory_groups: dict[tuple[str, str], list[dict]] = {}
    for row in advisories:
        package_key = _package_key(row)
        if package_key in release_groups and row["published_day"] <= day:
            advisory_groups.setdefault(package_key, []).append(row)

    packages = {
        key: _Package(key[0], versions, advisory_groups.get(key, ()), day)
        for key, versions in release_groups.items()
    }
    installed: dict[tuple[str, str, str], _Installation] = {}
    grouped = getattr(exposures, "groups", None)
    windowed = set()
    for deployment in deployments:
        if day % 7 not in deployment["windows"]:
            continue
        windowed.add(deployment["deployment_id"])
        for row in deployment["packages"]:
            ecosystem, name = _package_key(row)
            package = packages.get((ecosystem, name))
            if package is None:
                continue
            # The running version might have been yanked or scanned with an alias.
            running = parse_version(ecosystem, row["version"])
            first = bisect_right(package.keys, running)
            if first < len(package.releases):
                key = (deployment["deployment_id"], ecosystem, name)
                installed[key] = _Installation(
                    package, first, deployment["criticality"]
                )

    if grouped is None:
        for row in exposures:
            key = (row["deployment_id"], row["ecosystem"], row["package"])
            installation = installed.get(key)
            if installation is not None:
                _add_exposure(day, installation, row)
    else:
        _attach_grouped_exposures(day, installed, grouped, windowed)
    return installed


def _upgrade(key, version):
    deployment_id, ecosystem, package = key
    return {
        "deployment_id": deployment_id,
        "ecosystem": ecosystem,
        "package": package,
        "version": version,
    }


def _slot_key(key, target):
    deployment_id, ecosystem, package = key
    return ecosystem, package, target, deployment_id if ecosystem == "plain" else ""


def _baseline(day, slots, installed):
    ranked: list[tuple] = []
    for key, installation in installed.items():
        if not installation.can_close:
            continue
        best_by_coverage: dict[tuple, tuple] = {}
        for advisory_id, advisory, fix_by in installation.exposures:
            oldest = advisory.first_uncovered(installation.first)
            if oldest < len(installation.package.releases):
                weight = (
                    advisory.weight
                    * installation.criticality
                    * (5 if day > fix_by else 1)
                )
                previous = best_by_coverage.get(advisory.spans)
                # Equivalent exposures have the same possible targets. Once slots
                # are full, the set of paid targets cannot grow.
                if previous is None or (-weight, advisory_id) < (
                    previous[0],
                    previous[2],
                ):
                    best_by_coverage[advisory.spans] = (
                        -weight,
                        key[0],
                        advisory_id,
                        key,
                        oldest,
                        advisory,
                    )
        ranked.extend(best_by_coverage.values())

    ranked.sort()
    used = 0
    shared: dict[tuple[str, str], list[int]] = {}
    selected = {}
    for _, _, _, key, oldest, advisory in ranked:
        if key in selected:
            continue
        installation = installed[key]
        _, ecosystem, package = key
        if ecosystem == "plain":
            if used == slots:
                continue
            used += 1
            target = oldest
        else:
            targets = shared.setdefault((ecosystem, package), [])
            if used == slots:
                target = advisory.oldest_shared_fix(installation.first, targets)
                if target is None:
                    continue
            else:
                target = oldest
                position = bisect_left(targets, target)
                if position == len(targets) or targets[position] != target:
                    insort(targets, target)
                    used += 1
        selected[key] = _upgrade(key, installation.package.releases[target])
    return list(selected.values())


def _risk_adjustments(installation, overdue):
    """Adjust target risk for retained overdue and accepted exposures."""
    first = installation.first
    pending = [0] * (len(installation.package.releases) - first + 1)
    changes = [(advisory, 4 * advisory.weight) for advisory in overdue]
    changes.extend(
        (advisory, -advisory.weight) for advisory in installation.acceptances
    )
    for advisory, change in changes:
        for start, stop in advisory.spans:
            if stop > first:
                pending[start - first if start > first else 0] += change
                pending[stop - first] -= change
    return accumulate(pending)


def _best_fix(installation, overdue, current_risk):
    package, first = installation.package, installation.first
    cheapest = package.lowest_risk[first]
    coverage = package.coverage[cheapest]
    if not installation.accepted and installation.opened & ~coverage:
        retained = [
            advisory
            for advisory in overdue
            if advisory.weight and coverage & advisory.flag
        ]
        if all(package.suffix_coverage[first] & advisory.flag for advisory in retained):
            # This release reaches the lower bound on both base risk and overdue risk.
            overdue_risk = 4 * sum(advisory.weight for advisory in retained)
            return current_risk - package.risk[cheapest] - overdue_risk, cheapest

    risk_adjustments = _risk_adjustments(installation, overdue)
    best_risk, best_index = None, None
    for index, premium in zip(range(first, len(package.releases)), risk_adjustments):
        if installation.opened & ~package.coverage[index]:
            new_risk = package.risk[index] + premium
            if best_risk is None or new_risk <= best_risk:
                best_risk, best_index = new_risk, index
    return current_risk - best_risk, best_index


def _preventive(installed, active, occupied, remaining):
    preventive: dict[tuple, list] = {}
    upgrades = []
    for key, installation in installed.items():
        if key in occupied or key[1] == "plain":
            continue
        package, first, opened = (
            installation.package,
            installation.first,
            installation.opened | installation.accepted,
        )
        latest = package.latest_with_coverage.get(opened, -1)
        if latest < first:
            continue
        for target in active.get(key[1:], ()):
            if target >= first and package.coverage[target] == opened:
                upgrades.append(_upgrade(key, package.releases[target]))
                break
        else:
            if remaining:
                gain = installation.criticality * (latest - first + 1)
                preventive.setdefault(_slot_key(key, latest), []).append((key, gain))

    ranked = sorted(
        (-sum(gain for _, gain in choices), key) for key, choices in preventive.items()
    )
    for _, slot_key in ranked[:remaining]:
        for key, _ in sorted(preventive[slot_key]):
            upgrades.append(_upgrade(key, installed[key].package.releases[slot_key[2]]))
    return upgrades


def _candidate(day, slots, installed):
    bundles: dict[tuple, list] = {}
    fixes: dict[tuple, tuple] = {}
    for key, installation in installed.items():
        if not installation.can_close:
            continue
        overdue = tuple(
            advisory for _, advisory, fix_by in installation.exposures if day > fix_by
        )
        profile = (
            installation.package,
            installation.first,
            installation.opened,
            installation.accepted,
            overdue,
        )
        if profile not in fixes:
            current_risk = sum(
                advisory.weight for _, advisory, _ in installation.exposures
            )
            current_risk += 4 * sum(advisory.weight for advisory in overdue)
            fixes[profile] = _best_fix(installation, overdue, current_risk)
        gain, target = fixes[profile]
        installation.preferred_fix = gain, target
        slot_key = _slot_key(key, target)
        bundles.setdefault(slot_key, []).append((key, gain * installation.criticality))

    ranked = sorted(
        (-sum(gain for _, gain in choices), key) for key, choices in bundles.items()
    )[:slots]
    upgrades = []
    occupied = set()
    active: dict[tuple[str, str], list[int]] = {}
    for _, slot_key in ranked:
        target = slot_key[2]
        if slot_key[0] != "plain":
            active.setdefault(slot_key[:2], []).append(target)
        for key, _ in sorted(bundles[slot_key]):
            upgrades.append(_upgrade(key, installed[key].package.releases[target]))
            occupied.add(key)
    for targets in active.values():
        targets.sort(reverse=True)
    upgrades.extend(_preventive(installed, active, occupied, slots - len(ranked)))
    return upgrades


def _valid(upgrades, slots, installed):
    if not isinstance(upgrades, list) or len(upgrades) > len(installed):
        return False
    groups = set()
    seen = set()
    for upgrade in upgrades:
        expected_fields = {"deployment_id", "ecosystem", "package", "version"}
        if not isinstance(upgrade, dict) or upgrade.keys() != expected_fields:
            return False
        if not all(isinstance(value, str) for value in upgrade.values()):
            return False
        key = (upgrade["deployment_id"], upgrade["ecosystem"], upgrade["package"])
        installation = installed.get(key)
        if installation is None or key in seen:
            return False
        target = installation.package.index.get(upgrade["version"])
        if target is None or target < installation.first:
            return False
        groups.add(_slot_key(key, target))
        if len(groups) > slots:
            return False
        seen.add(key)

    return len(groups) == slots or all(
        not installation.can_close or key in seen
        for key, installation in installed.items()
    )


class _Maintenance:
    def __init__(
        self, day, slots, catalog, deployments, installations, *, compatible=False
    ):
        self.day = day
        self.slots = slots
        self.catalog = catalog
        self.installations = installations
        self.compatible = compatible
        self.deployments = {
            deployment["deployment_id"]: deployment
            for deployment in deployments
            if day % 7 in deployment["windows"]
        }
        self.contexts: dict[str, Deployment] = {}
        self.used: set[tuple] = set()
        self.shared: dict[tuple[str, str], list[int]] = {}
        self.upgrades: list[dict] = []
        self.assigned: set[tuple[str, str, str]] = set()
        self.first_possible: dict[tuple[str, str, str], int] = {}
        self.complete_bundles: dict[tuple, dict | None] = {}
        self.repair_shapes: dict[tuple, tuple] = {}
        self.proposal_repairs: dict[tuple, tuple[int, dict | None]] = {}
        self.deferred_walks: dict[str, dict] = {}
        self.exhausted = False

    @property
    def remaining(self):
        return self.slots - len(self.used)

    def context(self, deployment_id):
        if deployment_id not in self.contexts:
            self.contexts[deployment_id] = Deployment(
                self.catalog,
                self.deployments[deployment_id]["packages"],
                compatible=self.compatible,
            )
        return self.contexts[deployment_id]

    def _price(self, deployment_id, package, release):
        return int(_slot_key((deployment_id, *package), release.order) not in self.used)

    def add(self, deployment_id, bundle):
        self.context(deployment_id).apply(bundle)
        self.repair_shapes.clear()
        for package, release in sorted(bundle.items()):
            key = (deployment_id, *package)
            slot = _slot_key(key, release.order)
            if slot not in self.used:
                self.used.add(slot)
                if package[0] != "plain":
                    index = bisect_left(self.catalog.orders[package], release.order)
                    insort(self.shared.setdefault(package, []), index)
            self.upgrades.append(_upgrade(key, release.version))
            self.assigned.add(key)

    def _roots(self, key, installation, advisory):
        package = key[1:]
        targets = self.catalog.targets[package]
        first, end = self.context(key[0]).root_domain(package)
        first = max(first, installation.first)
        if self.remaining == 0:
            if package[0] != "plain":
                for index in self.shared.get(package, ()):
                    if (
                        first <= index < end
                        and advisory.first_uncovered(index) == index
                    ):
                        yield targets[index]
            return
        index = first
        while index < end:
            index = advisory.first_uncovered(index)
            if index < end:
                yield targets[index]
            index += 1

    def _repair_shape(self, deployment_id, package):
        component = self.catalog.component(package)
        key = (deployment_id, component)
        if key not in self.repair_shapes:
            context = self.context(deployment_id)
            self.repair_shapes[key] = tuple(
                (
                    context.running.get(name),
                    context.selected.get(name),
                    tuple(self.shared.get(name, ())),
                )
                for name in component
            )
        return self.repair_shapes[key]

    def _bundle(self, key, roots, *, coverage):
        deployment_id, package = key[0], key[1:]
        context = self.context(deployment_id)
        if package in context.selected:
            return None

        def price(package, release):
            return self._price(deployment_id, package, release)

        # Irrelevant packages and deployment IDs cannot change a repair in this component.
        shape = self._repair_shape(deployment_id, package)
        signature = (package, coverage, shape, self.remaining)
        if signature not in self.complete_bundles:
            if len(self.complete_bundles) == 4096:
                self.complete_bundles.clear()
            self.complete_bundles[signature] = context.smallest_bundle(
                package, roots, price, self.remaining
            )
        return self.complete_bundles[signature]

    def _proposal_repair(self, key, release, budget):
        deployment_id, package = key[0], key[1:]
        # Proposals are searched before any bundles consume slots.
        signature = (package, release, self._repair_shape(deployment_id, package))
        cached = self.proposal_repairs.get(signature)
        if cached is not None and cached[0] < budget[0]:
            spent, bundle = cached
            budget[0] -= spent
            return bundle

        def price(package, release):
            return self._price(deployment_id, package, release)

        initial = budget[0]
        bundle = self.context(deployment_id).smallest_bundle(
            package, (release,), price, self.remaining, budget=budget
        )
        # Only cache complete searches and charge their original node cost on a hit.
        if budget[0]:
            self.proposal_repairs[signature] = (initial - budget[0], bundle)
        return bundle

    def _walk(self, opportunities):
        changed = set()
        blocked: dict[str, set[tuple[str, str]]] = {}
        full = self.remaining == 0
        for (
            _,
            deployment_id,
            _,
            key,
            installation,
            advisory,
            first_fix,
        ) in opportunities:
            if full and not self.shared:
                break
            if key in self.assigned or deployment_id in self.deferred_walks:
                continue
            package = key[1:]
            if full and package not in self.shared:
                continue
            if package in blocked.get(deployment_id, ()):
                continue
            context = self.context(deployment_id)
            # An earlier release cannot close any ranked exposure for this package.
            legal = context.legal_singletons(package, self.first_possible[key])
            if not legal:
                blocked.setdefault(deployment_id, set()).add(package)
                continue
            if legal[-1] < first_fix:
                continue
            if not full:
                target = advisory.oldest_shared_fix(installation.first, legal)
            else:
                shared = self.shared[package]
                target = advisory.oldest_shared_fix(installation.first, shared)
                while target is not None:
                    position = bisect_left(legal, target)
                    if position == len(legal):
                        target = None
                        break
                    if legal[position] == target:
                        break
                    target = advisory.oldest_shared_fix(legal[position], shared)
            if target is not None:
                self.add(
                    deployment_id, {package: self.catalog.targets[package][target]}
                )
                changed.add(key)
                full = self.remaining == 0
                blocked.pop(deployment_id, None)
        return changed

    def complete(self, opportunities):
        per_deployment: dict[str, list] = {}
        packages: dict[str, set[tuple[str, str]]] = {}
        for opportunity in opportunities:
            per_deployment.setdefault(opportunity[1], []).append(opportunity)
        for key in self.first_possible:
            deployment_id = key[0]
            packages.setdefault(deployment_id, set()).add(key[1:])

        def revisit(deployment_ids):
            paid = self.shared.keys() if self.remaining == 0 else None
            pending_walks = []
            for deployment_id in deployment_ids:
                remaining = (
                    packages[deployment_id]
                    - self.contexts[deployment_id].selected.keys()
                )
                if remaining and (paid is None or not remaining.isdisjoint(paid)):
                    deferred = self.deferred_walks.pop(deployment_id, None)
                    if deferred is not None:
                        per_deployment[deployment_id] = _rank_exposures(
                            self.day, deferred, self, defer_blocked=False
                        )
                    pending_walks.append(per_deployment[deployment_id])
            return merge(*pending_walks)

        pending = opportunities
        bundle_opportunities = None
        first_unassigned = 0
        while True:
            if self.remaining == 0 and not self.shared:
                return
            changed = self._walk(pending)
            if changed:
                # An unchanged deployment cannot gain a legal singleton as slots run out.
                pending = revisit({key[0] for key in changed})
                continue
            if bundle_opportunities is None:
                bundle_opportunities = self._bundle_opportunities(opportunities)
            for index in range(first_unassigned, len(bundle_opportunities)):
                _, deployment_id, _, key, installation, advisory, _ = (
                    bundle_opportunities[index]
                )
                if key in self.assigned:
                    if index == first_unassigned:
                        first_unassigned += 1
                    continue
                if self.remaining == 0 and key[1:] not in self.shared:
                    continue
                bundle = self._bundle(
                    key,
                    self._roots(key, installation, advisory),
                    coverage=advisory.spans,
                )
                if bundle is not None:
                    self.add(deployment_id, bundle)
                    pending = revisit((deployment_id,))
                    break
            else:
                self.exhausted = True
                return

    def _bundle_opportunities(self, opportunities):
        ranked = []
        checked = set()
        paid = self.shared.keys() if self.remaining == 0 else None
        # A bundle pass changes nothing before the first success. Equivalent exposure
        # ranges can therefore share that pass's search without changing its priority.
        for opportunity in opportunities:
            _, _, _, key, _, advisory, _ = opportunity
            if key in self.assigned or (paid is not None and key[1:] not in paid):
                continue
            signature = (key, advisory.spans)
            if signature not in checked:
                checked.add(signature)
                ranked.append(opportunity)
        return ranked

    def _alternative_roots(self, key, installation, preferred):
        deployment_id, package = key[0], key[1:]
        context = self.context(deployment_id)
        first, end = context.root_domain(package)
        coverage = installation.package.coverage
        if not any(
            installation.opened & ~coverage[index] for index in range(first, end)
        ):
            return []
        overdue = tuple(
            advisory
            for _, advisory, fix_by in installation.exposures
            if self.day > fix_by
        )
        adjustments = _risk_adjustments(installation, overdue)
        targets = self.catalog.targets[package]
        initial = (
            self.catalog.equivalents[preferred],
            self._price(deployment_id, package, preferred),
        )
        ranked: dict[tuple, tuple[tuple[int, int], int]] = {}
        for index, adjustment in zip(range(installation.first, end), adjustments):
            if (
                index < first
                or not installation.opened & ~installation.package.coverage[index]
            ):
                continue
            target = targets[index]
            price = self._price(deployment_id, package, target)
            signature = (self.catalog.equivalents[target], price)
            if price > self.remaining or signature == initial:
                continue
            choice = ((installation.package.risk[index] + adjustment, -index), index)
            if signature not in ranked or choice < ranked[signature]:
                ranked[signature] = choice
        return [targets[index] for _, index in sorted(ranked.values())[:6]]

    def _candidate_bundle(self, key, release, budget):
        deployment_id, package = key[0], key[1:]
        context = self.context(deployment_id)
        if self._price(deployment_id, package, release) <= self.remaining:
            if context.needs_repairs({package: release}) == {}:
                return {package: release}
            if budget[0]:
                bundle = self._proposal_repair(key, release, budget)
                if bundle is not None:
                    return bundle
        if budget[0]:
            for alternative in self._alternative_roots(
                key, self.installations[key], release
            ):
                bundle = self._proposal_repair(key, alternative, budget)
                if bundle is not None:
                    return bundle
                if budget[0] == 0:
                    break
        return None

    def _bundle_gain(self, deployment_id, bundle):
        gain = 0
        for package, release in bundle.items():
            installation = self.installations[(deployment_id, *package)]
            target = installation.package.index[release.version]
            preferred = installation.preferred_fix
            if preferred is not None and preferred[1] == target:
                gain += preferred[0] * installation.criticality
                continue
            coverage = installation.package.coverage[target]
            old_risk, new_risk = 0, installation.package.risk[target]
            new_risk -= sum(
                advisory.weight
                for advisory in installation.acceptances
                if advisory.flag & coverage
            )
            for _, advisory, fix_by in installation.exposures:
                old_risk += advisory.weight
                if self.day > fix_by:
                    premium = 4 * advisory.weight
                    old_risk += premium
                    if advisory.flag & coverage:
                        new_risk += premium
            gain += (old_risk - new_risk) * installation.criticality
        return gain

    def add_candidates(self, proposal):
        budget = [8192]
        offers: dict[tuple, dict] = {}
        neutrals = []
        for upgrade in proposal:
            key = (upgrade["deployment_id"], upgrade["ecosystem"], upgrade["package"])
            deployment_id, package = key[0], key[1:]
            release = self.catalog.spelling[package][upgrade["version"]]
            installation = self.installations[key]
            target = installation.package.index[release.version]
            if not installation.opened & ~installation.package.coverage[target]:
                neutrals.append((deployment_id, package, release))
                continue
            bundle = self._candidate_bundle(key, release, budget)
            if bundle is None:
                continue
            gain = self._bundle_gain(deployment_id, bundle)
            if gain > 0:
                if len(bundle) == 1:
                    groups = (_slot_key(key, bundle[package].order),)
                else:
                    groups = tuple(
                        sorted(
                            _slot_key((deployment_id, *name), move.order)
                            for name, move in bundle.items()
                        )
                    )
                offers.setdefault(groups, {}).setdefault(
                    deployment_id, (package, bundle, gain)
                )

        self.proposal_repairs.clear()

        ranked = []
        for slots, group in offers.items():
            gain = sum(offer[2] for offer in group.values())
            rank = -gain if len(slots) == 1 else -Fraction(gain, len(slots))
            ranked.append((rank, -gain, slots))
        for _, _, slots in sorted(ranked):
            for deployment_id, (package, bundle, _) in offers[slots].items():
                context = self.context(deployment_id)
                if package in context.selected or any(
                    name in context.selected and context.selected[name] is not release
                    for name, release in bundle.items()
                ):
                    continue
                added = {
                    name: release
                    for name, release in bundle.items()
                    if name not in context.selected
                }
                cost = sum(
                    self._price(deployment_id, name, release)
                    for name, release in added.items()
                )
                if cost <= self.remaining and context.needs_repairs(added) == {}:
                    self.add(deployment_id, added)

        for deployment_id, package, release in neutrals:
            context = self.context(deployment_id)
            if (
                package not in context.selected
                and self._price(deployment_id, package, release) <= self.remaining
                and context.needs_repairs({package: release}) == {}
            ):
                self.add(deployment_id, {package: release})

    def valid(self):
        costs = set()
        by_deployment: dict[str, dict] = {}
        for upgrade in self.upgrades:
            if not isinstance(upgrade, dict) or upgrade.keys() != {
                "deployment_id",
                "ecosystem",
                "package",
                "version",
            }:
                return False
            if not all(isinstance(value, str) for value in upgrade.values()):
                return False
            key = (upgrade["deployment_id"], upgrade["ecosystem"], upgrade["package"])
            if key[0] not in self.deployments:
                return False
            context = self.context(key[0])
            package = key[1:]
            release = self.catalog.spelling.get(package, {}).get(upgrade["version"])
            running = context.running.get(package)
            if release is None or running is None or release.order <= running.order:
                return False
            checked = by_deployment.setdefault(key[0], {})
            if package in checked:
                return False
            checked[package] = release
            costs.add(_slot_key(key, release.order))
        if costs != self.used or len(costs) > self.slots:
            return False
        for deployment_id, context in self.contexts.items():
            checked = by_deployment.get(deployment_id, {})
            if checked != context.selected or context.needs_repairs(checked) != {}:
                return False
        return len(costs) == self.slots or self.exhausted


def _rank_exposures(day, installed, plan, *, defer_blocked=True):
    opportunities = []
    first_fixes: dict[tuple, int] = {}
    by_deployment: dict[str, dict] = {}
    for key, installation in installed.items():
        if key not in plan.assigned and installation.can_close:
            by_deployment.setdefault(key[0], {})[key] = installation
    if defer_blocked:
        for deployment_id, relevant in by_deployment.items():
            if len(relevant) < 2:
                continue
            context = plan.context(deployment_id)
            if not any(
                installation.opened & ~installation.package.coverage[target]
                for key, installation in relevant.items()
                for target in context.legal_singletons(key[1:], installation.first)
            ):
                # Only a bundle can change this deployment before its first walk.
                plan.deferred_walks[deployment_id] = relevant
    for key, installation in installed.items():
        if key in plan.assigned or not installation.can_close:
            continue
        first, end = plan.context(key[0]).root_domain(key[1:])
        if first >= end:
            continue
        minimum = end
        merge_coverage = (
            len(by_deployment[key[0]]) == 1 or key[0] in plan.deferred_walks
        )
        by_coverage: dict[tuple, tuple] = {}
        for advisory_id, advisory, fix_by in installation.exposures:
            lookup = (advisory, first)
            if lookup not in first_fixes:
                first_fixes[lookup] = advisory.first_uncovered(first)
            first_fix = first_fixes[lookup]
            if first_fix < end:
                if first_fix < minimum:
                    minimum = first_fix
                weight = (
                    advisory.weight
                    * installation.criticality
                    * (5 if day > fix_by else 1)
                )
                if merge_coverage:
                    previous = by_coverage.get(advisory.spans)
                    if previous is not None and (-weight, advisory_id) >= (
                        previous[0],
                        previous[2],
                    ):
                        continue
                opportunity = (
                    -weight,
                    key[0],
                    advisory_id,
                    key,
                    installation,
                    advisory,
                    first_fix,
                )
                if merge_coverage:
                    by_coverage[advisory.spans] = opportunity
                else:
                    opportunities.append(opportunity)
        opportunities.extend(by_coverage.values())
        if minimum < end:
            plan.first_possible[key] = minimum
    opportunities.sort()
    return opportunities


def choose_upgrades(
    day, slots, deployments, releases, advisories, exposures, *, policy
):
    """Return only upgrades whose simultaneous application meets the plan rules."""
    if policy not in {"baseline", "candidate"}:
        raise ValueError(f"Unknown planning policy: {policy}")
    if slots == 0:
        return []
    targets = [row for row in releases if not row.get("yanked", False)]
    installed = _installed_on_day(day, deployments, targets, advisories, exposures)
    proposal = _candidate(day, slots, installed) if policy == "candidate" else None
    if not any(row.get("requires") and row["day"] <= day for row in releases):
        if _valid(proposal, slots, installed):
            return proposal
        return _baseline(day, slots, installed)

    catalog = Catalog(day, releases)
    valid_proposal = _valid(proposal, slots, installed)
    compatible = (
        policy == "baseline" or valid_proposal
    ) and catalog.requirements_always_hold(deployments, day)
    if policy == "baseline" and compatible:
        return _baseline(day, slots, installed)
    plan = _Maintenance(
        day, slots, catalog, deployments, installed, compatible=compatible
    )
    if valid_proposal:
        plan.add_candidates(proposal)
        plan.complete(_rank_exposures(day, installed, plan))
        if plan.valid():
            return plan.upgrades
        plan = _Maintenance(
            day, slots, catalog, deployments, installed, compatible=compatible
        )
    plan.complete(_rank_exposures(day, installed, plan))
    return plan.upgrades
