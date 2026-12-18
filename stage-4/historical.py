"""Read deployment and exposure history at the end of a requested day."""

import json
from collections import defaultdict
from dataclasses import dataclass, field

import timeline
from validation import invalid, json_text, package_ecosystem

SCHEMA = """
CREATE INDEX IF NOT EXISTS history_by_deployment_day ON history (
    deployment_id, operation, length(request -> '$.day'), (request -> '$.day'), sequence
);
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
      AND h.accepted_sequence <= :knowledge
      AND (:field IS NULL OR (h.request -> :field) IS NOT NULL)
    ORDER BY length(h.request -> '$.day') DESC, (h.request -> '$.day') DESC, h.sequence DESC
    LIMIT 1
"""
EXPLOITED_AT_DAY = """a.exploited_sequence <= :knowledge
    AND (length(a.exploited_day), a.exploited_day) <= (length(:day), :day)"""
SEVERITY_AT_DAY = """SELECT severity FROM advisory_revisions
    WHERE advisory_id = a.advisory_id AND sequence <= :knowledge
      AND (length(day), day) <= (length(:day), :day)
    ORDER BY sequence DESC LIMIT 1"""
COVERING_ACCEPTANCES = """WHERE sequence <= :knowledge
    AND (length(from_day), from_day) <= (length(:day), :day)
    AND (length(until_day), until_day) >= (length(:day), :day)"""


def check_day(db, requested, current):
    floor = int(
        db.execute("SELECT floor FROM history_bounds WHERE singleton = 1").fetchone()[0]
    )
    if not floor <= requested <= current:
        invalid("as_of is outside the available history.")


