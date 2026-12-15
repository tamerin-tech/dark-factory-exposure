"""End-of-day timeline lookups and durable historical risk totals."""

from bisect import bisect_right
from dataclasses import dataclass
from operator import itemgetter
from typing import NamedTuple

from contract import Package, array, integer, invalid, version_order


class Scan(NamedTuple):
    day: int
    sequence: int
    packages: dict[Package, str]
    trajectory: int


def scan_changes(previous, current):
    if previous is current:
        return set()
    return {
        package
        for package in previous.keys() | current.keys()
        if previous.get(package) != current.get(package)
    }


def remember_version(timeline, day, sequence, package, version):
    key = version_order(package[0], version) if version is not None else None
    if not timeline or timeline[-1][2] != key:
        timeline.append((day, sequence, key))


def package_timeline(scans, package, *, stop_before=None, day=None):
    timeline: list[tuple[int, int, object]] = []
    for scan in scans:
        if day is not None and scan.day > day:
            break
        if stop_before is None or scan.sequence < stop_before:
            remember_version(
                timeline, scan.day, scan.sequence, package, scan.packages.get(package)
            )
    return timeline


def timeline_index(entries, day):
    return bisect_right(entries, day, key=itemgetter(0)) - 1


def summarize_risk(day, open_count, exploited_count, total_weight, deadline_buckets):
    overdue = 0
    overdue_weight = 0
    for fix_by, count, weight in deadline_buckets:
        if fix_by < day:
            overdue += count
            overdue_weight += weight
    return {
        "day": day,
        "open_exposures": open_count,
        "overdue": overdue,
        "exploited_open": exploited_count,
        "risk": total_weight + 4 * overdue_weight,
    }


@dataclass(frozen=True, slots=True)
class RiskCheckpoint:
    day: int
    open_count: int
    exploited_count: int
    total_weight: int
    deadlines: tuple[tuple[int, int, int], ...]

    def record(self):
        return (
            self.day,
            self.open_count,
            self.exploited_count,
            self.total_weight,
            self.deadlines,
        )

    def summary(self, day):
        return summarize_risk(
            day,
            self.open_count,
            self.exploited_count,
            self.total_weight,
            self.deadlines,
        )

    @classmethod
    def from_record(cls, record, expected_day):
        day, open_count, exploited, total_weight, deadlines = array(
            record, "risk checkpoint", 5, 5
        )
        if integer(day, "checkpoint day") != expected_day:
            raise invalid("The snapshot risk checkpoint is out of order.")
        integer(open_count, "open exposure count")
        integer(exploited, "exploited count", maximum=open_count)
        integer(total_weight, "risk total")
        buckets = []
        previous = -1
        for bucket in array(deadlines, "risk deadlines"):
            fix_by, count, weight = array(bucket, "risk deadline", 3, 3)
            previous = integer(fix_by, "deadline", minimum=previous + 1)
            buckets.append(
                (
                    fix_by,
                    integer(count, "deadline count", minimum=1),
                    integer(weight, "deadline risk"),
                )
            )
        if (
            sum(row[1] for row in buckets) != open_count
            or sum(row[2] for row in buckets) != total_weight
        ):
            raise invalid("The snapshot risk checkpoint totals are inconsistent.")
        return cls(day, open_count, exploited, total_weight, tuple(buckets))
