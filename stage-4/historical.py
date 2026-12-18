"""Read deployment and exposure history at the end of a requested day."""

import json
from collections import defaultdict
from dataclasses import dataclass, field

from validation import invalid, json_text, package_ecosystem

SCHEMA = """
CREATE INDEX IF NOT EXISTS history_by_deployment_day ON history (
    deployment_id, operation, length(request -> '$.day'), (request -> '$.day'), sequence
);
CREATE INDEX IF NOT EXISTS closed_by_deployment_advisory
    ON closed_exposures (deployment_id, advisory_id);
CREATE TABLE IF NOT EXISTS open_exposures_by_day (
    opened_day TEXT PRIMARY KEY,
    open_count INTEGER NOT NULL CHECK (open_count >= 0)
) STRICT, WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS history_bounds (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    floor TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS risk_history (
    day TEXT PRIMARY KEY,
    buckets TEXT NOT NULL CHECK (json_valid(buckets) AND json_type(buckets) = 'array')
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS risk_history_by_day ON risk_history (length(day), day);
"""

# Days are stored as decimal text to retain exact integers outside SQLite's range.
LATEST_REQUEST = """
    FROM history AS h
    WHERE h.deployment_id = :deployment AND h.operation = :operation
      AND (length(h.request -> '$.day'), (h.request -> '$.day')) <= (length(:day), :day)
      AND (:field IS NULL OR (h.request -> :field) IS NOT NULL)
    ORDER BY length(h.request -> '$.day') DESC, (h.request -> '$.day') DESC, h.sequence DESC
    LIMIT 1
"""
OPEN_AT_DAY = "(length(e.opened_day), e.opened_day) <= (length(:day), :day)"
CLOSED_AFTER_DAY = "(length(e.closed_day), e.closed_day) > (length(:day), :day)"
EXPLOITED_AT_DAY = """a.exploited_day IS NOT NULL
    AND (length(a.exploited_day), a.exploited_day) <= (length(:day), :day)"""


def check_day(db, requested, current):
    floor = int(
        db.execute("SELECT floor FROM history_bounds WHERE singleton = 1").fetchone()[0]
    )
    if not floor <= requested <= current:
        invalid("as_of is outside the available history.")


def latest_scan(db, deployment_id, day):
    row = db.execute(
        f"SELECT h.request {LATEST_REQUEST}",
        {"deployment": deployment_id, "operation": "scan", "field": None, "day": day},
    ).fetchone()
    if row is None:
        return None, []
    request = json.loads(row[0])
    packages = [
        {**entry, "ecosystem": package_ecosystem(entry)}
        for entry in request["packages"]
    ]
    packages.sort(key=lambda entry: (entry["ecosystem"], entry["package"]))
    return request["day"], packages


def deployment_at_day(db, deployment, day):
    deployment_id = deployment["deployment_id"]
    last_scan_day, packages = latest_scan(db, deployment_id, day)
    result = {**dict(deployment), "last_scan_day": last_scan_day}
    for attribute in ("criticality", "windows"):
        value = db.execute(
            f"SELECT h.request -> :field {LATEST_REQUEST}",
            {
                "deployment": deployment_id,
                "operation": "change",
                "field": f"$.{attribute}",
                "day": day,
            },
        ).fetchone()
        result[attribute] = (
            deployment[f"initial_{attribute}"]
            if value is None
            else int(value[0])
            if attribute == "criticality"
            else value[0]
        )
    return result, packages


def exposure_rows(db, conditions, parameters):
    if saved_risk_buckets(db, parameters["day"]) is None:
        return []
    if (
        "ecosystem" in parameters
        and db.execute(
            "SELECT 1 FROM advisories WHERE ecosystem = :ecosystem LIMIT 1", parameters
        ).fetchone()
        is None
    ):
        return []
    select = f"""SELECT e.deployment_id, e.advisory_id, a.ecosystem, a.package,
                         e.opened_day, e.fix_by, ({EXPLOITED_AT_DAY}) AS exploited"""
    queries = []
    requested = int(parameters["day"])
    earliest_open = db.execute(
        "SELECT opened_day FROM open_exposures_by_day ORDER BY length(opened_day), opened_day LIMIT 1"
    ).fetchone()
    latest_close = db.execute(
        "SELECT closed_day FROM closed_exposures ORDER BY sequence DESC LIMIT 1"
    ).fetchone()
    tables = []
    if earliest_open is not None and int(earliest_open[0]) <= requested:
        tables.append(
            (
                "open_exposures",
                "open_by_ecosystem"
                if "ecosystem" in parameters
                else "sqlite_autoindex_open_exposures_1",
            )
        )
    if latest_close is not None and int(latest_close[0]) > requested:
        tables.append(("closed_exposures", "closed_by_deployment_advisory"))
    for table, index in tables:
        filters = [OPEN_AT_DAY, *conditions]
        if "ecosystem" in parameters:
            alias = "a" if table == "closed_exposures" else "e"
            filters.append(f"{alias}.ecosystem = :ecosystem")
        if table == "closed_exposures":
            filters.append(CLOSED_AFTER_DAY)
        queries.append(
            f"{select} FROM {table} AS e INDEXED BY {index} CROSS JOIN advisories AS a USING (advisory_id) "
            f"WHERE {' AND '.join(filters)}"
        )
    if not queries:
        return []
    return db.execute(
        " UNION ALL ".join(queries)
        + " ORDER BY deployment_id, advisory_id LIMIT :count",
        parameters,
    ).fetchall()


