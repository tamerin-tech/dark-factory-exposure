"""Stage 1 upgrade selection over a consistent service snapshot."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass


_OPTIMIZATION = "net"
_EVENT_BUDGET = 400_000


def _version(text):
    return tuple(map(int, text.split(".")))


@dataclass(frozen=True, slots=True)
class _Advisory:
    severity: int
    exploited_day: int | None
    starts: tuple
    ends: tuple

    def first_clear(self, first):
        interval = bisect_right(self.starts, first) - 1
        if interval >= 0 and first < self.ends[interval]:
            return self.ends[interval]
        return first


@dataclass(frozen=True, slots=True)
class _Catalog:
    versions: tuple
    indices: dict
    advisories: dict
    bits: dict
    affected: list
    always_affected: list
    changes: list
    event_count: int


@dataclass(slots=True)
class _Pair:
    deployment_id: str
    package: str
    criticality: int
    interval: int
    catalog: _Catalog
    first: int
    open_exposures: dict


@dataclass(frozen=True, slots=True)
class _Choice:
    pair: tuple
    target: int
    benefit: int
    advisory_id: str


def _coverage(versions, ranges):
    intervals = []
    for row in ranges:
        introduced, fixed = row["introduced"], row["fixed"]
        start = 0 if introduced is None else bisect_left(versions, _version(introduced))
        end = len(versions) if fixed is None else bisect_left(versions, _version(fixed))
        if start < end:
            intervals.append((start, end))
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return tuple(start for start, _ in merged), tuple(end for _, end in merged)


def _catalog(releases, advisories):
    numeric, versions = zip(*sorted((_version(text), text) for text in releases))
    indices = {text: index for index, text in enumerate(versions)}
    toggles = [0] * (len(versions) + 1)
    entries, bits = {}, {}
    event_count = 0
    for index, row in enumerate(advisories):
        advisory_id = row["advisory_id"]
        starts, ends = _coverage(numeric, row["ranges"])
        entries[advisory_id] = _Advisory(row["severity"], row["exploited_day"], starts, ends)
        bit = bits[advisory_id] = 1 << index
        for start, end in zip(starts, ends):
            toggles[start] ^= bit
            toggles[end] ^= bit
        event_count += 2 * len(starts)

    current = 0
    affected, changes = [], []
    for index, toggle in enumerate(toggles[:-1]):
        if toggle:
            current ^= toggle
            changes.append(index)
        affected.append(current)
    always_affected = affected.copy()
    for index in range(len(affected) - 2, -1, -1):
        always_affected[index] &= always_affected[index + 1]
    return _Catalog(versions, indices, entries, bits, affected, always_affected, changes,
                    event_count)


def _eligible_pairs(day, deployments, releases, advisories, exposures):
    windows = {}
    for deployment in deployments:
        days = deployment["windows"]
        if day % 7 in days:
            gap = min((window - day) % 7 or 7 for window in days)
            windows[deployment["deployment_id"]] = (deployment, gap)

    running = {
        (deployment_id, item["package"]): item["version"]
        for deployment_id, (deployment, _) in windows.items()
        for item in deployment["packages"]
    }
    exposed_pairs = {
        (row["deployment_id"], row["package"])
        for row in exposures
        if (row["deployment_id"], row["package"]) in running
    }
    packages = {package for _, package in exposed_pairs}
    release_groups = defaultdict(list)
    advisory_groups = defaultdict(list)
    for row in releases:
        if row["package"] in packages and row["day"] <= day:
            release_groups[row["package"]].append(row["version"])
    for row in advisories:
        if row["package"] in packages:
            advisory_groups[row["package"]].append(row)
    catalogs = {
        package: _catalog(versions, advisory_groups[package])
        for package, versions in release_groups.items()
        if len(versions) > 1
    }

    pairs = {}
    for key in exposed_pairs:
        deployment_id, package = key
        catalog = catalogs.get(package)
        if catalog is None:
            continue
        current = catalog.indices[running[key]]
        first = current + 1
        if first < len(catalog.versions) and catalog.affected[current] & ~catalog.always_affected[first]:
            deployment, gap = windows[deployment_id]
            pairs[key] = _Pair(deployment_id, package, deployment["criticality"], gap,
                               catalog, first, {})

    for row in exposures:
        pair = pairs.get((row["deployment_id"], row["package"]))
        if pair is not None:
            pair.open_exposures[row["advisory_id"]] = row["fix_by"]
    return pairs


def _loss(advisory, day, duration, fix_by):
    """Risk over the next duration days, without assuming new flags or settings."""
    expiry = max(day, min(day + duration, fix_by + 1))
    risk_days = duration + 4 * (day + duration - expiry)
    if advisory.exploited_day is not None and advisory.exploited_day < day + duration:
        exploited = max(day, advisory.exploited_day)
        risk_days += 9 * (day + duration - exploited + 4 * (day + duration - max(expiry, exploited)))
    return advisory.severity * risk_days


def _baseline_choices(day, pairs, project=False):
    choices = []
    for key, pair in pairs.items():
        catalog = pair.catalog
        never_closes = catalog.always_affected[pair.first]
        duration = pair.interval if project else 1
        best = None
        for advisory_id, fix_by in pair.open_exposures.items():
            if catalog.bits[advisory_id] & never_closes:
                continue
            advisory = catalog.advisories[advisory_id]
            benefit = pair.criticality * _loss(advisory, day, duration, fix_by)
            rank = (-benefit, advisory_id)
            if best is None or rank < best[0]:
                best = (rank, _Choice(key, advisory.first_clear(pair.first), benefit, advisory_id))
        if best is not None:
            choices.append(best[1])
    return sorted(choices, key=lambda pick: (-pick.benefit, pick.pair[0], pick.advisory_id))


def _aggregate_choice(day, key, pair, duration, latest=False):
    catalog = pair.catalog
    events = [0] * (len(catalog.versions) + 1)
    losses = 0
    open_mask = 0
    for advisory_id, advisory in catalog.advisories.items():
        fix_by = pair.open_exposures.get(advisory_id)
        if fix_by is None:
            severity = advisory.severity
            fix_by = day + (7 if severity >= 90 else 30 if severity >= 70 else
                            90 if severity >= 40 else 180)
            loss = _loss(advisory, day, duration, fix_by)
        else:
            loss = _loss(advisory, day, duration, fix_by)
            losses += loss
            open_mask |= catalog.bits[advisory_id]
        for start, end in zip(advisory.starts, advisory.ends):
            events[start] += loss
            events[end] -= loss

    start = pair.first
    active = sum(events[:start])
    boundaries = catalog.changes[bisect_right(catalog.changes, start):] + [len(catalog.versions)]
    best = None
    for end in boundaries:
        active += events[start]
        if open_mask & ~catalog.affected[start]:
            if best is None or active < best[0] or (latest and active == best[0]):
                best = (active, end - 1 if latest else start)
        start = end
    if best is not None:
        active, index = best
        return _Choice(key, index, pair.criticality * (losses - active), "")
    return None


def _optimized_choices(day, pairs, baseline):
    if _OPTIMIZATION == "window":
        return _baseline_choices(day, pairs, project=True)
    if _OPTIMIZATION == "baseline":
        return baseline

    work = sum(
        len(pair.catalog.versions) + len(pair.catalog.advisories) + pair.catalog.event_count
        for pair in pairs.values()
    )
    if work > _EVENT_BUDGET:
        return baseline

    use_window = _OPTIMIZATION in {"net_window", "net_window_latest"}
    latest = _OPTIMIZATION in {"net_latest", "net_window_latest"}
    choices = []
    for key, pair in pairs.items():
        duration = pair.interval if use_window else 1
        pick = _aggregate_choice(day, key, pair, duration, latest)
        if pick is not None:
            choices.append(pick)
    return sorted(choices, key=lambda pick: (-pick.benefit, pick.pair))


def _valid(choices, pairs, required):
    if len(choices) != required or len({pick.pair for pick in choices}) != required:
        return False
    for pick in choices:
        pair = pairs.get(pick.pair)
        if pair is None or not pair.first <= pick.target < len(pair.catalog.versions):
            return False
        affected = pair.catalog.affected[pick.target]
        if not any(not affected & pair.catalog.bits[advisory_id]
                   for advisory_id in pair.open_exposures):
            return False
    return True


def choose_upgrades(*, day, slots, deployments, releases, advisories, exposures,
                    policy="optimized") -> list[dict]:
    """Return the legal plan without changing any of its input records."""
    if not slots or not exposures:
        return []
    pairs = _eligible_pairs(day, deployments, releases, advisories, exposures)
    baseline = _baseline_choices(day, pairs)
    choices = baseline[:slots]
    if policy == "optimized":
        optimized = _optimized_choices(day, pairs, baseline)[:slots]
        if _valid(optimized, pairs, min(slots, len(baseline))):
            choices = optimized
    return [
        {"deployment_id": deployment_id, "package": package,
         "version": pairs[(deployment_id, package)].catalog.versions[pick.target]}
        for pick in choices
        for deployment_id, package in (pick.pair,)
    ]
