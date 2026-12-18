"""Read deployment and exposure history at the end of a requested day."""

import json

from validation import invalid, package_ecosystem

SCHEMA = """
CREATE INDEX IF NOT EXISTS history_by_deployment_day ON history (
    deployment_id, operation, length(request -> '$.day'), (request -> '$.day'), sequence
);
CREATE INDEX IF NOT EXISTS closed_by_deployment_advisory
    ON closed_exposures (deployment_id, advisory_id);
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
    for field in ("criticality", "windows"):
        value = db.execute(
            f"SELECT h.request -> :field {LATEST_REQUEST}",
            {
                "deployment": deployment_id,
                "operation": "change",
                "field": f"$.{field}",
                "day": day,
            },
        ).fetchone()
        result[field] = (
            deployment[f"initial_{field}"]
            if value is None
            else int(value[0])
            if field == "criticality"
            else value[0]
        )
    return result, packages


def exposure_rows(db, conditions, parameters):
    select = f"""SELECT e.deployment_id, e.advisory_id, a.ecosystem, a.package,
                         e.opened_day, e.fix_by, ({EXPLOITED_AT_DAY}) AS exploited"""
    where = " AND ".join((OPEN_AT_DAY, *conditions))
    return db.execute(
        f"""
        {select} FROM open_exposures AS e JOIN advisories AS a USING (advisory_id)
        WHERE {where}
        UNION ALL
        {select} FROM closed_exposures AS e JOIN advisories AS a USING (advisory_id)
        WHERE {where} AND {CLOSED_AFTER_DAY}
        ORDER BY deployment_id, advisory_id LIMIT :count
        """,
        parameters,
    ).fetchall()


def archive_risk(db, day):
    db.execute(
        """INSERT INTO risk_history
           SELECT ?, json_group_array(json_array(fix_by, open_count, exploited_count, weighted_risk))
           FROM risk_by_due_date""",
        (str(day),),
    )


def risk_buckets(db, day):
    saved = db.execute(
        """SELECT buckets FROM risk_history
           WHERE (length(day), day) <= (length(:day), :day)
           ORDER BY length(day) DESC, day DESC LIMIT 1""",
        {"day": day},
    ).fetchone()
    if saved is not None:
        return json.loads(saved[0])

    # Stage 1 transfers contain the event history and exposure intervals, but no daily buckets.
    return db.execute(
        f"""
        WITH criticalities AS MATERIALIZED (
            SELECT d.deployment_id,
                   COALESCE((SELECT h.request ->> '$.criticality'
                             FROM history AS h
                             WHERE h.deployment_id = d.deployment_id AND h.operation = 'change'
                               AND (length(h.request -> '$.day'), (h.request -> '$.day')) <= (length(:day), :day)
                               AND (h.request -> '$.criticality') IS NOT NULL
                             ORDER BY length(h.request -> '$.day') DESC, (h.request -> '$.day') DESC, h.sequence DESC
                             LIMIT 1), d.initial_criticality) AS criticality
            FROM deployments AS d
        ), exposure_intervals AS (
            SELECT e.deployment_id, e.advisory_id, e.fix_by FROM open_exposures AS e WHERE {OPEN_AT_DAY}
            UNION ALL
            SELECT e.deployment_id, e.advisory_id, e.fix_by FROM closed_exposures AS e
            WHERE {OPEN_AT_DAY} AND {CLOSED_AFTER_DAY}
        )
        SELECT fix_by, COUNT(*), SUM(exploited), SUM(criticality * severity * (1 + 9 * exploited))
        FROM (
            SELECT e.fix_by, c.criticality, a.severity, ({EXPLOITED_AT_DAY}) AS exploited
            FROM exposure_intervals AS e JOIN advisories AS a USING (advisory_id)
            JOIN criticalities AS c USING (deployment_id)
        )
        GROUP BY fix_by
        """,
        {"day": day},
    ).fetchall()
