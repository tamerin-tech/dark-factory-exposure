"""Select legal upgrades from one consistent service snapshot."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from itertools import accumulate

from dependency_solver import Deployment, ReleaseCatalog, available_on
from versioning import version_key


_WORK_BUDGET = 400_000
_GREEDY_BUDGET = 240_000
_LOOKAHEAD_BUDGET = 160_000
_ROLLOUT_BUDGET = 150_000
_DEPENDENCY_PROPOSAL_BUDGET = 160_000
_ALTERNATE_TARGETS = 4
_WEEK = 7
_PairKey = tuple[str, str, str]
_Package = tuple[str, str]
_Group = tuple[str, str, int, str]


@dataclass(frozen=True, slots=True)
class _Advisory:
    severity: int
    daily_weight: int
    bit: int
    starts: tuple[int, ...]
    ends: tuple[int, ...]
    published: int

    def first_clear(self, first: int) -> int:
        interval = bisect_right(self.starts, first) - 1
        if interval >= 0 and first < self.ends[interval]:
            return self.ends[interval]
        return first


@dataclass(frozen=True, slots=True)
class _Incidence:
    scale: int
    early_flags: int
    late_flags: int
    boundary: int = 0

    def risk_scale(self, age, delay):
        midpoint = age + (delay - 1) // 2
        observed = self.early_flags if midpoint < self.boundary else self.late_flags
        return self.scale + 9 * min(self.scale, observed * (delay - 1))


@dataclass(frozen=True, slots=True)
class _Catalog:
    keys: tuple[tuple, ...]
    versions: tuple[str, ...]
    advisories: dict[str, _Advisory]
    covered: list[int]
    always_covered: list[int]
    events: int
    newest_clear: int | None


@dataclass(slots=True)
class _Pair:
    criticality: int
    catalog: _Catalog
    first: int
    exposures: dict[str, int]
    open_mask: int = 0
    next_window: int = 1
    available: int = 1
    accepted_mask: int = 0


@dataclass(frozen=True, slots=True)
class _Choice:
    pair: _PairKey
    target: int
    benefit: int = 0
    advisory_id: str = ""

    def group(self) -> _Group:
        deployment, ecosystem, package = self.pair
        return (
            ecosystem,
            package,
            self.target,
            deployment if ecosystem == "plain" else "",
        )


def _package(row: dict) -> _Package:
    return row.get("ecosystem", "plain"), row["package"]


def _coverage(keys, ranges, ecosystem):
    intervals = []
    for row in ranges:
        introduced, fixed = row["introduced"], row["fixed"]
        start = (
            0
            if introduced is None
            else bisect_left(keys, version_key(ecosystem, introduced))
        )
        end = (
            len(keys)
            if fixed is None
            else bisect_left(keys, version_key(ecosystem, fixed))
        )
        if start < end:
            intervals.append((start, end))
    merged: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return tuple(start for start, _ in merged), tuple(end for _, end in merged)


def _flag_observation(row, day):
    effective = row["exploited_day"]
    observed = row.get("exploited_observed_day")
    if observed is None:
        observed = effective
    return observed if effective is not None and observed <= day else None


def _catalog(day, ecosystem, releases, advisories):
    keys, versions = zip(
        *sorted((version_key(ecosystem, text), text) for text in releases)
    )
    toggles = [0] * (len(versions) + 1)
    entries = {}
    events = 0
    for index, row in enumerate(advisories):
        starts, ends = _coverage(keys, row["ranges"], ecosystem)
        severity, exploited_day = row["severity"], row["exploited_day"]
        flagged = _flag_observation(row, day) is not None
        weight = severity * (10 if flagged and exploited_day <= day else 1)
        bit = 1 << index
        entries[row["advisory_id"]] = _Advisory(
            severity, weight, bit, starts, ends, row["published_day"]
        )
        for start, end in zip(starts, ends):
            toggles[start] ^= bit
            toggles[end] ^= bit
        events += 2 * len(starts)
    covered = []
    active = 0
    for toggle in toggles[:-1]:
        active ^= toggle
        covered.append(active)
    newest_clear = next(
        (index for index in range(len(covered) - 1, -1, -1) if not covered[index]),
        None,
    )
    return _Catalog(
        keys,
        versions,
        entries,
        covered,
        _suffix_intersection(covered),
        events,
        newest_clear,
    )


def _suffix_intersection(masks: list[int]) -> list[int]:
    suffix = masks.copy()
    for index in range(len(suffix) - 2, -1, -1):
        suffix[index] &= suffix[index + 1]
    return suffix


def _next_window(day, windows, freezes):
    next_day = day + min((window - day) % _WEEK or _WEEK for window in windows)
    for start, until in sorted(freezes):
        if next_day < start:
            break
        if next_day <= until:
            next_day = (
                until + 1 + min((window - until - 1) % _WEEK for window in windows)
            )
    return next_day - day


def _availability(day, deployment, freezes, forecast):
    windows = deployment["windows"]
    mask = 0
    for offset in range(_WEEK + 1 if forecast else 1):
        date = day + offset
        if date % _WEEK in windows and not any(
            start <= date <= end for start, end in freezes
        ):
            mask |= 1 << offset
    return mask


def _pairs(
    day,
    deployments,
    releases,
    advisories,
    exposures,
    freezes,
    forecast,
    include_support=False,
):
    freeze_dates: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for row in freezes:
        if row["until"] >= day and row["from"] <= day + _WEEK:
            freeze_dates[row["deployment_id"]].append((row["from"], row["until"]))
    eligible = []
    for row in deployments:
        name = row["deployment_id"]
        dates = freeze_dates[name]
        available = _availability(day, row, dates, forecast)
        if not available:
            continue
        wait = _next_window(day, row["windows"], dates) if forecast else 1
        eligible.append((row, available, wait))
    packages = {_package(item) for row, _, _ in eligible for item in row["packages"]}
    release_rows: dict[_Package, list[str]] = defaultdict(list)
    advisory_rows: dict[_Package, list[dict]] = defaultdict(list)
    for row in releases:
        package = _package(row)
        if package in packages and available_on(row, day):
            release_rows[package].append(row["version"])
    for row in advisories:
        package = _package(row)
        if package in packages:
            advisory_rows[package].append(row)
    catalogs = {
        package: _catalog(day, package[0], versions, advisory_rows[package])
        for package, versions in release_rows.items()
        if forecast or include_support or package in advisory_rows
    }
    pairs: dict[_PairKey, _Pair] = {}
    installations: dict[_Package, dict[str, _Pair]] = defaultdict(dict)
    for deployment, available, wait in eligible:
        deployment_id = deployment["deployment_id"]
        for item in deployment["packages"]:
            package = _package(item)
            catalog = catalogs.get(package)
            if catalog is None:
                continue
            first = bisect_right(catalog.keys, version_key(package[0], item["version"]))
            if first < len(catalog.versions):
                installed_pair = _Pair(
                    deployment["criticality"],
                    catalog,
                    first,
                    {},
                    next_window=wait,
                    available=available,
                )
                pairs[deployment_id, *package] = installed_pair
                installations[package][deployment_id] = installed_pair
    # Each advisory ID identifies its package throughout an accepted snapshot.
    exposure_packages = {
        advisory_id: (installations[package], advisory.bit)
        for package, catalog in catalogs.items()
        if package in installations
        for advisory_id, advisory in catalog.advisories.items()
    }
    for row in exposures:
        advisory_id = row["advisory_id"]
        if (location := exposure_packages.get(advisory_id)) is None:
            continue
        targets, bit = location
        if (pair := targets.get(row["deployment_id"])) is None:
            continue
        until = row.get("accepted_until")
        if until is not None and day <= until:
            pair.accepted_mask |= bit
        else:
            pair.exposures[advisory_id] = row["fix_by"]
            pair.open_mask |= bit
    repairable = {
        key: pair
        for key, pair in pairs.items()
        if pair.open_mask & ~pair.catalog.always_covered[pair.first]
    }
    current = {key: pair for key, pair in repairable.items() if pair.available & 1}
    inventory = {key: pair for key, pair in pairs.items() if pair.available & 1}
    return current, inventory, repairable


def _baseline_rank(pick: _Choice):
    return -pick.benefit, pick.pair[0], pick.advisory_id


def _best_exposure(day, pair, never_closes):
    best_id, best_weight = "", -1
    for advisory_id, fix_by in pair.exposures.items():
        advisory = pair.catalog.advisories[advisory_id]
        if never_closes & advisory.bit:
            continue
        weight = advisory.daily_weight * (5 if day > fix_by else 1)
        if weight > best_weight or (weight == best_weight and advisory_id < best_id):
            best_id, best_weight = advisory_id, weight
    return best_id, best_weight * pair.criticality


def _baseline(day, slots, pairs, initial=(), reuse_at_capacity=True):
    """Walk the specified ranks, changing the target search once all slots are paid."""
    choices = {pick.pair: pick for pick in initial}
    paid = {pick.group() for pick in choices.values()}
    if len(paid) < slots:
        ranked = []
        for key, pair in pairs.items():
            if key in choices:
                continue
            catalog = pair.catalog
            advisory_id, weight = _best_exposure(
                day, pair, catalog.always_covered[pair.first]
            )
            if advisory_id:
                target = catalog.advisories[advisory_id].first_clear(pair.first)
                ranked.append(_Choice(key, target, weight, advisory_id))
        for pick in sorted(ranked, key=_baseline_rank):
            choices[pick.pair] = pick
            paid.add(pick.group())
            if len(paid) == slots:
                break
    if not reuse_at_capacity or len(paid) < slots:
        return list(choices.values())

    # At capacity only previously paid groups can accept other deployments.
    paid_by_package: dict[_Package, list[int]] = defaultdict(list)
    for ecosystem, package, index, deployment in paid:
        if not deployment:
            paid_by_package[ecosystem, package].append(index)
    for indices in paid_by_package.values():
        indices.sort()
    suffix_by_package: dict[_Package, list[int]] = {}
    additional = []
    for key, pair in pairs.items():
        package = key[1], key[2]
        if key in choices or package not in paid_by_package:
            continue
        targets = paid_by_package[package]
        start = bisect_left(targets, pair.first)
        if start == len(targets):
            continue
        covered = pair.catalog.covered
        if package not in suffix_by_package:
            suffix_by_package[package] = _suffix_intersection(
                [covered[target] for target in targets]
            )
        never_closes = suffix_by_package[package][start]
        if not (pair.open_mask & ~never_closes):
            continue
        advisory_id, weight = _best_exposure(day, pair, never_closes)
        bit = pair.catalog.advisories[advisory_id].bit
        target = next(index for index in targets[start:] if not covered[index] & bit)
        additional.append(_Choice(key, target, weight, advisory_id))
    return list(choices.values()) + sorted(additional, key=_baseline_rank)


def _fix_by(day, severity):
    if severity >= 90:
        return day + 7
    if severity >= 70:
        return day + 30
    if severity >= 40:
        return day + 90
    return day + 180


def _projected_loss(day, daily_weight, fix_by, duration, delay, *, price_delay=False):
    horizon = delay if price_delay else max(duration, delay)
    late = max(0, day + horizon - max(day, fix_by + 1))
    total = daily_weight * (horizon + 4 * late)
    if price_delay:
        return total
    # Put each deployment's forecast on the same scale before grouping.
    projected = total * duration // horizon
    today = daily_weight * (5 if day > fix_by else 1)
    return projected + today * duration if duration > 1 else projected


def _options(day, key, pair, duration, delay, incidence, *, price_delay=False):
    catalog = pair.catalog
    events = [0] * (len(catalog.versions) + 1)
    current_risk = 0
    for advisory_id, advisory in catalog.advisories.items():
        if pair.accepted_mask & advisory.bit:
            continue
        fix_by = pair.exposures.get(advisory_id)
        due = _fix_by(day, advisory.severity) if fix_by is None else fix_by
        loss = _projected_loss(
            day, advisory.daily_weight, due, duration, delay, price_delay=price_delay
        )
        if incidence is not None:
            scale = incidence.scale
            if advisory.daily_weight == advisory.severity:
                scale = incidence.risk_scale(day - advisory.published, delay)
            loss *= scale
        if fix_by is not None:
            current_risk += loss
        for start, end in zip(advisory.starts, advisory.ends):
            events[start] += loss
            events[end] -= loss
    risk = sum(events[: pair.first])
    for target in range(pair.first, len(catalog.versions)):
        risk += events[target]
        if pair.open_mask & ~catalog.covered[target]:
            yield _Choice(key, target, pair.criticality * (current_risk - risk))


def _group_order(group: _Group):
    ecosystem, package, target, deployment = group
    return ecosystem, package, -target, deployment


def _ranked_groups(groups):
    return sorted(
        groups,
        key=lambda group: (
            -sum(pick.benefit for pick in groups[group]),
            _group_order(group),
        ),
    )


def _select_groups(slots, groups):
    selected: dict[_PairKey, _Choice] = {}
    used = 0
    visits = 0
    for group in _ranked_groups(groups):
        picks = groups[group]
        visits += len(picks)
        if visits > _GREEDY_BUDGET:
            break
        improved = False
        for pick in picks:
            current = selected.get(pick.pair)
            if current is None or pick.benefit > current.benefit:
                selected[pick.pair] = pick
                improved = True
        if improved:
            used += 1
            if used == slots:
                break
    return list(selected.values())


def _work_for(pairs):
    return sum(
        len(pair.catalog.versions)
        - pair.first
        + len(pair.catalog.advisories)
        + pair.catalog.events
        for pair in pairs.values()
    )


def _candidate_groups(
    day, pairs, duration, forecasts=None, incidence=None, relation=None
):
    groups: dict[_Group, list[_Choice]] = defaultdict(list)
    price_delay = forecasts is not None
    for key, pair in pairs.items():
        delay = 1
        if price_delay:
            scheduled = forecasts.get(key, _WEEK) if forecasts else 1
            delay = max(pair.next_window, scheduled)
        options = (
            pick
            for pick in _options(
                day, key, pair, duration, delay, incidence, price_delay=price_delay
            )
            if pick.benefit > 0
        )
        if relation is not None and key[1:] in relation.catalog.related:
            installation = relation.installation(key[0])
            alone = installation.single_targets({}, key[1:], pair.first)
            legal_targets = alone if isinstance(alone, range) else set(alone)
            # A target that is incompatible on its own needs at least one
            # more group on this deployment before its benefit can be realized.
            options = (
                _Choice(option.pair, option.target, (option.benefit + 1) // 2)
                if option.target not in legal_targets
                else option
                for option in options
            )
        if key[1] == "plain":
            pick = max(
                options,
                key=lambda candidate: (candidate.benefit, candidate.target),
                default=None,
            )
            if pick is not None:
                groups[pick.group()].append(pick)
        else:
            for pick in options:
                groups[pick.group()].append(pick)
    return groups


def _schedule_future(slots, future, groups, selected=()):
    scheduled = set(selected)
    departures: dict[_PairKey, tuple[int, _Choice]] = {}
    for offset in range(1, _WEEK + 1):
        active = {}
        for group, picks in groups.items():
            available = [
                pick
                for pick in picks
                if pick.pair not in scheduled
                and future[pick.pair].available & (1 << offset)
            ]
            if available:
                active[group] = available
        for pick in _select_groups(slots, active):
            scheduled.add(pick.pair)
            departures[pick.pair] = offset, pick
    return departures


def _repack_groups(groups, paid):
    selected: dict[_PairKey, _Choice] = {}
    for group in sorted(paid, key=_group_order):
        for pick in groups[group]:
            current = selected.get(pick.pair)
            if current is None or pick.benefit > current.benefit:
                selected[pick.pair] = pick
    return selected


def _marginal(picks, selected):
    gain = 0
    for pick in picks:
        current = selected.get(pick.pair)
        gain += max(0, pick.benefit - (current.benefit if current else 0))
    return gain


def _rollout_swap(slots, future, future_groups, groups, choices):
    """Price a current group swap against the resulting one-week schedule."""
    paid = {pick.group() for pick in choices}
    if len(paid) != slots:
        return choices
    schedule_work = max(
        1, sum(len(picks) + 1 for picks in future_groups.values()) * _WEEK
    )
    trial_limit = _ROLLOUT_BUDGET // schedule_work - 1
    if trial_limit <= 0:
        return choices

    # Use one loss scale for all dates rather than comparing current
    # urgency-weighted choices to the forecast's unweighted choices.
    gains = {
        (pick.pair, pick.target): pick.benefit
        for picks in future_groups.values()
        for pick in picks
    }

    def weekly_gain(today):
        today_gain = sum(
            (_WEEK + 1) * gains.get((pick.pair, pick.target), 0)
            for pick in today.values()
        )
        departure_gain = sum(
            (_WEEK + 1 - offset) * pick.benefit
            for offset, pick in _schedule_future(
                slots, future, future_groups, today
            ).values()
        )
        return today_gain + departure_gain

    selected = {pick.pair: pick for pick in choices}
    merit: dict[_Group, int] = defaultdict(int)
    for pick in choices:
        merit[pick.group()] += pick.benefit
    removals = sorted(paid, key=lambda group: (merit[group], _group_order(group)))[:2]
    additions = sorted(
        groups.keys() - paid,
        key=lambda group: (-_marginal(groups[group], selected), _group_order(group)),
    )[:4]
    best, score = selected, weekly_gain(selected)
    swaps = [(remove, add) for add in additions for remove in removals]
    for remove, add in swaps[:trial_limit]:
        trial = _repack_groups(groups, (paid - {remove}) | {add})
        value = weekly_gain(trial)
        if value > score:
            best, score = trial, value
    return list(best.values())


def _recent_exploits(day, advisories):
    observed_day = day - 1
    start = observed_day - 2 * _WEEK
    risk_days = flags = 0
    for row in advisories:
        flagged = _flag_observation(row, observed_day)
        end = min(observed_day, flagged) if flagged is not None else observed_day
        risk_days += max(0, end - max(start, row["published_day"]))
        flags += flagged is not None and start < flagged <= observed_day
    return _Incidence(2 * risk_days, 0, flags) if risk_days and flags else None


def _observed_exploits(day, advisories):
    observed = []
    flagged_ages = []
    for row in advisories:
        exploited = _flag_observation(row, day)
        last_day = day if exploited is None else exploited
        days = max(1, last_day - row["published_day"])
        observed.append(days)
        if exploited is not None:
            flagged_ages.append(days)
    if not flagged_ages:
        return None

    # Estimate flags per advisory-day within age bands, using exposed time
    # from flagged and unflagged advisories as the denominator.
    boundary = sorted(flagged_ages)[len(flagged_ages) // 2]
    early_days = sum(min(days, boundary - 1) for days in observed)
    late_days = sum(max(0, days - boundary + 1) for days in observed)
    if not early_days or not late_days:
        return _Incidence(2 * sum(observed), 0, len(flagged_ages))
    early_flags = sum(age < boundary for age in flagged_ages)
    late_flags = len(flagged_ages) - early_flags
    return _Incidence(
        2 * early_days * late_days,
        early_flags * late_days,
        late_flags * early_days,
        boundary,
    )


def _optimized_choices(day, slots, pairs, future, advisories, relation=None):
    if _work_for(pairs) > _WORK_BUDGET:
        return None
    package_stock = {key[1:] for key in pairs if key[1] != "plain"}
    demand = len(package_stock) + sum(key[1] == "plain" for key in pairs)
    duration = max(1, (demand - 1) // slots + 1)
    forecast_work = _work_for(future) * _WEEK
    future_groups = {}
    if forecast_work <= _LOOKAHEAD_BUDGET:
        future_groups = _candidate_groups(day, future, duration, relation=relation)
    forecasts = {
        key: offset
        for key, (offset, _) in _schedule_future(slots, future, future_groups).items()
    }
    incidence = _recent_exploits(day, advisories) or _observed_exploits(day, advisories)
    groups = _candidate_groups(day, pairs, duration, forecasts, incidence, relation)
    choices = _select_groups(slots, groups)
    if future_groups and forecast_work <= _ROLLOUT_BUDGET:
        choices = _rollout_swap(slots, future, future_groups, groups, choices)
    if len({pick.group() for pick in choices}) < slots and len(choices) < len(pairs):
        choices = _baseline(day, slots, pairs, choices, reuse_at_capacity=False)
    return choices


def _add_safe_members(choices, inventory):
    paid: dict[_Package, list[int]] = defaultdict(list)
    selected = {pick.pair for pick in choices}
    for ecosystem, package, target, deployment in {pick.group() for pick in choices}:
        if not deployment:
            paid[ecosystem, package].append(target)
    for key, pair in inventory.items():
        package = key[1], key[2]
        if key in selected or package not in paid:
            continue
        target = max(
            (
                index
                for index in paid[package]
                if index >= pair.first
                and not pair.catalog.covered[index]
                & ~(pair.open_mask | pair.accepted_mask)
            ),
            default=None,
        )
        if target is not None:
            choices.append(_Choice(key, target))


def _add_spare_groups(choices, inventory, pairs, slots):
    selected = {pick.pair for pick in choices}
    paid = {pick.group() for pick in choices}
    spare = slots - len(paid)
    if not spare or pairs.keys() - selected:
        return
    groups: dict[_Group, list[_Choice]] = defaultdict(list)
    for key, pair in inventory.items():
        target = pair.catalog.newest_clear
        if key in selected or pair.open_mask or target is None or target < pair.first:
            continue
        # Spare capacity is more valuable before a long maintenance gap.
        benefit = pair.criticality * min(_WEEK, pair.next_window)
        pick = _Choice(key, target, benefit)
        if pick.group() not in paid:
            groups[pick.group()].append(pick)
    for group in _ranked_groups(groups)[:spare]:
        choices.extend(groups[group])


def _valid(choices, pairs, slots, inventory, *, check_fill=True):
    selected = {pick.pair for pick in choices}
    if len(selected) != len(choices):
        return False
    ordinary = 0
    shared: set[tuple[str, str, tuple]] = set()
    for pick in choices:
        pair = inventory.get(pick.pair)
        if pair is None or not pair.first <= pick.target < len(pair.catalog.versions):
            return False
        _, ecosystem, package = pick.pair
        if ecosystem == "plain":
            ordinary += 1
        else:
            shared.add((ecosystem, package, pair.catalog.keys[pick.target]))
    cost = ordinary + len(shared)
    return cost <= slots and (
        not check_fill or cost == slots or not pairs.keys() - selected
    )


class _DeploymentPlans:
    def __init__(self, slots, deployments, catalog):
        self.slots = slots
        self.catalog = catalog
        self.packages = {row["deployment_id"]: row["packages"] for row in deployments}
        self.installations: dict[str, Deployment] = {}
        self.planned: dict[str, dict[_Package, int]] = defaultdict(dict)
        self.paid: set[_Group] = set()
        self.paid_packages: set[_Package] = set()
        self.shared_targets: dict[_Package, tuple[int, ...]] | None = None
        self.completions: dict[tuple, dict[_Package, int] | None] = {}
        self.choices: list[_Choice] = []
        self.proposal_work = _DEPENDENCY_PROPOSAL_BUDGET

    def installation(self, deployment: str) -> Deployment:
        if deployment not in self.installations:
            self.installations[deployment] = self.catalog.deployment(
                self.packages[deployment]
            )
        return self.installations[deployment]

    def choice(self, key: _PairKey) -> int | None:
        return self.planned[key[0]].get(key[1:])

    def add(self, pick: _Choice) -> None:
        self.choices.append(pick)
        self.planned[pick.pair[0]][pick.pair[1:]] = pick.target
        self.paid.add(pick.group())
        if pick.pair[1] != "plain":
            self.paid_packages.add(pick.pair[1:])

    def covered_targets(self, key: _PairKey) -> tuple[int, ...] | None:
        if len(self.paid) < self.slots:
            return None
        if self.shared_targets is None:
            grouped: dict[_Package, list[int]] = defaultdict(list)
            for ecosystem, package, target, deployment in self.paid:
                if not deployment:
                    grouped[ecosystem, package].append(target)
            self.shared_targets = {
                package: tuple(sorted(targets)) for package, targets in grouped.items()
            }
        return self.shared_targets.get(key[1:], ())

    def single_targets(self, key: _PairKey, first: int):
        covered = self.covered_targets(key)
        if covered == ():
            return ()
        deployment = key[0]
        eligible = self.installation(deployment).single_targets(
            self.planned[deployment], key[1:], first
        )
        if covered is None:
            return eligible
        if isinstance(eligible, range):
            return tuple(target for target in covered if target in eligible)
        return tuple(
            target
            for target in covered
            if (index := bisect_left(eligible, target)) < len(eligible)
            and eligible[index] == target
        )

    def complete(
        self,
        key: _PairKey,
        targets,
        *,
        cheapest=False,
        target_loss: Callable[[_Package, int], int] | None = None,
    ) -> dict[_Package, int] | None:
        if self.choice(key) is not None:
            return None
        deployment = key[0]
        package = key[1:]
        remaining = self.slots - len(self.paid)

        def price(option: _Package, target: int) -> int:
            ecosystem, name = option
            scope = deployment if ecosystem == "plain" else ""
            return int((ecosystem, name, target, scope) not in self.paid)

        if package not in self.catalog.related:
            target = next(
                (target for target in targets if price(package, target) <= remaining),
                None,
            )
            return None if target is None else {package: target}
        installation = self.installation(deployment)
        current = self.planned[deployment]
        eligible = tuple(targets)
        if not eligible:
            return None

        def visit() -> bool:
            self.proposal_work -= max(1, len(installation.installed))
            return self.proposal_work >= 0

        # Paid groups only grow. A given remaining budget has one pricing
        # state throughout a walk, shared by equivalent deployments.
        identity = (
            installation,
            package,
            eligible,
            remaining,
            cheapest,
            deployment if target_loss is not None else None,
            tuple(
                sorted(
                    (name, target)
                    for name, target in current.items()
                    if name in installation.installed
                )
            ),
        )
        if identity not in self.completions:
            self.completions[identity] = installation.complete(
                current,
                package,
                eligible,
                price,
                remaining,
                cheapest=cheapest,
                minimum_cost=lambda name: int(name not in self.paid_packages),
                visit=visit if cheapest else None,
                target_loss=target_loss,
            )
        return self.completions[identity]

    def legal(self) -> bool:
        return all(
            self.installation(deployment).legal(choices)
            for deployment, choices in self.planned.items()
        )


def _closing_targets(pair, advisory_id, eligible=None):
    advisory = pair.catalog.advisories[advisory_id]
    if eligible is None:
        eligible = range(pair.first, len(pair.catalog.versions))
    index = bisect_left(eligible, pair.first)
    while index < len(eligible):
        target = eligible[index]
        clear = advisory.first_clear(target)
        if clear != target:
            index = bisect_left(eligible, clear, index + 1)
            continue
        yield target
        index += 1


def _ranked_exposures(day, pairs):
    ranked = {}
    shared: dict[
        tuple[int, int, int, int], tuple[dict[str, int], list[tuple[int, str]]]
    ] = {}
    for key, pair in pairs.items():
        identity = id(pair.catalog), pair.first, pair.criticality, pair.open_mask
        saved = shared.get(identity)
        if saved is not None and saved[0] == pair.exposures:
            ranked[key] = saved[1]
            continue
        never_closes = pair.catalog.always_covered[pair.first]
        ranks = []
        for advisory_id, fix_by in pair.exposures.items():
            advisory = pair.catalog.advisories[advisory_id]
            if not never_closes & advisory.bit:
                weight = advisory.daily_weight * (5 if day > fix_by else 1)
                ranks.append((-weight * pair.criticality, advisory_id))
        if ranks:
            ranks.sort()
            ranked[key] = ranks
            shared.setdefault(identity, (pair.exposures, ranks))
    return ranked


def _exposure_rank(deployment, pair_rank):
    return pair_rank[0], deployment, pair_rank[1]


def _single_pass(ranked, pairs, by_deployment, plan, active):
    """Merge each pair's first successful exposure in the current walk."""
    revision: dict[_PairKey, int] = defaultdict(int)
    pending: list[tuple[tuple[int, str, str], _PairKey, int, int]] = []

    def schedule(key, after=None):
        revision[key] += 1
        if plan.choice(key) is not None:
            return
        pair = pairs[key]
        targets = plan.single_targets(key, pair.first)
        if not targets:
            return
        ranks = ranked[key]
        start = (
            0
            if after is None
            else bisect_right(
                ranks, after, key=lambda rank: _exposure_rank(key[0], rank)
            )
        )
        for index in range(start, len(ranks)):
            pair_rank = ranks[index]
            target = next(_closing_targets(pair, pair_rank[1], targets), None)
            if target is not None:
                rank = _exposure_rank(key[0], pair_rank)
                heappush(pending, (rank, key, revision[key], target))
                return

    for key in active:
        schedule(key)
    changed = False
    while pending:
        rank, key, generation, target = heappop(pending)
        if generation != revision[key]:
            continue
        was_full = len(plan.paid) == plan.slots
        plan.add(_Choice(key, target))
        changed = True
        if not was_full and len(plan.paid) == plan.slots:
            # At capacity the only candidates left are already paid targets.
            pending.clear()
            for other in active:
                schedule(other, rank)
        elif key[1:] in plan.catalog.related:
            for other in by_deployment[key[0]]:
                if other != key:
                    schedule(other, rank)
    return changed