def archive_risk(db, day):
    db.execute(
        """INSERT INTO risk_history
           SELECT ?, json_group_array(json_array(fix_by, open_count, exploited_count, weighted_risk))
           FROM risk_by_due_date""",
        (str(day),),
    )


def rebuild_open_days(db):
    db.execute(
        """INSERT INTO open_exposures_by_day
           SELECT opened_day, COUNT(*) FROM open_exposures GROUP BY opened_day"""
    )


def adjust_open_days(db, changes):
    if changes:
        db.executemany(
            """INSERT INTO open_exposures_by_day VALUES (
                   :day, COALESCE((SELECT open_count FROM open_exposures_by_day WHERE opened_day = :day), 0) + :delta
               ) ON CONFLICT (opened_day) DO UPDATE SET open_count = excluded.open_count""",
            ({"day": day, "delta": delta} for day, delta in changes.items()),
        )
        db.execute("DELETE FROM open_exposures_by_day WHERE open_count = 0")


def saved_risk_buckets(db, day):
    saved = db.execute(
        """SELECT buckets FROM risk_history
           WHERE (length(day), day) <= (length(:day), :day)
           ORDER BY length(day) DESC, day DESC LIMIT 1""",
        {"day": day},
    ).fetchone()
    return None if saved is None or saved[0] == "[]" else saved[0]


def risk_buckets(db, day):
    saved = saved_risk_buckets(db, day)
    return [] if saved is None else json.loads(saved)


Exposure = tuple[str, str, str]


@dataclass
class DailyRiskEvents:
    opened: list[Exposure] = field(default_factory=list)
    closed: list[Exposure] = field(default_factory=list)
    criticalities: dict[str, int] = field(default_factory=dict)
    exploited: list[str] = field(default_factory=list)


def legacy_risk_history(state):
    """Rebuild Stage 1 end-of-day risk buckets from completed exposure intervals."""
    current = int(state["clock"][0][1])
    events: defaultdict[int, DailyRiskEvents] = defaultdict(DailyRiskEvents)
    for deployment, advisory, opened, due, _ in state["open_exposures"]:
        events[int(opened)].opened.append((deployment, advisory, due))
    for _, deployment, advisory, opened, due, closed in state["closed_exposures"]:
        if opened != closed:
            events[int(opened)].opened.append((deployment, advisory, due))
            events[int(closed)].closed.append((deployment, advisory, due))
    severity = {}
    for advisory, _, _, _, score, _, _, exploited in state["advisories"]:
        severity[advisory] = score
        if exploited is not None:
            events[int(exploited)].exploited.append(advisory)
    for _, deployment, operation, request in sorted(state["history"]):
        if operation == "change":
            change = json.loads(request)
            if "criticality" in change:
                events[change["day"]].criticalities[deployment] = change["criticality"]

    criticality = {row[0]: row[5] for row in state["deployments"]}
    by_deployment: defaultdict[str, dict[str, str]] = defaultdict(dict)
    by_advisory: defaultdict[str, dict[str, str]] = defaultdict(dict)
    flagged: set[str] = set()
    buckets: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    history = []

    def track(exposures, sign):
        for deployment, advisory, due in exposures:
            exploited = advisory in flagged
            bucket = buckets[due]
            bucket[0] += sign
            bucket[1] += sign * exploited
            bucket[2] += (
                sign
                * criticality[deployment]
                * severity[advisory]
                * (10 if exploited else 1)
            )
            if sign > 0:
                by_deployment[deployment][advisory] = due
                by_advisory[advisory][deployment] = due
            else:
                del by_deployment[deployment][advisory]
                del by_advisory[advisory][deployment]

    for day, changes in sorted(events.items()):
        if day >= current:
            break
        track(changes.closed, -1)
        track(changes.opened, 1)
        for deployment, value in changes.criticalities.items():
            delta = value - criticality[deployment]
            if delta:
                for advisory, due in by_deployment[deployment].items():
                    buckets[due][2] += (
                        delta * severity[advisory] * (10 if advisory in flagged else 1)
                    )
                criticality[deployment] = value
        for advisory in changes.exploited:
            flagged.add(advisory)
            for deployment, due in by_advisory[advisory].items():
                buckets[due][1] += 1
                buckets[due][2] += 9 * severity[advisory] * criticality[deployment]
        history.append(
            (
                str(day),
                json_text(
                    [(due, *counts) for due, counts in buckets.items() if counts[0]]
                ),
            )
        )
    return history
