import json
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from heapq import merge
from operator import attrgetter, itemgetter

from storage import unpack
from validation import package_key
from versions import parse_version


def compile_ranges(ecosystem, intervals):
    return tuple(
        tuple(
            None
            if interval[field] is None
            else parse_version(ecosystem, interval[field])
            for field in ("introduced", "fixed")
        )
        for interval in intervals
    )


def contains(intervals, version):
    return any(
        (introduced is None or introduced <= version)
        and (fixed is None or version < fixed)
        for introduced, fixed in intervals
    )


def remedy_days(severity):
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    if severity >= 40:
        return 90
    return 180


Package = tuple[str, str]
Inventory = tuple[tuple[Package, str], ...]


@dataclass(frozen=True, slots=True)
class Scan:
    day: int
    sequence: int
    watermark: int
    inventory: Inventory


@dataclass(frozen=True, slots=True)
class Revision:
    day: int
    sequence: int
    advisory_id: str
    package: Package
    severity: int
    ranges: tuple


class OpeningDays:
    def __init__(self, previous=()):
        self.days = dict(previous)
        self.mask = sum(self.days.values())

    def replace(self, mask, day):
        if self.mask == mask:
            return False
        removed = self.mask & ~mask
        if removed:
            for opened_day, existing in tuple(self.days.items()):
                retained = existing & ~removed
                if retained:
                    self.days[opened_day] = retained
                else:
                    del self.days[opened_day]
        opened = mask & ~self.mask
        if opened:
            self.days[day] = self.days.get(day, 0) | opened
        self.mask = mask
        return True


