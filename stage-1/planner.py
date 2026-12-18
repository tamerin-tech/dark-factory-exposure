"""Select Stage 1 upgrades over a consistent service snapshot."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass


_WORK_BUDGET = 400_000
_WEEK = 7
_EXCHANGES = 14
_PairKey = tuple[str, str]
_Version = tuple[int, int, int]


def _version(text: str) -> _Version:
    major, minor, patch = text.split(".")
    return int(major), int(minor), int(patch)


@dataclass(frozen=True, slots=True)
class _Advisory:
    severity: int
    day_weight: int
    bit: int
    starts: tuple[int, ...]
    ends: tuple[int, ...]

    def first_clear(self, first: int) -> int:
        interval = bisect_right(self.starts, first) - 1
        if interval >= 0 and first < self.ends[interval]:
            return self.ends[interval]
        return first


@dataclass(frozen=True, slots=True)
class _Catalog:
    versions: tuple[str, ...]
    indices: dict[str, int]
    advisories: dict[str, _Advisory]
    affected: list[int]
    always_affected: list[int]
    changes: list[int]
    event_count: int
    newest_clear: int | None


@dataclass(slots=True)
class _Pair:
    criticality: int
    windows: tuple[int, ...]
    catalog: _Catalog
    first: int
    open_exposures: dict[str, int]


@dataclass(frozen=True, slots=True)
class _Choice:
    pair: _PairKey
    target: int
    benefit: int
    advisory_id: str = ""


_Move = tuple[int, int, _Choice | None]


def _coverage(versions, ranges):
    """Merge endpoint ranges in released-version index order."""
    intervals = []
    for row in ranges:
        introduced, fixed = row["introduced"], row["fixed"]
        start = 0 if introduced is None else bisect_left(versions, _version(introduced))
        end = len(versions) if fixed is None else bisect_left(versions, _version(fixed))
        if start < end:
            intervals.append((start, end))
    merged: list[tuple[int, int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return tuple(start for start, _ in merged), tuple(end for _, end in merged)


def _catalog(day, releases, advisories):
    numeric, versions = zip(*sorted((_version(text), text) for text in releases))
    toggles = [0] * (len(versions) + 1)
    entries = {}
    event_count = 0
    for index, row in enumerate(advisories):
        starts, ends = _coverage(numeric, row["ranges"])
        severity, exploited_day = row["severity"], row["exploited_day"]
        weight = severity * (
            10 if exploited_day is not None and exploited_day <= day else 1
        )
        bit = 1 << index
        entries[row["advisory_id"]] = _Advisory(severity, weight, bit, starts, ends)
        for start, end in zip(starts, ends):
            toggles[start] ^= bit
            toggles[end] ^= bit
        event_count += 2 * len(starts)

    mask = 0
    affected, changes = [], []
    for index, toggle in enumerate(toggles[:-1]):
        if toggle:
            mask ^= toggle
            changes.append(index)
        affected.append(mask)
    always_affected = affected.copy()
    for index in range(len(affected) - 2, -1, -1):
        always_affected[index] &= always_affected[index + 1]
    newest_clear = next(
        (index for index in range(len(affected) - 1, -1, -1) if affected[index] == 0),
        None,
    )
    return _Catalog(
        versions,
        {text: index for index, text in enumerate(versions)},
        entries,
        affected,
        always_affected,
        changes,
        event_count,
        newest_clear,
    )


def _eligible_pairs(day, deployments, releases, advisories, exposures, optimize):
    weekday = day % _WEEK
    scoped = (
        deployments
        if optimize
        else [row for row in deployments if weekday in row["windows"]]
    )
    packages = {item["package"] for row in scoped for item in row["packages"]}
    release_groups = defaultdict(list)
    advisory_groups = defaultdict(list)
    for row in releases:
        if row["package"] in packages and row["day"] <= day:
            release_groups[row["package"]].append(row["version"])
    for row in advisories:
        if row["package"] in packages:
            advisory_groups[row["package"]].append(row)
    catalogs = {
        package: _catalog(day, versions, advisory_groups[package])
        for package, versions in release_groups.items()
        if len(versions) > 1 and (optimize or package in advisory_groups)
    }
    current: dict[_PairKey, _Pair] = {}
    future: dict[_PairKey, _Pair] = {}
    preventive: dict[_PairKey, _Pair] = {}
    for deployment in scoped:
        windows = tuple(deployment["windows"])
        batch = current if weekday in windows else future
        for item in deployment["packages"]:
            package = item["package"]
            catalog = catalogs.get(package)
            if catalog is None:
                continue
            running = catalog.indices[item["version"]]
            first = running + 1
            key = deployment["deployment_id"], package
            if (
                first < len(catalog.versions)
                and catalog.affected[running] & ~catalog.always_affected[first]
            ):
                batch[key] = _Pair(
                    deployment["criticality"], windows, catalog, first, {}
                )
            elif (
                optimize
                and batch is current
                and catalog.affected[running] == 0
                and catalog.newest_clear is not None
                and catalog.newest_clear >= first
            ):
                preventive[key] = _Pair(
                    deployment["criticality"], windows, catalog, first, {}
                )

    for row in exposures:
        key = row["deployment_id"], row["package"]
        pair = current.get(key) or future.get(key)
        if pair is not None:
            pair.open_exposures[row["advisory_id"]] = row["fix_by"]
    return current, future, preventive


def _baseline_choices(day, pairs):
    choices = []
    for key, pair in pairs.items():
        catalog = pair.catalog
        never_closes = catalog.always_affected[pair.first]
        best_id, best_weight = "", -1
        for advisory_id, fix_by in pair.open_exposures.items():
            advisory = catalog.advisories[advisory_id]
            if never_closes & advisory.bit:
                continue
            weight = advisory.day_weight * (5 if day > fix_by else 1)
            if weight > best_weight or (
                weight == best_weight and advisory_id < best_id
            ):
                best_id, best_weight = advisory_id, weight
        if best_id:
            target = catalog.advisories[best_id].first_clear(pair.first)
            choices.append(
                _Choice(key, target, pair.criticality * best_weight, best_id)
            )
    return sorted(
        choices, key=lambda pick: (-pick.benefit, pick.pair[0], pick.advisory_id)
    )


def _new_fix_by(day, severity):
    if severity >= 90:
        return day + 7
    if severity >= 70:
        return day + 30
    if severity >= 40:
        return day + 90
    return day + 180


def _projected_loss(day, weight, duration, fix_by):
    """Blend today's exact loss with the expected loss over the visible queue."""
    overdue_days = max(0, day + duration - max(day, fix_by + 1))
    today_weight = weight * (5 if day > fix_by else 1)
    return weight * (duration + 4 * overdue_days) + duration * today_weight


