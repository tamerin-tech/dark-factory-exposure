"""Deterministic maintenance planners for Stage 1."""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from itertools import accumulate


def _version(text):
    return tuple(map(int, text.split(".")))


def _spans(versions, ranges):
    """Translate advisory ranges into disjoint half-open release index ranges."""
    spans = []
    for interval in ranges:
        low, high = interval["introduced"], interval["fixed"]
        start = bisect_left(versions, _version(low)) if low is not None else 0
        stop = (
            bisect_left(versions, _version(high)) if high is not None else len(versions)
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
    spans: list
    flag: int

    def first_fix(self, current):
        span = bisect_right(self.spans, (current, float("inf"))) - 1
        return self.spans[span][1]


class _Package:
    def __init__(self, releases, advisories, day):
        releases = sorted((_version(version), version) for version in releases)
        versions = [value for value, _ in releases]
        self.releases = [version for _, version in releases]
        self.index = {version: index for index, version in enumerate(self.releases)}
        self.advisories = {}
        size = len(releases)
        coverage_events = [0] * (size + 1)
        risk_events = [0] * (size + 1)
        for bit, advisory in enumerate(advisories):
            spans = _spans(versions, advisory["ranges"])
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

        self.coverage = []
        covered = 0
        for event in coverage_events[:-1]:
            covered ^= event
            self.coverage.append(covered)
        self.risk = list(accumulate(risk_events[:-1]))

        # A bit here means that every release at or above the index is affected.
        self.suffix_coverage = self.coverage.copy()
        for index in range(size - 2, -1, -1):
            self.suffix_coverage[index] &= self.suffix_coverage[index + 1]


@dataclass
class _Installation:
    package: _Package
    current: int
    criticality: int
    exposures: list = field(default_factory=list)

    @property
    def can_close(self):
        return (
            self.package.coverage[self.current]
            != self.package.suffix_coverage[self.current]
        )


def _installed_on_day(day, deployments, releases, advisories, exposures):
    release_groups: dict[str, list[str]] = {}
    for row in releases:
        if row["day"] <= day:
            release_groups.setdefault(row["package"], []).append(row["version"])
    advisory_groups: dict[str, list[dict]] = {}
    for row in advisories:
        if row["published_day"] <= day:
            advisory_groups.setdefault(row["package"], []).append(row)

    packages = {
        name: _Package(versions, advisory_groups.get(name, ()), day)
        for name, versions in release_groups.items()
        if len(versions) > 1
    }
    installed = {}
    for deployment in deployments:
        if day % 7 not in deployment["windows"]:
            continue
        for row in deployment["packages"]:
            name = row["package"]
            package = packages.get(name)
            if package is None:
                continue
            current = package.index.get(row["version"])
            if current is not None and current + 1 < len(package.releases):
                key = (deployment["deployment_id"], name)
                installed[key] = _Installation(
                    package, current, deployment["criticality"]
                )

    closable = {
        key: installation
        for key, installation in installed.items()
        if installation.can_close
    }
    for row in exposures:
        installation = closable.get((row["deployment_id"], row["package"]))
        if installation is not None:
            advisory_id = row["advisory_id"]
            advisory = installation.package.advisories[advisory_id]
            installation.exposures.append((advisory_id, advisory, row["fix_by"]))
    return installed


def _upgrade(key, version):
    deployment_id, package = key
    return {"deployment_id": deployment_id, "package": package, "version": version}


def _baseline(day, slots, installed):
    ranked = []
    for key, installation in installed.items():
        best = None
        for advisory_id, advisory, fix_by in installation.exposures:
            fix = advisory.first_fix(installation.current)
            if fix == len(installation.package.releases):
                continue
            weight = (
                advisory.weight * installation.criticality * (5 if day > fix_by else 1)
            )
            entry = (-weight, key[0], advisory_id, key[1], fix)
            if best is None or entry < best:
                best = entry
        if best is not None:
            ranked.append(best)

    selected = []
    for _, deployment, _, package, fix in sorted(ranked)[:slots]:
        key = (deployment, package)
        selected.append(_upgrade(key, installed[key].package.releases[fix]))
    return selected


def _overdue_adjustments(installation, overdue):
    """Add only the overdue premium, which applies to retained exposures."""
    current = installation.current
    pending = [0] * (len(installation.package.releases) - current + 1)
    for advisory in overdue:
        premium = 4 * advisory.weight
        for start, stop in advisory.spans:
            if stop > current:
                pending[start - current if start > current else 0] += premium
                pending[stop - current] -= premium
    return accumulate(pending)


def _best_fix(installation, overdue):
    package, current = installation.package, installation.current
    latest = package.coverage[-1]
    if latest == package.suffix_coverage[current + 1]:
        # Every other newer release holds the same advisories or a superset.
        # Their weights are nonnegative, so the latest release wins the tie too.
        gain = package.risk[current] - package.risk[-1]
        gain += 4 * sum(
            advisory.weight for advisory in overdue if not latest & advisory.flag
        )
        return gain, package.releases[-1]

    adjustments = _overdue_adjustments(installation, overdue)
    old_risk = package.risk[current] + next(adjustments)
    opened = package.coverage[current]
    best_risk, best_index = None, None
    for index, premium in zip(range(current + 1, len(package.releases)), adjustments):
        if opened & ~package.coverage[index]:
            new_risk = package.risk[index] + premium
            if best_risk is None or new_risk <= best_risk:
                best_risk, best_index = new_risk, index
    return old_risk - best_risk, package.releases[best_index]


def _candidate(day, slots, installed):
    ranked = []
    fixes = {}
    for key, installation in installed.items():
        if installation.can_close:
            overdue = tuple(
                advisory
                for _, advisory, fix_by in installation.exposures
                if day > fix_by
            )
            # Identical installed and overdue advisories imply the same per-unit gain.
            profile = (installation.package, installation.current, overdue)
            if profile not in fixes:
                fixes[profile] = _best_fix(installation, overdue)
            gain, version = fixes[profile]
            ranked.append((-gain * installation.criticality, key, version))
    return [_upgrade(key, version) for _, key, version in sorted(ranked)[:slots]]


def _valid(upgrades, slots, installed):
    if not isinstance(upgrades, list) or len(upgrades) > slots:
        return False
    seen = set()
    for upgrade in upgrades:
        if not isinstance(upgrade, dict) or upgrade.keys() != {
            "deployment_id",
            "package",
            "version",
        }:
            return False
        if not all(isinstance(value, str) for value in upgrade.values()):
            return False
        key = (upgrade["deployment_id"], upgrade["package"])
        installation = installed.get(key)
        if installation is None or key in seen:
            return False
        target = installation.package.index.get(upgrade["version"])
        if target is None or target <= installation.current:
            return False
        seen.add(key)

    return len(upgrades) == slots or all(
        not installation.can_close or key in seen
        for key, installation in installed.items()
    )


def choose_upgrades(
    day, slots, deployments, releases, advisories, exposures, *, policy
):
    """Return a legal plan without changing the request snapshot or installed versions."""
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