def latest_scan(db, deployment_id, day, knowledge):
    row = db.execute(
        f"SELECT h.request {LATEST_REQUEST}",
        {
            "deployment": deployment_id,
            "operation": "scan",
            "field": None,
            "day": day,
            "knowledge": knowledge,
        },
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
    knowledge = timeline.sequence(db)
    last_scan_day, packages = latest_scan(db, deployment_id, day, knowledge)
    result = {**dict(deployment), "last_scan_day": last_scan_day}
    for attribute in ("criticality", "windows"):
        value = db.execute(
            f"SELECT h.request -> :field {LATEST_REQUEST}",
            {
                "deployment": deployment_id,
                "operation": "change",
                "field": f"$.{attribute}",
                "day": day,
                "knowledge": knowledge,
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
    filters = [timeline.period_conditions("e"), *conditions]
    if "ecosystem" in parameters:
        filters.append("e.ecosystem = :ecosystem")
    return db.execute(
        f"""WITH page AS MATERIALIZED (
            SELECT e.deployment_id, e.advisory_id, e.ecosystem, e.opened_day
            FROM exposure_periods AS e WHERE {" AND ".join(filters)}
            ORDER BY e.deployment_id, e.advisory_id LIMIT :count
        )
        SELECT e.deployment_id, e.advisory_id, e.ecosystem, a.package, e.opened_day,
               ({SEVERITY_AT_DAY}), COALESCE(({EXPLOITED_AT_DAY}), 0),
               (SELECT until_day FROM acceptances {COVERING_ACCEPTANCES}
                AND deployment_id = e.deployment_id AND advisory_id = e.advisory_id
                ORDER BY length(until_day) DESC, until_day DESC LIMIT 1) AS accepted_until
        FROM page AS e JOIN advisories AS a USING (advisory_id)
        ORDER BY e.deployment_id, e.advisory_id""",
        parameters,
    ).fetchall()


def retroactive_scope(db, day, original, knowledge):
    if knowledge == original:
        return [], []
    parameters = {"day": str(day), "original": original, "knowledge": knowledge}
    deployments = [
        row[0]
        for row in db.execute(
            """SELECT DISTINCT deployment_id FROM late_scans
           WHERE sequence > :original AND sequence <= :knowledge
             AND (length(day), day) <= (length(:day), :day)""",
            parameters,
        )
    ]
    advisories = [
        row[0]
        for row in db.execute(
            """SELECT advisory_id FROM advisories
           WHERE exploited_sequence > :original AND exploited_sequence <= :knowledge
             AND (length(exploited_day), exploited_day) <= (length(:day), :day)""",
            parameters,
        )
    ]
    return deployments, advisories


def exposure_totals(db, day, knowledge, *, accepted_only=False, scope=None):
    """Aggregate historical risk from effective intervals."""
    criticality = LATEST_REQUEST.replace(":deployment", "d.deployment_id")
    if accepted_only:
        from_clause = """covering AS c CROSS JOIN exposure_periods AS e
            ON e.deployment_id = c.deployment_id AND e.advisory_id = c.advisory_id"""
        contributes = "1"
    else:
        from_clause = "affected_periods AS e LEFT JOIN covering AS c USING (deployment_id, advisory_id)"
        contributes = "c.advisory_id IS NULL"
    # Compare decimal day text to retain exact arithmetic beyond SQLite's integer range.
    sql = f"""
        WITH affected_deployments AS MATERIALIZED (SELECT value AS deployment_id FROM json_each(:deployments)),
        affected_periods AS (
            SELECT e.* FROM affected_deployments AS changed CROSS JOIN exposure_periods AS e
            ON e.deployment_id = changed.deployment_id
            UNION ALL
            SELECT e.* FROM json_each(:advisories) AS changed CROSS JOIN deployments AS d
            CROSS JOIN exposure_periods AS e ON e.advisory_id = changed.value AND e.deployment_id = d.deployment_id
            WHERE d.deployment_id NOT IN (SELECT deployment_id FROM affected_deployments)
        ), advisory_facts AS MATERIALIZED (
            SELECT advisory_id, ({SEVERITY_AT_DAY}) AS severity,
                   COALESCE(({EXPLOITED_AT_DAY}), 0) AS exploited
            FROM advisories AS a
        ), deployment_facts AS MATERIALIZED (
            SELECT d.deployment_id,
                   COALESCE((SELECT h.request ->> '$.criticality' {criticality}),
                            d.initial_criticality) AS criticality
            FROM deployments AS d
        ), covering AS MATERIALIZED (
            SELECT DISTINCT deployment_id, advisory_id FROM acceptances {COVERING_ACCEPTANCES}
        ), exposures AS (
            SELECT severity, exploited, criticality, ({contributes}) AS contributes,
                   CASE WHEN severity >= 90 THEN :threshold_7
                        WHEN severity >= 70 THEN :threshold_30
                        WHEN severity >= 40 THEN :threshold_90 ELSE :threshold_180 END AS threshold,
                   e.opened_day
            FROM {from_clause}
            JOIN advisory_facts AS a ON a.advisory_id = e.advisory_id
            JOIN deployment_facts AS d ON d.deployment_id = e.deployment_id
            WHERE {timeline.period_conditions("e")}
        ), weights AS (
            SELECT exploited, contributes, criticality * severity * (1 + 9 * exploited) AS weight,
                   (length(opened_day), opened_day) < (length(threshold), threshold) AS overdue
            FROM exposures
        )
        SELECT COUNT(*) AS open_exposures, COALESCE(SUM(overdue * contributes), 0) AS overdue,
               COALESCE(SUM(exploited), 0) AS exploited_open,
               COALESCE(SUM(weight * (1 + 4 * overdue) * contributes), 0) AS risk
        FROM weights
    """
    deployments, advisories = scope if scope is not None else ([], [])
    return db.execute(
        sql,
        {
            "day": str(day),
            "knowledge": knowledge,
            "operation": "change",
            "field": "$.criticality",
            "deployments": json_text(deployments),
            "advisories": json_text(advisories),
            **{
                f"threshold_{days}": str(max(day - days, 0))
                for days in (7, 30, 90, 180)
            },
        },
    ).fetchone()


def archive_risk(db, day):
    db.execute(
        """INSERT INTO risk_history
           SELECT ?, json_group_array(json_array(fix_by, open_count, exploited_count, weighted_risk))
           FROM risk_by_due_date""",
        (str(day),),
    )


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