def _best_target(day, key, pair, duration):
    """Find the newest legal target with minimum projected risk on this package."""
    catalog = pair.catalog
    risk_changes = [0] * (len(catalog.versions) + 1)
    current_risk, open_mask = 0, 0
    for advisory_id, advisory in catalog.advisories.items():
        fix_by = pair.open_exposures.get(advisory_id)
        is_open = fix_by is not None
        if fix_by is None:
            fix_by = _new_fix_by(day, advisory.severity)
        loss = _projected_loss(day, advisory.day_weight, duration, fix_by)
        if is_open:
            current_risk += loss
            open_mask |= advisory.bit
        for start, end in zip(advisory.starts, advisory.ends):
            risk_changes[start] += loss
            risk_changes[end] -= loss

    start = pair.first
    risk = sum(risk_changes[:start])
    boundaries = catalog.changes[bisect_right(catalog.changes, start) :]
    best = None
    for end in boundaries + [len(catalog.versions)]:
        risk += risk_changes[start]
        if open_mask & ~catalog.affected[start] and (best is None or risk <= best[0]):
            best = risk, end - 1
        start = end
    if best is None:
        return None
    target_risk, target = best
    return _Choice(key, target, pair.criticality * (current_risk - target_risk))


def _rank(pick):
    return -pick.benefit, pick.pair


def _waiting_losses(day, pair, pick):
    """Cumulative net risk if this upgrade waits for a future maintenance day."""
    catalog = pair.catalog
    running = catalog.affected[pair.first - 1]
    target = catalog.affected[pick.target]
    changed = running ^ target
    changes = [0] * _WEEK
    for advisory_id, advisory in catalog.advisories.items():
        if not advisory.bit & changed:
            continue
        weight = advisory.day_weight if advisory.bit & running else -advisory.day_weight
        changes[0] += weight
        fix_by = pair.open_exposures.get(advisory_id)
        if fix_by is None:
            fix_by = _new_fix_by(day, advisory.severity)
        overdue = max(0, fix_by + 1 - day)
        if overdue < _WEEK:
            changes[overdue] += 4 * weight
    totals = [0]
    daily = 0
    for change in changes:
        daily += change
        totals.append(totals[-1] + pair.criticality * daily)
    return totals


def _exchange_cycle(day, slots, current, windows, schedule, waiting):
    """Find a negative-cost cycle that moves at most one upgrade per day."""
    count = len(schedule)
    edges: list[list[_Move]] = [[] for _ in schedule]
    for source, picks in enumerate(schedule):
        for target in range(count):
            if source == target:
                continue
            weekday = (day + target) % _WEEK
            allowed = (
                pick
                for pick in picks
                if weekday in windows[pick.pair]
                and (target != 0 or pick.pair in current)
            )
            pick = min(
                allowed,
                key=lambda job: waiting[job.pair][target] - waiting[job.pair][source],
                default=None,
            )
            empty = target != 0 and len(picks) < slots
            if pick is None:
                if empty:
                    edges[source].append((target, 0, None))
            else:
                price = waiting[pick.pair][target] - waiting[pick.pair][source]
                edges[source].append(
                    (target, 0, None) if empty and price > 0 else (target, price, pick)
                )

    # One move per source keeps jobs distinct. Each visited-day mask is a
    # subproblem, so the search cannot grow beyond one maintenance week.
    paths: dict[tuple[int, int], tuple[int, tuple[_Move, ...]]] = {(1, 0): (0, ())}
    best: tuple[int, tuple[_Move, ...]] = (0, ())
    for visited in range(1, 1 << count, 2):
        for source in range(count):
            known = paths.get((visited, source))
            if known is None:
                continue
            cost, steps = known
            for target, price, pick in edges[source]:
                total = cost + price
                step = source, target, pick
                if target == 0:
                    if total < best[0]:
                        best = total, steps + (step,)
                elif not (visited & (1 << target)):
                    state = visited | (1 << target), target
                    previous = paths.get(state)
                    if previous is None or total < previous[0]:
                        paths[state] = total, steps + (step,)
    return best[1]


