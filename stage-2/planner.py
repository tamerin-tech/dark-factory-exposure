"""Pure patch selection for the Exposure service."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from heapq import merge
from itertools import accumulate, islice
from operator import add, itemgetter, sub

from versions import version_key


class _ReleaseOrder:
    def __init__(self, ecosystem, versions):
        self.ecosystem = ecosystem
        ordered = sorted(
            (version_key(ecosystem, version), version) for version in versions
        )
        self.keys = [key for key, _ in ordered]
        self.versions = [version for _, version in ordered]
        self._closing_spans = {}

    def first_newer(self, version):
        return bisect_right(self.keys, version_key(self.ecosystem, version))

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
                else bisect_left(self.keys, version_key(self.ecosystem, introduced))
            )
            end = (
                len(self.keys)
                if fixed is None
                else bisect_left(self.keys, version_key(self.ecosystem, fixed))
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


def _eligible_groups(day, deployments, exposures):
    weekday = day % 7
    eligible_deployments = {
        deployment_id
        for deployment_id, deployment in deployments.items()
        if not deployment["frozen"] and weekday in deployment["windows"]
    }
    groups: dict[tuple[str, str], dict[str, list[dict]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for exposure in exposures:
        deployment_id = exposure["deployment_id"]
        if deployment_id in eligible_deployments:
            package = (exposure["ecosystem"], exposure["package"])
            groups[package][deployment_id].append(exposure)
    return groups


def _release_orders(groups, releases):
    return {
        package: _ReleaseOrder(package[0], releases.get(package, ()))
        for package in groups
    }


def _upgrade(deployment_id, package, version):
    ecosystem, name = package
    return {
        "deployment_id": deployment_id,
        "ecosystem": ecosystem,
        "package": name,
        "version": version,
    }


def _oldest_target(order, exposure, allowed_indexes):
    first_newer = order.first_newer(exposure["version"])
    for start, end in order.closing_spans(exposure):
        start = max(start, first_newer)
        if start >= end:
            continue
        if allowed_indexes is None:
            return start
        position = bisect_left(allowed_indexes, start)
        if position < len(allowed_indexes) and allowed_indexes[position] < end:
            return allowed_indexes[position]
    return None


def select_baseline_upgrades(*, day, slots, deployments, releases, exposures):
    """Select upgrades using the Stage 2 starting policy."""
    if slots == 0:
        return []

    groups = _eligible_groups(day, deployments, exposures)
    orders = _release_orders(groups, releases)
    ranked = sorted(
        (
            row
            for by_deployment in groups.values()
            for rows in by_deployment.values()
            for row in rows
        ),
        key=lambda row: (-row["weight"], row["deployment_id"], row["advisory_id"]),
    )
    upgrades = []
    upgraded = set()
    shared_targets: dict[tuple[str, str], list[int]] = defaultdict(list)
    for exposure in ranked:
        package = (exposure["ecosystem"], exposure["package"])
        deployment_id = exposure["deployment_id"]
        pair = (deployment_id, package)
        if pair in upgraded:
            continue

        shared = None if package[0] == "plain" else shared_targets[package]
        if slots == 0 and not shared:
            continue
        order = orders[package]
        target = _oldest_target(order, exposure, shared if slots == 0 else None)
        if target is None:
            continue

        if shared is None:
            slots -= 1
        else:
            position = bisect_left(shared, target)
            if position == len(shared) or shared[position] != target:
                shared.insert(position, target)
                slots -= 1
        upgraded.add(pair)
        upgrades.append(_upgrade(deployment_id, package, order.versions[target]))
    return upgrades


def _release_scores(order, exposures, weight_scale):
    release_count = len(order.versions)
    first_newer = order.first_newer(exposures[0]["version"])
    if first_newer == release_count:
        return []

    # Each closure contributes one in addition to its scaled weight, so a release
    # that closes only zero-weight exposures remains eligible. Counts fit below
    # weight_scale, including when scores from multiple deployments are added.
    changes = [0] * (release_count + 1)
    for exposure in exposures:
        score = exposure["weight"] * weight_scale + 1
        for start, end in order.closing_spans(exposure):
            if end <= first_newer:
                continue
            if start < first_newer:
                start = first_newer
            changes[start] += score
            changes[end] -= score
    return list(islice(accumulate(changes), release_count))


def _best_target(scores, weight_scale):
    best_score = max(scores, default=0)
    if best_score == 0:
        return None
    weight = best_score // weight_scale
    minimum = max(1, weight * weight_scale)
    index = next(index for index, score in enumerate(scores) if score >= minimum)
    return -weight, index


def _plain_slots(package, order, groups, weight_scale):
    slots = []
    for deployment_id, exposures in groups.items():
        target = _best_target(
            _release_scores(order, exposures, weight_scale), weight_scale
        )
        if target is not None:
            negative_weight, index = target
            slots.append((negative_weight, deployment_id, index))
    for negative_weight, deployment_id, index in sorted(slots):
        yield negative_weight, package, index, (deployment_id,)


def _shared_slots(package, order, groups, weight_scale):
    scores_by_deployment = {}
    totals = [0] * len(order.versions)
    for deployment_id, exposures in groups.items():
        scores = _release_scores(order, exposures, weight_scale)
        if any(scores):
            scores_by_deployment[deployment_id] = scores
            totals = list(map(add, totals, scores))

    while (target := _best_target(totals, weight_scale)) is not None:
        negative_weight, index = target
        selected = sorted(
            deployment_id
            for deployment_id, scores in scores_by_deployment.items()
            if scores[index]
        )
        yield negative_weight, package, index, selected
        for deployment_id in selected:
            totals = list(map(sub, totals, scores_by_deployment.pop(deployment_id)))


def select_weighted_upgrades(*, day, slots, deployments, releases, exposures):
    """Fill slots in order of the marginal exposure weight they close."""
    if slots == 0:
        return []

    groups = _eligible_groups(day, deployments, exposures)
    orders = _release_orders(groups, releases)
    weight_scale = 1 + sum(
        len(rows)
        for by_deployment in groups.values()
        for rows in by_deployment.values()
    )
    streams = []
    for package, order in sorted(orders.items()):
        package_slots = _plain_slots if package[0] == "plain" else _shared_slots
        streams.append(package_slots(package, order, groups[package], weight_scale))

    # After assigning deployments to a shared slot, the weight of other slots in
    # that package can only decrease. Merge the resulting ordered slot streams.
    ranked = merge(*streams, key=itemgetter(0))
    return [
        _upgrade(deployment_id, package, orders[package].versions[index])
        for _, package, index, selected in islice(ranked, slots)
        for deployment_id in selected
    ]


select_upgrades = select_weighted_upgrades