def _bundles(ranked, pairs, by_deployment, plan):
    """Retain failed root targets until their deployment's plan changes."""
    revisions: dict[str, int] = defaultdict(int)
    pending = [
        (_exposure_rank(key[0], ranks[0]), key, 0, 0)
        for key, ranks in ranked.items()
        if plan.choice(key) is None and plan.covered_targets(key) != ()
    ]
    heapify(pending)
    untested: dict[_PairKey, tuple[int, ...]] = {}
    while pending:
        rank, key, index, generation = heappop(pending)
        deployment = key[0]
        if generation != revisions[deployment] or plan.choice(key) is not None:
            continue
        pair = pairs[key]
        paid = plan.covered_targets(key)
        available: range | tuple[int, ...] | None = untested.get(key)
        if available is None:
            available = paid
        elif paid is not None:
            paid_set = set(paid)
            available = tuple(target for target in available if target in paid_set)
        targets = tuple(_closing_targets(pair, rank[2], available))
        if targets:
            bundle = plan.complete(key, targets)
            if bundle is not None:
                yield deployment, bundle
                revisions[deployment] += 1
                generation = revisions[deployment]
                for other in by_deployment[deployment]:
                    untested.pop(other, None)
                    if plan.choice(other) is None and plan.covered_targets(other) != ():
                        next_rank = _exposure_rank(deployment, ranked[other][0])
                        heappush(pending, (next_rank, other, 0, generation))
                continue

            # This deployment's state is fixed until it receives an upgrade.
            # A previously unaffordable bundle can only become less affordable
            # as other deployments buy groups and reduce the slot budget.
            failed = set(targets)
            if available is None:
                available = range(pair.first, len(pair.catalog.versions))
            untested[key] = tuple(
                target for target in available if target not in failed
            )
            if not untested[key]:
                continue
        next_index = index + 1
        if next_index < len(ranked[key]) and available != ():
            next_rank = _exposure_rank(deployment, ranked[key][next_index])
            heappush(pending, (next_rank, key, next_index, generation))