def _schedule(day, slots, current, pairs, ranked):
    today = [pick for pick in ranked if pick.pair in current][:slots]
    if len(current) <= slots:
        return today

    windows = {key: pair.windows for key, pair in pairs.items()}
    waiting = {
        pick.pair: _waiting_losses(day, pairs[pick.pair], pick) for pick in ranked
    }
    assigned = {pick.pair for pick in today}
    schedule = [today]
    for delay in range(1, _WEEK + 1):
        weekday = (day + delay) % _WEEK
        picks = [
            pick
            for pick in ranked
            if pick.benefit > 0
            and pick.pair not in assigned
            and weekday in windows[pick.pair]
        ][:slots]
        assigned.update(pick.pair for pick in picks)
        schedule.append(picks)

    for _ in range(min(_EXCHANGES, len(today))):
        moves = _exchange_cycle(day, slots, current, windows, schedule, waiting)
        if not moves:
            break
        for source, target, pick in moves:
            if pick is not None:
                schedule[source].remove(pick)
                schedule[target].append(pick)
    return sorted(today, key=_rank)


def _optimized_choices(day, slots, current, future):
    pairs = current | future
    work = sum(
        len(pair.catalog.versions)
        + len(pair.catalog.advisories)
        + pair.catalog.event_count
        for pair in pairs.values()
    )
    if work > _WORK_BUDGET:
        return None
    duration = max(1, (len(current) - 1) // slots + 1)
    ranked = []
    for key, pair in pairs.items():
        pick = _best_target(day, key, pair, duration)
        if pick is not None:
            ranked.append(pick)
    ranked.sort(key=_rank)
    return _schedule(day, slots, current, pairs, ranked)


def _valid(choices, pairs, required):
    if len(choices) != required or len({pick.pair for pick in choices}) != required:
        return False
    for pick in choices:
        pair = pairs.get(pick.pair)
        if pair is None or not pair.first <= pick.target < len(pair.catalog.versions):
            return False
        affected = pair.catalog.affected[pick.target]
        if not any(
            not affected & pair.catalog.advisories[advisory_id].bit
            for advisory_id in pair.open_exposures
        ):
            return False
    return True


def _preventive_choices(pairs, slots):
    """Use spare capacity only for packages that stay outside all known ranges."""
    ordered = sorted(pairs.items(), key=lambda item: (-item[1].criticality, item[0]))
    choices = []
    for key, pair in ordered[:slots]:
        target = pair.catalog.newest_clear
        if target is not None:
            choices.append(_Choice(key, target, pair.criticality))
    return choices


def _valid_prevention(additions, preventive, repairs, slots):
    unique = {pick.pair for pick in additions}
    if (
        len(additions) > slots
        or len(unique) != len(additions)
        or unique & repairs.keys()
    ):
        return False
    for pick in additions:
        pair = preventive.get(pick.pair)
        if pair is None or not pair.first <= pick.target < len(pair.catalog.versions):
            return False
        if pair.catalog.affected[pair.first - 1] or pair.catalog.affected[pick.target]:
            return False
    return True


def choose_upgrades(
    *, day, slots, deployments, releases, advisories, exposures, policy="optimized"
) -> list[dict]:
    """Return the plan without changing any record from the service snapshot."""
    optimized = policy == "optimized"
    if not slots or (not exposures and not optimized):
        return []
    current, future, preventive = _eligible_pairs(
        day, deployments, releases, advisories, exposures, optimized
    )
    choices = None
    if optimized:
        optimized_choices = _optimized_choices(day, slots, current, future)
        if optimized_choices is not None and _valid(
            optimized_choices, current, min(slots, len(current))
        ):
            spare = slots - len(optimized_choices)
            additions = _preventive_choices(preventive, spare) if spare else []
            if _valid_prevention(additions, preventive, current, spare):
                choices = optimized_choices + additions
    if choices is None:
        choices = _baseline_choices(day, current)[:slots]
    return [
        {
            "deployment_id": pick.pair[0],
            "package": pick.pair[1],
            "version": (
                current.get(pick.pair) or preventive[pick.pair]
            ).catalog.versions[pick.target],
        }
        for pick in choices
    ]
