"""Deterministic maintenance planners with ecosystem-aware slots."""

from bisect import bisect_left, bisect_right, insort
from dataclasses import dataclass, field
from itertools import accumulate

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
    spans: list[tuple[int, int]]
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
            self.advisories[advisory["advisory_id"]] = _Advisory(weight, spans, flag)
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
    exposures: list = field(default_factory=list)

    @property
    def can_close(self):
        return bool(self.opened & ~self.package.suffix_coverage[self.first])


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
    for deployment in deployments:
        if day % 7 not in deployment["windows"]:
            continue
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

    for row in exposures:
        key = (row["deployment_id"], row["ecosystem"], row["package"])
        installation = installed.get(key)
        if installation is not None:
            advisory_id = row["advisory_id"]
            advisory = installation.package.advisories[advisory_id]
            installation.opened |= advisory.flag
            installation.exposures.append((advisory_id, advisory, row["fix_by"]))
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
    ranked = []
    for key, installation in installed.items():
        if not installation.can_close:
            continue
        for advisory_id, advisory, fix_by in installation.exposures:
            oldest = advisory.first_uncovered(installation.first)
            if oldest < len(installation.package.releases):
                weight = (
                    advisory.weight
                    * installation.criticality
                    * (5 if day > fix_by else 1)
                )
                ranked.append((-weight, key[0], advisory_id, key, oldest, advisory))

    used = 0
    shared: dict[tuple[str, str], list[int]] = {}
    selected = {}
    for _, _, _, key, oldest, advisory in sorted(ranked):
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


def _overdue_adjustments(installation, overdue):
    """Add only the overdue premium, which applies to retained exposures."""
    first = installation.first
    pending = [0] * (len(installation.package.releases) - first + 1)
    for advisory in overdue:
        premium = 4 * advisory.weight
        for start, stop in advisory.spans:
            if stop > first:
                pending[start - first if start > first else 0] += premium
                pending[stop - first] -= premium
    return accumulate(pending)


def _best_fix(installation, overdue, current_risk):
    package, first = installation.package, installation.first
    cheapest = package.lowest_risk[first]
    coverage = package.coverage[cheapest]
    if installation.opened & ~coverage:
        retained = [
            advisory
            for advisory in overdue
            if advisory.weight and coverage & advisory.flag
        ]
        if all(package.suffix_coverage[first] & advisory.flag for advisory in retained):
            # This release reaches the lower bound on both base risk and overdue risk.
            overdue_risk = 4 * sum(advisory.weight for advisory in retained)
            return current_risk - package.risk[cheapest] - overdue_risk, cheapest

    risk_adjustments = _overdue_adjustments(installation, overdue)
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
            installation.opened,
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
            overdue,
        )
        if profile not in fixes:
            current_risk = sum(
                advisory.weight for _, advisory, _ in installation.exposures
            )
            current_risk += 4 * sum(advisory.weight for advisory in overdue)
            fixes[profile] = _best_fix(installation, overdue, current_risk)
        gain, target = fixes[profile]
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


def choose_upgrades(
    day, slots, deployments, releases, advisories, exposures, *, policy
):
    """Return a legal plan from eligible deployments and released targets."""
    if policy not in {"baseline", "candidate"}:
        raise ValueError(f"Unknown planning policy: {policy}")
    if slots == 0:
        return []
    installed = _installed_on_day(day, deployments, releases, advisories, exposures)
    if policy == "candidate":
        proposal = _candidate(day, slots, installed)
        if _valid(proposal, slots, installed):
            return proposal
    return _baseline(day, slots, installed)