def _walk_dependencies(day, pairs, plan):
    """Walk singles in §14 order, then try the first legal minimum-size set."""
    ranked = _ranked_exposures(day, pairs)
    by_deployment: dict[str, list[_PairKey]] = defaultdict(list)
    for key in ranked:
        by_deployment[key[0]].append(key)
    while _single_pass(ranked, pairs, by_deployment, plan, ranked):
        pass
    for deployment, bundle in _bundles(ranked, pairs, by_deployment, plan):
        for package, target in bundle.items():
            plan.add(_Choice((deployment, *package), target))
        # The previous walk found no single. A bundled change only alters
        # requirements locally, and buying a group discounts another
        # deployment's move by at most the slot just spent.
        while _single_pass(
            ranked, pairs, by_deployment, plan, by_deployment[deployment]
        ):
            pass
    return plan.choices


def _support_losses(day, pair):
    events = [0] * (len(pair.catalog.versions) + 1)
    for advisory_id, advisory in pair.catalog.advisories.items():
        if pair.accepted_mask & advisory.bit:
            continue
        due = pair.exposures.get(advisory_id)
        weight = _projected_loss(
            day,
            advisory.daily_weight,
            _fix_by(day, advisory.severity) if due is None else due,
            1,
            pair.next_window,
        )
        for start, end in zip(advisory.starts, advisory.ends):
            events[start] += weight
            events[end] -= weight
    return tuple(accumulate(events))


