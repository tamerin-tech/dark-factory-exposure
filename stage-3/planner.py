"""Pure patch selection for the Exposure service."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from heapq import merge
from itertools import accumulate, islice
from operator import add, itemgetter, sub

from dependencies import RequirementIndex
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
        self._closing_masks: dict[str, int] = {}

    def first_newer(self, version):
        return bisect_right(self.keys, version_key(self.ecosystem, version))

    def closing_spans(self, exposure):
        """Return half-open spans of release indexes outside this advisory."""
        advisory_id = exposure["advisory_id"]
        if advisory_id not in self._closing_spans:
            self._closing_spans[advisory_id] = self._find_closing_spans(exposure)
        return self._closing_spans[advisory_id]

    def closing_mask(self, exposure):
        advisory_id = exposure["advisory_id"]
        if advisory_id not in self._closing_masks:
            self._closing_masks[advisory_id] = sum(
                _range_mask(start, end) for start, end in self.closing_spans(exposure)
            )
        return self._closing_masks[advisory_id]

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


def _independent_baseline(*, day, slots, deployments, releases, exposures):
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


def _plain_slots(package, score_rows, weight_scale):
    slots = []
    for deployment_id, scores in score_rows:
        target = _best_target(scores, weight_scale)
        if target is not None:
            negative_weight, index = target
            slots.append((negative_weight, deployment_id, index))
    for negative_weight, deployment_id, index in sorted(slots):
        yield negative_weight, package, index, (deployment_id,)


def _shared_slots(package, release_count, score_rows, weight_scale):
    scores_by_deployment = {}
    totals = [0] * release_count
    for deployment_id, scores in score_rows:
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


def _weight_scale(groups):
    return 1 + sum(
        len(rows)
        for by_deployment in groups.values()
        for rows in by_deployment.values()
    )


def _ranked_slots(groups, orders, weight_scale, scores_for):
    streams = []
    for package in sorted(groups):
        rows = scores_for(package)
        if package[0] == "plain":
            streams.append(_plain_slots(package, rows, weight_scale))
        else:
            streams.append(
                _shared_slots(package, len(orders[package].keys), rows, weight_scale)
            )

    # Assigning deployments to a shared slot can only decrease another slot's score.
    return merge(*streams, key=itemgetter(0))


def _independent_weighted(*, day, slots, deployments, releases, exposures):
    if slots == 0:
        return []

    groups = _eligible_groups(day, deployments, exposures)
    orders = _release_orders(groups, releases)
    weight_scale = _weight_scale(groups)

    def scores_for(package):
        for deployment_id, exposures in groups[package].items():
            yield (
                deployment_id,
                _release_scores(orders[package], exposures, weight_scale),
            )

    ranked = _ranked_slots(groups, orders, weight_scale, scores_for)
    return [
        _upgrade(deployment_id, package, orders[package].versions[index])
        for _, package, index, selected in islice(ranked, slots)
        for deployment_id in selected
    ]


def _range_mask(start, end):
    return ((1 << end) - 1) ^ ((1 << start) - 1) if start < end else 0


def _positions(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def _requirement_bounds(order, start, incoming):
    end = len(order.keys)
    for rule in incoming:
        if rule.introduced is not None:
            start = max(start, bisect_left(order.keys, rule.introduced))
        if rule.fixed is not None:
            end = min(end, bisect_left(order.keys, rule.fixed))
    return start, end


def _dependency_components(neighbors, installed):
    # An absent package can make an outgoing requirement fail, but it cannot
    # couple the version choices of two installed packages.
    components: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {}
    for package in installed & neighbors.keys():
        if package in components:
            continue
        members = {package}
        pending = [package]
        while pending:
            unseen = (neighbors[pending.pop()] & installed) - members
            members.update(unseen)
            pending.extend(unseen)
        component = tuple(sorted(members))
        components.update((member, component) for member in component)
    return components


class _Deployment:
    def __init__(self, packages, orders, requirements, outgoing_packages):
        self.orders = orders
        self.requirements = requirements
        self.outgoing_packages = outgoing_packages
        self.versions = {
            package: version_key(package[0], text) for package, text in packages.items()
        }
        self.first_newer = {
            package: bisect_right(orders[package].keys, version)
            for package, version in self.versions.items()
            if package in orders
        }
        self.rules = {
            package: requirements.for_release(package, version)
            for package, version in self.versions.items()
        }
        self.upgraded: set[tuple[str, str]] = set()
        self._single_masks: dict[tuple[str, str], int] = {}

    def identity(self):
        return tuple(sorted(self.versions.items())), frozenset(self.upgraded)

    def apply(self, bundle):
        for package, index in bundle.items():
            version = self.orders[package].keys[index]
            self.versions[package] = version
            self.rules[package] = self.requirements.for_release(package, version)
            self.upgraded.add(package)
        self._single_masks.clear()

    def single_mask(self, package):
        if package not in self._single_masks:
            self._single_masks[package] = self._find_single_mask(package)
        return self._single_masks[package]

    def _find_single_mask(self, package):
        if package in self.upgraded or package not in self.first_newer:
            return 0
        order = self.orders[package]
        incoming = (
            rule
            for rules in self.rules.values()
            for rule in rules
            if rule.package == package
        )
        start, end = _requirement_bounds(order, self.first_newer[package], incoming)
        if package not in self.outgoing_packages:
            return _range_mask(start, end)
        return sum(
            1 << index
            for index in range(start, end)
            if all(
                rule.holds(self.versions.get(rule.package))
                for rule in self.requirements.for_release(package, order.keys[index])
            )
        )

    def complete(self, seed, index, slots, slot_cost, equivalent, limit, smallest):
        """Find a simultaneous completion with the seed's target fixed."""
        versions = self.versions.copy()
        rules = self.rules.copy()
        chosen: dict[tuple[str, str], int] = {}
        fixed = self.upgraded.copy()
        best = None

        def assign(package, target, remaining):
            old_version, old_rules = versions[package], rules[package]
            version = self.orders[package].keys[target]
            versions[package] = version
            rules[package] = self.requirements.for_release(package, version)
            chosen[package] = target
            fixed.add(package)
            stop = search(remaining - slot_cost(package, target))
            fixed.remove(package)
            del chosen[package]
            versions[package], rules[package] = old_version, old_rules
            return stop

        def search(remaining):
            nonlocal best
            allowance = limit if best is None else len(best) - 1
            if remaining < 0 or len(chosen) > allowance:
                return False
            forced = set()
            incoming: dict[tuple[str, str], list] = defaultdict(list)
            for source, requirements in rules.items():
                source_fixed = source in fixed
                for rule in requirements:
                    target = rule.package
                    if source_fixed:
                        incoming[target].append(rule)
                    target_fixed = target in fixed
                    if not (source_fixed or target_fixed) or rule.holds(
                        versions.get(target)
                    ):
                        continue
                    if source_fixed and (target_fixed or target not in versions):
                        return False
                    # A violation can only be repaired by changing its free endpoint.
                    forced.add(target if source_fixed else source)

            if not forced:
                best = chosen.copy()
                return not smallest
            if len(chosen) + len(forced) > allowance:
                return False

            choices = []
            minimum_cost = 0
            for package in sorted(forced):
                if package not in self.first_newer:
                    return False
                order = self.orders[package]
                start, end = _requirement_bounds(
                    order, self.first_newer[package], incoming[package]
                )
                options = []
                targets = _range_mask(start, end)
                while targets:
                    target = next(_positions(targets))
                    targets &= ~equivalent(package, target)
                    cost = slot_cost(package, target)
                    if cost > remaining:
                        continue
                    new_rules = self.requirements.for_release(
                        package, order.keys[target]
                    )
                    if all(
                        rule.holds(versions.get(rule.package))
                        for rule in new_rules
                        if rule.package in fixed or rule.package not in versions
                    ):
                        options.append((cost, target))
                if not options:
                    return False
                minimum_cost += min(cost for cost, _ in options)
                choices.append((len(options), package, options))
            if minimum_cost > remaining:
                return False

            _, package, options = min(choices)
            for _, target in sorted(options):
                if assign(package, target, remaining):
                    return True
            return False

        assign(seed, index, slots)
        return best