class Timeline:
    def __init__(self, reset=None):
        self.initial = {
            row["deployment_id"]: row for row in (reset or {}).get("deployments", [])
        }
        self.scans: dict[str, list[Scan]] = defaultdict(list)
        self.changes: dict[str, list[tuple[int, dict]]] = defaultdict(list)
        self.revisions: dict[str, list[Revision]] = defaultdict(list)
        self.advisory_events: list[Revision] = []
        self.package_phases: dict[Package, int] = {}
        self.exploit_reports: dict[str, int] = {}
        self.acceptances: dict[str, dict[str, list[tuple[int, int]]]] = defaultdict(
            dict
        )
        self.acceptance_masks: dict[str, list[tuple[int, int]]] = {}
        self.inventory_entries: dict[tuple[str, str, str], tuple[Package, str]] = {}
        self.coverage_cache: dict[tuple[Package, str, int], int] = {}

    @classmethod
    def load(cls, database, metadata):
        timeline = cls(metadata.get("reset"))
        watermark = 0
        for sequence, path, request in database.execute(
            "SELECT sequence, path, request FROM retries WHERE status IN (200, 201) "
            "ORDER BY sequence"
        ):
            body = json.loads(unpack(request))
            watermark = max(watermark, body["day"])
            timeline.record(sequence, path, body, watermark)
        return timeline

    def inventory(self, packages):
        entries = []
        for row in packages:
            ecosystem, name = package_key(row)
            version = row["version"]
            entry_key = ecosystem, name, version
            entry = self.inventory_entries.get(entry_key)
            if entry is None:
                entry = (ecosystem, name), version
                self.inventory_entries[entry_key] = entry
            entries.append(entry)
        return tuple(sorted(entries))

    def add_scan(self, deployment_id, day, sequence, watermark, packages):
        event = Scan(day, sequence, watermark, self.inventory(packages))
        scans = self.scans[deployment_id]
        if not scans or scans[-1].day <= day:
            scans.append(event)
        else:
            scans.insert(bisect_right(scans, day, key=attrgetter("day")), event)
        return event

    def record(self, sequence, path, body, watermark):
        day = body["day"]
        if path.startswith("/deployments/"):
            _, _, deployment_id, action = path.split("/")
            if action == "scans":
                self.add_scan(deployment_id, day, sequence, watermark, body["packages"])
            else:
                changes = self.changes[deployment_id]
                previous = changes[-1][1] if changes else self.initial[deployment_id]
                row = {
                    **previous,
                    **{name: value for name, value in body.items() if name != "day"},
                }
                changes.append((day, row))
        elif path == "/advisories":
            advisory_id = body["advisory_id"]
            package = package_key(body)
            self.add_revision(
                Revision(
                    day,
                    sequence,
                    advisory_id,
                    package,
                    body["severity"],
                    compile_ranges(package[0], body["ranges"]),
                )
            )
        elif path.startswith("/advisories/"):
            _, _, advisory_id, action = path.split("/")
            if action == "exploited":
                self.exploit_reports[advisory_id] = day
            else:
                previous = self.revisions[advisory_id][-1]
                ranges = previous.ranges
                if action == "withdrawal":
                    ranges = ()
                elif "ranges" in body:
                    ranges = compile_ranges(previous.package[0], body["ranges"])
                self.add_revision(
                    Revision(
                        day,
                        sequence,
                        advisory_id,
                        previous.package,
                        body.get("severity", previous.severity),
                        ranges,
                    )
                )
        elif path == "/acceptances":
            deployment_id = body["deployment_id"]
            self.acceptance_masks.pop(deployment_id, None)
            rows = self.acceptances[deployment_id].setdefault(body["advisory_id"], [])
            until = max(body["until"], rows[-1][1]) if rows else body["until"]
            if rows and rows[-1][0] == day:
                rows[-1] = day, until
            else:
                rows.append((day, until))

    def add_revision(self, revision):
        self.revisions[revision.advisory_id].append(revision)
        self.advisory_events.append(revision)
        self.package_phases[revision.package] = revision.sequence

    def scan_at(self, deployment_id, day, known):
        scans = self.scans.get(deployment_id, ())
        index = bisect_right(scans, day, key=attrgetter("day")) - 1
        while index >= 0:
            scan = scans[index]
            if scan.watermark <= known:
                return scan
            index -= 1
        return None

    def settings_at(self, deployment_id, day):
        settings = self.changes.get(deployment_id, ())
        index = bisect_right(settings, day, key=itemgetter(0)) - 1
        return settings[index][1] if index >= 0 else self.initial[deployment_id]

    def advisory_at(self, advisory_id, day):
        revisions = self.revisions.get(advisory_id, ())
        index = bisect_right(revisions, day, key=attrgetter("day")) - 1
        return revisions[index] if index >= 0 else None

    def accepted_until(self, deployment_id, advisory_id, day):
        intervals = self.acceptances.get(deployment_id, {}).get(advisory_id, ())
        index = bisect_right(intervals, day, key=itemgetter(0)) - 1
        if index >= 0 and intervals[index][1] >= day:
            return intervals[index][1]
        return None

    def accepted_on(self, deployment_id, day):
        result = {}
        for advisory_id in self.acceptances.get(deployment_id, ()):
            until = self.accepted_until(deployment_id, advisory_id, day)
            if until is not None:
                result[advisory_id] = until
        return result

    def accepted_mask(self, deployment_id, day, advisory_bits):
        intervals = self.acceptances.get(deployment_id)
        if not intervals:
            return 0
        masks = self.acceptance_masks.get(deployment_id)
        if masks is None:
            # Union each advisory's intervals before toggling its bit at the
            # inclusive start and the first day after the inclusive end.
            boundaries: dict[int, int] = defaultdict(int)
            for advisory_id, rows in intervals.items():
                bit = advisory_bits[advisory_id]
                start, end = rows[0]
                for next_start, next_end in rows[1:]:
                    if next_start <= end + 1:
                        end = next_end
                    else:
                        boundaries[start] ^= bit
                        boundaries[end + 1] ^= bit
                        start, end = next_start, next_end
                boundaries[start] ^= bit
                boundaries[end + 1] ^= bit
            masks = []
            active = 0
            for boundary, changed in sorted(boundaries.items()):
                active ^= changed
                masks.append((boundary, active))
            self.acceptance_masks[deployment_id] = masks
        index = bisect_right(masks, day, key=itemgetter(0)) - 1
        return masks[index][1] if index >= 0 else 0

    def covered_package(self, state, package, version, phase, active=None):
        if version is None or not phase:
            return 0
        key = package, version, phase
        if key not in self.coverage_cache:
            if len(self.coverage_cache) >= 32768:
                self.coverage_cache.clear()
            parsed = parse_version(package[0], version)
            advisory_ids = state.advisories_by_package[package]
            revisions = (
                (self.revisions[advisory_id][-1] for advisory_id in advisory_ids)
                if active is None
                else (active[advisory_id] for advisory_id in advisory_ids)
            )
            self.coverage_cache[key] = sum(
                state.advisory_bits[revision.advisory_id]
                for revision in revisions
                if revision is not None and contains(revision.ranges, parsed)
            )
        return self.coverage_cache[key]

    def correct_openings(self, state, deployment_id, start):
        frontier = state.day
        opening = OpeningDays(
            state.history.masks_at(deployment_id, start - 1, frontier)
        )
        previous = self.scan_at(deployment_id, start - 1, frontier)
        inventory = dict(previous.inventory) if previous else {}
        active = {
            advisory_id: self.advisory_at(advisory_id, start - 1)
            for advisory_id in state.advisories
        }
        phases: dict[Package, int] = defaultdict(int)
        for revision in active.values():
            if revision is not None:
                phases[revision.package] = max(
                    phases[revision.package], revision.sequence
                )

        def covered(mask, advisory_id, revision, version):
            bit = state.advisory_bits[advisory_id]
            if (
                version is not None
                and revision is not None
                and contains(revision.ranges, version)
            ):
                return mask | bit
            return mask & ~bit

        scans = self.scans[deployment_id]
        first_scan = bisect_left(scans, start, key=attrgetter("day"))
        first_advisory = bisect_left(self.advisory_events, start, key=attrgetter("day"))
        events = merge(
            scans[first_scan:],
            self.advisory_events[first_advisory:],
            key=attrgetter("day", "sequence"),
        )
        patch = {}
        event = next(events, None)
        for day in range(start, frontier + 1):
            while event is not None and event.day == day:
                current = opening.mask
                if isinstance(event, Scan):
                    new_inventory = dict(event.inventory)
                    for package in inventory.keys() | new_inventory.keys():
                        new = new_inventory.get(package)
                        if inventory.get(package) == new:
                            continue
                        current &= ~state.package_masks[package]
                        current |= self.covered_package(
                            state, package, new, phases[package], active
                        )
                    inventory = new_inventory
                else:
                    active[event.advisory_id] = event
                    phases[event.package] = event.sequence
                    running = inventory.get(event.package)
                    version = (
                        parse_version(event.package[0], running)
                        if running is not None
                        else None
                    )
                    current = covered(current, event.advisory_id, event, version)
                opening.replace(current, day)
                event = next(events, None)
            if day < frontier:
                patch[day] = tuple(opening.days.items())
        return opening.days, patch