def _propose_bundle(day, pick, plan, pairs, inventory, support_losses):
    def target_loss(package, target):
        key = pick.pair[0], *package
        if key not in support_losses:
            pair = inventory[key]
            projection_work = (
                len(pair.catalog.versions)
                + len(pair.catalog.advisories)
                + pair.catalog.events
            )
            if projection_work > plan.proposal_work:
                return 0
            plan.proposal_work -= projection_work
            support_losses[key] = _support_losses(day, pair)
        return support_losses[key][target]

    bundle = plan.complete(
        pick.pair, (pick.target,), cheapest=True, target_loss=target_loss
    )
    if (
        bundle is not None
        or pick.pair not in pairs
        or pick.pair[1:] not in plan.catalog.related
        or plan.proposal_work <= 0
    ):
        return bundle
    pair = pairs[pick.pair]
    options = sorted(
        (
            option
            for option in _options(day, pick.pair, pair, 1, 1, None)
            if option.benefit > 0 and option.target != pick.target
        ),
        key=lambda option: (-option.benefit, -option.target),
    )
    for option in options[:_ALTERNATE_TARGETS]:
        bundle = plan.complete(
            pick.pair, (option.target,), cheapest=True, target_loss=target_loss
        )
        if bundle is not None:
            return bundle
    return None