class _DependencyPlan:
    def __init__(
        self, day, slots, deployments, releases, exposures, release_requirements
    ):
        self.groups = _eligible_groups(day, deployments, exposures)
        self.orders = _release_orders(set(releases) | self.groups.keys(), releases)
        self.deployments = deployments
        self.requirements = RequirementIndex(release_requirements)
        self.outgoing = {key[:2] for key, rows in release_requirements.items() if rows}
        self.boundaries: dict[tuple[str, str], set[str]] = defaultdict(set)
        neighbors: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
        for key, rows in release_requirements.items():
            source = key[:2]
            for rule in rows:
                target = (key[0], rule["package"])
                neighbors[source].add(target)
                neighbors[target].add(source)
                bounds = self.boundaries[target]
                bounds.update(
                    value for value in rule["range"].values() if value is not None
                )
        self.neighbors = neighbors
        self.inventory_components: dict[frozenset, dict] = {}
        self.deployment_components: dict[str, dict] = {}
        self.equivalence: dict[tuple[str, str], list[int]] = {}
        self.states: dict[tuple[str, tuple[str, str]], _Deployment] = {}
        self.profiles: dict[tuple, int] = {}
        self.witnesses: dict[tuple[int, tuple[str, str], int], dict] = {}
        self.slots = slots
        self.upgraded: set[tuple[str, tuple[str, str]]] = set()
        self.shared: dict[tuple[str, str], int] = defaultdict(int)
        self.upgrades: list[dict] = []
        self.weight_scale = _weight_scale(self.groups)
        self.scores: dict[tuple[str, tuple[str, str]], list[int]] = {}
        self.closing_by_group: dict[tuple[str, tuple[str, str]], int] = {}

    def state(self, deployment_id, package):
        packages = self.deployments[deployment_id]["packages"]
        if deployment_id not in self.deployment_components:
            inventory = frozenset(packages)
            if inventory not in self.inventory_components:
                self.inventory_components[inventory] = _dependency_components(
                    self.neighbors, inventory
                )
            self.deployment_components[deployment_id] = self.inventory_components[
                inventory
            ]
        component = self.deployment_components[deployment_id][package]
        key = (deployment_id, component[0])
        if key not in self.states:
            installed = {
                member: packages[member] for member in component if member in packages
            }
            self.states[key] = _Deployment(
                installed,
                self.orders,
                self.requirements,
                self.outgoing,
            )
        return self.states[key]

    def slot_cost(self, package, index):
        return int(package[0] == "plain" or not (self.shared[package] & (1 << index)))

    def equivalent(self, package, target):
        """Same outgoing rules, membership in every incoming range, and slot cost."""
        if package not in self.equivalence:
            order = self.orders[package]
            boundaries = sorted(
                version_key(package[0], text) for text in self.boundaries[package]
            )
            signatures = [
                (
                    bisect_right(boundaries, key),
                    self.requirements.for_release(package, key),
                )
                for key in order.keys
            ]
            masks: dict[tuple, int] = defaultdict(int)
            for index, signature in enumerate(signatures):
                masks[signature] |= 1 << index
            self.equivalence[package] = [masks[signature] for signature in signatures]
        held = self.shared[package]
        mask = self.equivalence[package][target]
        return mask & (held if held & (1 << target) else ~held)

    def extend(self, deployment_id, bundle):
        dependency_moves = {
            package: index
            for package, index in bundle.items()
            if package in self.neighbors
        }
        if dependency_moves:
            self.state(deployment_id, next(iter(dependency_moves))).apply(
                dependency_moves
            )
        for package, index in sorted(bundle.items()):
            self.slots -= self.slot_cost(package, index)
            if package[0] != "plain":
                self.shared[package] |= 1 << index
            self.upgraded.add((deployment_id, package))
            self.upgrades.append(
                _upgrade(deployment_id, package, self.orders[package].versions[index])
            )

    def _single_mask(self, deployment_id, package):
        if (deployment_id, package) in self.upgraded:
            return 0
        if not self.slots and not self.shared[package]:
            return 0
        if package in self.neighbors:
            mask = self.state(deployment_id, package).single_mask(package)
        else:
            mask = _range_mask(0, len(self.orders[package].keys))
        return mask if self.slots else mask & self.shared[package]

    def _closers(self, exposure, package):
        order = self.orders[package]
        first_newer = order.first_newer(exposure["version"])
        return order.closing_mask(exposure) & ~((1 << first_newer) - 1)

    def ranked_exposures(self, collapse=False):
        def cases():
            for package, by_deployment in self.groups.items():
                if collapse and package not in self.neighbors:
                    continue
                order = self.orders[package]
                for rows in by_deployment.values():
                    if not collapse:
                        yield from rows
                        continue
                    strongest: dict[int, dict] = {}
                    for row in rows:
                        mask = order.closing_mask(row)
                        if not mask:
                            continue
                        previous = strongest.get(mask)
                        if (
                            previous is None
                            or row["weight"] > previous["weight"]
                            or (
                                row["weight"] == previous["weight"]
                                and row["advisory_id"] < previous["advisory_id"]
                            )
                        ):
                            strongest[mask] = row
                    yield from strongest.values()

        return sorted(
            cases(),
            key=lambda row: (-row["weight"], row["deployment_id"], row["advisory_id"]),
        )

    def _has_single_closure(self):
        for package, groups in self.groups.items():
            order = self.orders[package]
            for deployment_id, exposures in groups.items():
                possible = self._single_mask(deployment_id, package)
                if not possible:
                    continue
                key = (deployment_id, package)
                if key not in self.closing_by_group:
                    closing = 0
                    for exposure in exposures:
                        closing |= order.closing_mask(exposure)
                    first_newer = order.first_newer(exposures[0]["version"])
                    self.closing_by_group[key] = closing & ~((1 << first_newer) - 1)
                if possible & self.closing_by_group[key]:
                    return True
        return False

    def baseline_pass(self, ranked):
        # A walk with no possible singleton cannot change a deployment or unblock
        # a later row. Check the combined ranges before revisiting individual rows.
        if not self._has_single_closure():
            return False
        before = len(self.upgrades)
        for exposure in ranked:
            deployment_id = exposure["deployment_id"]
            package = (exposure["ecosystem"], exposure["package"])
            possible = self._single_mask(deployment_id, package)
            if possible and (closing := possible & self._closers(exposure, package)):
                self.extend(deployment_id, {package: next(_positions(closing))})
        return len(self.upgrades) != before

    def _single_scores(self, package):
        order = self.orders[package]
        for deployment_id, exposures in self.groups[package].items():
            possible = self._single_mask(deployment_id, package)
            if not possible:
                continue
            key = (deployment_id, package)
            if key not in self.scores:
                self.scores[key] = _release_scores(order, exposures, self.weight_scale)
            scores = self.scores[key]
            first_newer = order.first_newer(exposures[0]["version"])
            newer = _range_mask(first_newer, len(order.keys))
            if possible & newer != newer:
                scores = [
                    score if possible & (1 << index) else 0
                    for index, score in enumerate(scores)
                ]
            yield deployment_id, scores

    def weighted_pass(self):
        before = len(self.upgrades)
        ranked = _ranked_slots(
            self.groups, self.orders, self.weight_scale, self._single_scores
        )
        for _, package, index, selected in ranked:
            # An earlier upgrade in this walk can change another package's legality.
            for deployment_id in selected:
                if self._single_mask(deployment_id, package) & (1 << index):
                    self.extend(deployment_id, {package: index})
        return len(self.upgrades) != before

    def extend_with_bundle(self, ranked, smallest):
        before = len(self.upgrades)
        deployment_profiles: dict[_Deployment, int] = {}
        impossible: dict[tuple[int, tuple[str, str]], int] = defaultdict(int)
        for exposure in ranked:
            deployment_id = exposure["deployment_id"]
            package = (exposure["ecosystem"], exposure["package"])
            if (
                package not in self.neighbors
                or (deployment_id, package) in self.upgraded
            ):
                continue
            if not self.slots and not self.shared[package]:
                continue
            possible = self._closers(exposure, package)
            if not self.slots:
                possible &= self.shared[package]
            if not possible:
                continue
            state = self.state(deployment_id, package)
            if state not in deployment_profiles:
                profile = state.identity()
                deployment_profiles[state] = self.profiles.setdefault(
                    profile, len(self.profiles)
                )
            key = (deployment_profiles[state], package)
            best = None
            possible &= ~impossible[key]
            while possible:
                target = next(_positions(possible))
                alternatives = self.equivalent(package, target)
                possible &= ~alternatives
                limit = len(state.versions) if best is None else len(best) - 1
                witness_key = (*key, target)
                witness = self.witnesses.get(witness_key)
                if (
                    witness is not None
                    and len(witness) <= limit
                    and sum(self.slot_cost(p, index) for p, index in witness.items())
                    <= self.slots
                ):
                    bundle = witness
                else:
                    bundle = state.complete(
                        package,
                        target,
                        self.slots,
                        self.slot_cost,
                        self.equivalent,
                        limit,
                        smallest,
                    )
                    # Smaller sets cost at most this many slots, so the minimum size
                    # remains valid even if previously selected targets can be reused.
                    if bundle is not None and (
                        not smallest or self.slots >= len(bundle) - 1
                    ):
                        self.witnesses[witness_key] = bundle
                if bundle is not None:
                    best = bundle
                    if smallest and self.slots >= len(best) - 1:
                        # A smaller set fits even if none of its targets are shared,
                        # so another target with the same rules cannot improve it.
                        possible &= ~self.equivalence[package][target]
                    # The preceding singleton walk found no feasible upgrade.
                    if not smallest or len(best) <= 2:
                        break
                elif best is None:
                    impossible[key] |= alternatives
            if best is not None:
                new_shared_slot = any(
                    p[0] != "plain" and self.slot_cost(p, index)
                    for p, index in best.items()
                )
                self.extend(deployment_id, best)
                if smallest:
                    return True
                # A later walk retries earlier rows after a change to either
                # dependency state or the set of shared targets.
                deployment_profiles.pop(state, None)
                if new_shared_slot:
                    impossible.clear()
        return len(self.upgrades) != before