def summarize(state, day, known):
    # Represent severity times the exploit multiplier as weighted bit planes.
    # A whole mask of exposures can then be counted without expanding its rows.
    weights = [0] * 10
    deadlines: dict[int, int] = defaultdict(int)
    exploited_mask = 0
    for advisory_id, advisory in state.advisories.items():
        revision = (
            state.timeline.advisory_at(advisory_id, day) if day < state.day else None
        )
        severity = revision.severity if revision is not None else advisory["severity"]
        advisory_bit = state.advisory_bits[advisory_id]
        exploit_day = advisory["exploited_day"]
        exploited = (
            exploit_day is not None
            and exploit_day <= day
            and state.timeline.exploit_reports.get(advisory_id, 0) <= known
        )
        if exploited:
            exploited_mask |= advisory_bit
        weight = severity * (10 if exploited else 1)
        while weight:
            bit = weight & -weight
            weights[bit.bit_length() - 1] |= advisory_bit
            weight ^= bit
        deadlines[remedy_days(severity)] |= advisory_bit

    weight_cache = {0: 0}
    overdue_cache = {}

    def weight_of(mask):
        if mask not in weight_cache:
            weight_cache[mask] = sum(
                (mask & plane).bit_count() << shift
                for shift, plane in enumerate(weights)
            )
        return weight_cache[mask]

    count = overdue = exploited = risk = 0
    for deployment_id in state.deployment_ids:
        if day == state.day:
            masks = state.opening_masks[deployment_id].items()
            criticality = state.deployments[deployment_id]["criticality"]
        else:
            masks = state.history.masks_at(deployment_id, day, known)
            criticality = state.timeline.settings_at(deployment_id, day)["criticality"]
        if not masks:
            continue
        accepted = state.timeline.accepted_mask(deployment_id, day, state.advisory_bits)
        for opened_day, mask in masks:
            count += mask.bit_count()
            exploited += (mask & exploited_mask).bit_count()
            unaccepted = mask & ~accepted
            if opened_day not in overdue_cache:
                overdue_cache[opened_day] = sum(
                    bits
                    for delay, bits in deadlines.items()
                    if day > opened_day + delay
                )
            late = unaccepted & overdue_cache[opened_day]
            overdue += late.bit_count()
            risk += criticality * (weight_of(unaccepted) + 4 * weight_of(late))
    return {
        "day": day,
        "open_exposures": count,
        "overdue": overdue,
        "exploited_open": exploited,
        "risk": risk,
    }
