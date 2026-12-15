"""Small reference history evaluated from sorted moments and accepted prefixes."""

from __future__ import annotations

from dataclasses import dataclass


DEPLOYMENTS = ("d1", "d2")
PACKAGE = "timeline-lib"
HISTORY = [
    (0, "scan", ("d1", 1)),
    (1, "publish", ("A", 95, 2)),
    (1, "scan", ("d2", 2)),
    (2, "publish", ("B", 40, 3)),
    (3, "amend", ("A", 75, 3)),
    (4, "criticality", ("d1", 4)),
    (4, "accept", ("d1", "A", 9)),
    (5, "scan", ("d1", 3)),
    (5, "scan", ("d1", 2)),
    (6, "scan", ("d2", 3)),
    (7, "flag", ("B", 2)),
    (8, "amend", ("A", 100, 3)),
    (8, "accept", ("d1", "A", 12)),
    (3, "scan", ("d1", 3)),
    (9, "amend", ("A", 100, 4)),
    (10, "withdraw", ("B",)),
    (8, "scan", ("d2", 1)),
    (10, "flag", ("A", 1)),
    (12, "clock", ()),
]


@dataclass(frozen=True)
class Snapshot:
    exposures: list
    summary: dict


def prefix_length(events, known):
    if known is None:
        return len(events)
    return next((index for index, (written, _, _) in enumerate(events) if written > known), len(events))


def due_from(opened_day, severity):
    if severity >= 90:
        return opened_day + 7
    if severity >= 70:
        return opened_day + 30
    if severity >= 40:
        return opened_day + 90
    return opened_day + 180


def snapshot(events, *, as_of, known=None):
    visible = events[:prefix_length(events, known)]
    chronological = sorted(
        (day, index, kind, fields) for index, (day, kind, fields) in enumerate(visible) if day <= as_of
    )
    # A reported exploit flag supplies an earlier effective day, even when the
    # report itself is later than the snapshot being calculated.
    flags = {}
    for _, kind, fields in visible:
        if kind == "flag":
            name, since = fields
            flags[name] = since
    installs = {}
    advisories = {}
    criticality = dict.fromkeys(DEPLOYMENTS, 2)
    intervals = {}
    opened = {}
    for day, _, kind, fields in chronological:
        if kind == "scan":
            deployment, version = fields
            installs[deployment] = version
        elif kind in ("publish", "amend"):
            name, severity, fixed = fields
            advisories[name] = (severity, fixed)
        elif kind == "withdraw":
            advisories.pop(fields[0])
        elif kind == "criticality":
            deployment, rating = fields
            criticality[deployment] = rating
        elif kind == "accept":
            deployment, name, until = fields
            intervals.setdefault((deployment, name), []).append((day, until))

        now = {(deployment, name) for deployment, version in installs.items() for name, (_, fixed)
               in advisories.items() if version < fixed}
        opened = {pair: opened.get(pair, day) for pair in now}

    exposures = []
    risk = 0
    for (deployment, name), opening in sorted(opened.items()):
        severity = advisories[name][0]
        due = due_from(opening, severity)
        accepted = max((until for start, until in intervals.get((deployment, name), ())
                        if start <= as_of <= until), default=None)
        exploited = name in flags and flags[name] <= as_of
        overdue = as_of > due and accepted is None
        if accepted is None:
            risk += criticality[deployment] * severity * (10 if exploited else 1) * (5 if overdue else 1)
        exposures.append({
            "deployment_id": deployment, "advisory_id": name, "ecosystem": "plain", "package": PACKAGE,
            "version": f"{installs[deployment]}.0.0", "opened_day": opening, "fix_by": due,
            "exploited": exploited, "overdue": overdue, "accepted_until": accepted, "via": [PACKAGE],
        })
    summary = {
        "day": as_of, "open_exposures": len(exposures),
        "exploited_open": sum(row["exploited"] for row in exposures),
        "overdue": sum(row["overdue"] for row in exposures), "risk": risk,
    }
    return Snapshot(exposures, summary)