def select_baseline_upgrades(
    *, day, slots, deployments, releases, exposures, release_requirements
):
    """Walk the starting policy and add a smallest feasible bundle when needed."""
    if slots == 0:
        return []
    if not any(release_requirements.values()):
        return _independent_baseline(
            day=day,
            slots=slots,
            deployments=deployments,
            releases=releases,
            exposures=exposures,
        )
    plan = _DependencyPlan(
        day, slots, deployments, releases, exposures, release_requirements
    )
    ranked = plan.ranked_exposures()
    while plan.baseline_pass(ranked) or plan.extend_with_bundle(ranked, smallest=True):
        pass
    return plan.upgrades


def select_weighted_upgrades(
    *, day, slots, deployments, releases, exposures, release_requirements
):
    """Prioritize marginal weight closed by safe slots, then feasible bundles."""
    if slots == 0:
        return []
    if not any(release_requirements.values()):
        return _independent_weighted(
            day=day,
            slots=slots,
            deployments=deployments,
            releases=releases,
            exposures=exposures,
        )
    plan = _DependencyPlan(
        day, slots, deployments, releases, exposures, release_requirements
    )
    ranked = None
    while True:
        if plan.weighted_pass():
            continue
        if ranked is None:
            # Within a deployment/package, equal closing targets need one search.
            ranked = plan.ranked_exposures(collapse=True)
        if not plan.extend_with_bundle(ranked, smallest=False):
            break
    return plan.upgrades


select_upgrades = select_weighted_upgrades
