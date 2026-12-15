"""Pure patch selection for the Exposure service."""

from bisect import bisect_left, bisect_right
from collections import defaultdict


def _version_key(version):
    return tuple(int(component) for component in version.split("."))


class _ReleaseOrder:
    def __init__(self, versions):
        ordered = sorted((_version_key(version), version) for version in versions)
        self.keys = [key for key, _ in ordered]
        self.versions = [version for _, version in ordered]
        self._closing_spans = {}

    def closing_spans(self, exposure):
        """Return half-open spans of release indexes outside this advisory."""
        advisory_id = exposure["advisory_id"]
        if advisory_id not in self._closing_spans:
            self._closing_spans[advisory_id] = self._find_closing_spans(exposure)
        return self._closing_spans[advisory_id]

    def _find_closing_spans(self, exposure):
        affected = []
        for interval in exposure["ranges"]:
            introduced = interval["introduced"]
            fixed = interval["fixed"]
            start = (
                0
                if introduced is None
                else bisect_left(self.keys, _version_key(introduced))
            )
            end = (
                len(self.keys)
                if fixed is None
                else bisect_left(self.keys, _version_key(fixed))
            )
            if start < end:
                affected.append((start, end))

        closing = []
        covered_until = 0
        for start, end in sorted(affected):
            if covered_until < start:
                closing.append((covered_until, start))
            covered_until = max(covered_until, end)
        if covered_until < len(self.keys):
            closing.append((covered_until, len(self.keys)))
        return closing


def _baseline_target(order, exposures, first_newer):
    best = None
    for exposure in exposures:
        priority = (-exposure["weight"], exposure["advisory_id"])
        if best is not None and priority >= best[0]:
            continue
        for start, end in order.closing_spans(exposure):
            if first_newer < end:
                best = priority, max(start, first_newer)
                break
    if best is not None:
        (neg_weight, advisory_id), index = best
        return neg_weight, advisory_id, index
    return None


def _weighted_target(order, exposures, first_newer):
    release_count = len(order.versions)
    first_legal = release_count
    weight_changes = [0] * (release_count + 1)
    for exposure in exposures:
        weight = exposure["weight"]
        for start, end in order.closing_spans(exposure):
            if end <= first_newer:
                continue
            if start < first_newer:
                start = first_newer
            if start < first_legal:
                first_legal = start
            weight_changes[start] += weight
            weight_changes[end] -= weight

    if first_legal == release_count:
        return None

    # Sweep the changes to count each closed advisory once at every release.
    # Starting from a legal index also keeps upgrades that close zero-weight exposures.
    best_index = first_legal
    best_weight = 0
    weight = 0
    for index in range(first_legal, release_count):
        weight += weight_changes[index]
        if weight > best_weight:
            best_index = index
            best_weight = weight
    return -best_weight, exposures[0]["package"], best_index


def _select(day, slots, deployments, releases, exposures, choose_target):
    if slots == 0:
        return []

    weekday = day % 7
    eligible_deployments = {
        deployment_id
        for deployment_id, deployment in deployments.items()
        if weekday in deployment["windows"]
    }
    groups = defaultdict(list)
    for exposure in exposures:
        deployment_id = exposure["deployment_id"]
        if deployment_id in eligible_deployments:
            groups[deployment_id, exposure["package"]].append(exposure)

    # One candidate for every eligible deployment/package that can close an exposure.
    release_orders = {}
    candidates = []
    for (deployment_id, package), group in groups.items():
        if package not in release_orders:
            release_orders[package] = _ReleaseOrder(releases.get(package, ()))
        order = release_orders[package]
        first_newer = bisect_right(order.keys, _version_key(group[0]["version"]))
        if first_newer == len(order.versions):
            continue
        target = choose_target(order, group, first_newer)
        if target is not None:
            neg_weight, tie_breaker, index = target
            candidates.append(
                (neg_weight, deployment_id, tie_breaker, package, order.versions[index])
            )

    return [
        {"deployment_id": deployment_id, "package": package, "version": version}
        for _, deployment_id, _, package, version in sorted(candidates)[:slots]
    ]


def select_baseline_upgrades(*, day, slots, deployments, releases, exposures):
    """Select upgrades using the starting policy in Stage 1 section 14."""
    return _select(day, slots, deployments, releases, exposures, _baseline_target)


def select_weighted_upgrades(*, day, slots, deployments, releases, exposures):
    """Select upgrades maximizing the total exposure weight closed on this day."""
    return _select(day, slots, deployments, releases, exposures, _weighted_target)


select_upgrades = select_weighted_upgrades