def _complete_dependencies(day, slots, deployments, catalog, pairs, inventory, picks):
    plan = _DeploymentPlans(slots, deployments, catalog)
    if picks is not None and _valid(picks, pairs, slots, inventory, check_fill=False):
        for pick in picks:
            plan.add(pick)
        if not plan.legal():
            plan = _DeploymentPlans(slots, deployments, catalog)
            support_losses: dict[_PairKey, tuple[int, ...]] = {}
            for pick in sorted(picks, key=lambda row: (-row.benefit, row.pair)):
                if plan.choice(pick.pair) is not None:
                    continue
                bundle = _propose_bundle(
                    day, pick, plan, pairs, inventory, support_losses
                )
                if bundle is not None:
                    for package, target in bundle.items():
                        plan.add(_Choice((pick.pair[0], *package), target))
    if picks is None or len(plan.paid) < slots:
        _walk_dependencies(day, pairs, plan)
    if plan.legal() and _valid(plan.choices, pairs, slots, inventory, check_fill=False):
        return plan.choices
    # The exact baseline is also the fallback when an optimized proposal fails.
    return _walk_dependencies(day, pairs, _DeploymentPlans(slots, deployments, catalog))


def choose_upgrades(
    *,
    day,
    slots,
    deployments,
    releases,
    advisories,
    exposures,
    freezes=(),
    policy="optimized",
) -> list[dict]:
    """Return released spelling and preserve the service snapshot."""
    optimized = policy == "optimized"
    if not slots or (not exposures and not optimized):
        return []
    advisories = [
        row
        for row in advisories
        if row["published_day"] <= day
        and (row.get("withdrawn_day") is None or day < row["withdrawn_day"])
    ]
    catalog = None
    if any(row.get("requires") for row in releases):
        catalog = ReleaseCatalog(day, releases)
    pairs, inventory, future = _pairs(
        day,
        deployments,
        releases,
        advisories,
        exposures,
        freezes,
        optimized,
        include_support=catalog is not None,
    )
    relation = (
        _DeploymentPlans(slots, deployments, catalog)
        if optimized and catalog is not None
        else None
    )
    choices = (
        _optimized_choices(day, slots, pairs, future, advisories, relation)
        if optimized
        else None
    )
    if choices is not None:
        _add_safe_members(choices, inventory)
        _add_spare_groups(choices, inventory, pairs, slots)
        choices.sort(key=lambda pick: pick.pair)
    relevant = inventory if optimized else pairs
    if catalog is not None and any(key[1:] in catalog.related for key in relevant):
        choices = _complete_dependencies(
            day, slots, deployments, catalog, pairs, inventory, choices
        )
    elif choices is None or not _valid(choices, pairs, slots, inventory):
        choices = _baseline(day, slots, pairs)
    return [
        {
            "deployment_id": pick.pair[0],
            "ecosystem": pick.pair[1],
            "package": pick.pair[2],
            "version": inventory[pick.pair].catalog.versions[pick.target],
        }
        for pick in choices
    ]
