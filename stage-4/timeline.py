"""Effective exposure intervals and the accepted order of new information."""

import json
from collections import defaultdict
from heapq import merge
from itertools import chain

from validation import affected, invalid, package_ecosystem

SCHEMA = """
CREATE TABLE IF NOT EXISTS accepted_order (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    sequence INTEGER NOT NULL,
    scan_floor TEXT NOT NULL,
    known_floor TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS knowledge_boundaries (
    sequence INTEGER PRIMARY KEY, day TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS knowledge_by_day ON knowledge_boundaries (length(day), day);
CREATE TABLE IF NOT EXISTS late_scans (
    sequence INTEGER PRIMARY KEY, day TEXT NOT NULL,
    deployment_id TEXT NOT NULL REFERENCES deployments
) STRICT;
CREATE TABLE IF NOT EXISTS advisory_revisions (
    advisory_id TEXT NOT NULL REFERENCES advisories,
    sequence INTEGER NOT NULL,
    day TEXT NOT NULL,
    ranges TEXT NOT NULL CHECK (json_valid(ranges)),
    severity INTEGER NOT NULL CHECK (severity BETWEEN 0 AND 100),
    PRIMARY KEY (advisory_id, sequence)
) STRICT, WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS exposure_periods (
    deployment_id TEXT NOT NULL REFERENCES deployments,
    advisory_id TEXT NOT NULL REFERENCES advisories,
    ecosystem TEXT NOT NULL,
    opened_day TEXT NOT NULL,
    closed_day TEXT,
    seen_from INTEGER NOT NULL,
    seen_until INTEGER,
    close_seen_from INTEGER,
    PRIMARY KEY (deployment_id, advisory_id, seen_from, opened_day)
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS active_periods_by_advisory ON exposure_periods (advisory_id)
    WHERE closed_day IS NULL AND seen_until IS NULL;
CREATE TABLE IF NOT EXISTS acceptances (
    sequence INTEGER PRIMARY KEY,
    deployment_id TEXT NOT NULL REFERENCES deployments,
    advisory_id TEXT NOT NULL REFERENCES advisories,
    from_day TEXT NOT NULL,
    until_day TEXT NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS acceptances_by_pair ON acceptances (deployment_id, advisory_id);
CREATE TABLE IF NOT EXISTS latest_acceptances (
    deployment_id TEXT NOT NULL REFERENCES deployments,
    advisory_id TEXT NOT NULL REFERENCES advisories,
    until_day TEXT NOT NULL,
    PRIMARY KEY (deployment_id, advisory_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS acceptances_by_expiry ON latest_acceptances (length(until_day), until_day);
"""


def sequence(db):
    return db.execute(
        "SELECT sequence FROM accepted_order WHERE singleton = 1"
    ).fetchone()[0]


def scan_floor(db):
    return int(
        db.execute(
            "SELECT scan_floor FROM accepted_order WHERE singleton = 1"
        ).fetchone()[0]
    )


def record_accepted_order(db, day, current):
    accepted = db.execute(
        "UPDATE accepted_order SET sequence = sequence + 1 WHERE singleton = 1 RETURNING sequence"
    ).fetchone()[0]
    if day > current:
        db.execute(
            "INSERT INTO knowledge_boundaries VALUES (?, ?)", (accepted, str(day))
        )


def cutoff(db, known, as_of, current):
    if known is None:
        return sequence(db)
    floor = int(
        db.execute(
            "SELECT known_floor FROM accepted_order WHERE singleton = 1"
        ).fetchone()[0]
    )
    if as_of is None or not max(floor, as_of) <= known <= current:
        invalid("known is outside the available knowledge for as_of.")
    return end_of_day_cutoff(db, known)


def end_of_day_cutoff(db, known):
    day = str(known)
    boundary = db.execute(
        """SELECT sequence FROM knowledge_boundaries
           WHERE (length(day), day) > (length(:known), :known)
           ORDER BY length(day), day LIMIT 1""",
        {"known": day},
    ).fetchone()
    return sequence(db) if boundary is None else boundary[0] - 1


def write_revision(db, advisory, day, ranges, severity):
    db.execute(
        "INSERT INTO advisory_revisions VALUES (?, ?, ?, ?, ?)",
        (advisory, sequence(db), str(day), ranges, severity),
    )


def start_periods(db, rows, accepted):
    if rows:
        placeholders = ",".join(["(?, ?, ?, ?, NULL, ?, NULL, NULL)"] * len(rows))
        additions = (
            (deployment, advisory, ecosystem, opened, accepted)
            for deployment, advisory, opened, _, ecosystem in rows
        )
        db.execute(
            f"INSERT INTO exposure_periods VALUES {placeholders}",
            tuple(chain.from_iterable(additions)),
        )


def end_periods(db, selector, parameters, day):
    db.execute(
        f"""UPDATE exposure_periods SET closed_day = ?
            {selector} AND closed_day IS NULL AND seen_until IS NULL""",
        (day, *parameters),
    )


def period_conditions(alias):
    return f"""(length({alias}.opened_day), {alias}.opened_day) <= (length(:day), :day)
        AND ({alias}.closed_day IS NULL
             OR {alias}.close_seen_from > :knowledge
             OR (length({alias}.closed_day), {alias}.closed_day) > (length(:day), :day))
        AND {alias}.seen_from <= :knowledge
        AND ({alias}.seen_until IS NULL OR {alias}.seen_until > :knowledge)"""


def current_acceptances(db, day):
    return {
        (deployment, advisory): int(until)
        for deployment, advisory, until in db.execute(
            """SELECT deployment_id, advisory_id, until_day FROM latest_acceptances
           WHERE length(until_day) >= length(:day)
             AND (length(until_day), until_day) >= (length(:day), :day)""",
            {"day": str(day)},
        )
    }


def record_acceptance(db, deployment, advisory, day, until):
    db.execute(
        "INSERT INTO acceptances VALUES (?, ?, ?, ?, ?)",
        (sequence(db), deployment, advisory, str(day), str(until)),
    )
    db.execute(
        """INSERT INTO latest_acceptances VALUES (?, ?, ?)
           ON CONFLICT (deployment_id, advisory_id) DO UPDATE SET until_day = excluded.until_day
           WHERE (length(excluded.until_day), excluded.until_day) > (length(until_day), until_day)""",
        (deployment, advisory, str(until)),
    )


def rebuild_acceptances(db):
    db.execute(
        """INSERT INTO latest_acceptances
           SELECT deployment_id, advisory_id, until_day FROM (
               SELECT deployment_id, advisory_id, until_day,
                      ROW_NUMBER() OVER (PARTITION BY deployment_id, advisory_id
                          ORDER BY length(until_day) DESC, until_day DESC) AS rank
               FROM acceptances
           ) WHERE rank = 1"""
    )


Package = tuple[str, str]
Moment = tuple[int, int, int]
Interval = tuple[str, str | None]


def future_scans(db, deployment, day):
    for local_order, accepted, encoded in db.execute(
        """SELECT sequence, accepted_sequence, request FROM history
           WHERE deployment_id = :deployment AND operation = 'scan'
             AND (length(request -> '$.day'), (request -> '$.day')) > (length(:day), :day)
           ORDER BY length(request -> '$.day'), (request -> '$.day'), sequence""",
        {"deployment": deployment, "day": str(day)},
    ):
        request = json.loads(encoded)
        yield (
            (request["day"], accepted, local_order),
            {
                (package_ecosystem(row), row["package"]): row["version"]
                for row in request["packages"]
            },
        )


def package_transitions(day, accepted, previous, incoming, future):
    packages = {
        key
        for key in previous.keys() | incoming.keys()
        if previous.get(key) != incoming.get(key)
    }
    transitions: dict[Package, list[tuple[Moment, str | None]]] = {
        key: [((day, accepted, 0), incoming.get(key))] for key in packages
    }
    previous = incoming
    for moment, current in future:
        for key in packages:
            if previous.get(key) != current.get(key):
                transitions[key].append((moment, current.get(key)))
        previous = current
    return transitions


def effective_intervals(ecosystem, versions, revisions, opened, ranges):
    events = merge(
        ((moment, 0, version) for moment, version in versions),
        ((moment, 1, value) for moment, value in revisions),
    )
    intervals: list[Interval] = []
    version = None
    for (day, _, _), kind, value in events:
        if kind == 0:
            version = value
        else:
            ranges = value
        exposed = (
            version is not None
            and ranges is not None
            and affected(ecosystem, version, ranges)
        )
        if exposed and opened is None:
            opened = str(day)
        elif not exposed and opened is not None:
            if opened != str(day):
                intervals.append((opened, str(day)))
            opened = None
    if opened is not None:
        intervals.append((opened, None))
    return intervals


def replace_periods(db, deployment, day, transitions, accepted):
    current: dict[str, tuple[str, str | None, int, bool]] = {}
    filters = ",".join("(?, ?)" for _ in transitions)
    candidates = db.execute(
        f"""WITH packages (ecosystem, package) AS (VALUES {filters})
            SELECT a.advisory_id, a.ecosystem, a.package, a.severity, a.exploited_day IS NOT NULL
            FROM packages JOIN advisories AS a USING (ecosystem, package)""",
        tuple(part for key in transitions for part in key),
    ).fetchall()
    if not candidates:
        return current
    ids = {row[0] for row in candidates}
    placeholders = ",".join("?" for _ in ids)
    revisions_by_advisory: defaultdict[str, list[tuple[Moment, str]]] = defaultdict(
        list
    )
    for advisory, sequence, revised, ranges in db.execute(
        f"""SELECT advisory_id, sequence, day, ranges FROM advisory_revisions
            WHERE advisory_id IN ({placeholders}) ORDER BY advisory_id, sequence""",
        tuple(ids),
    ):
        revisions_by_advisory[advisory].append(((int(revised), sequence, 0), ranges))

    day_text = str(day)
    existing: defaultdict[str, dict[Interval, int]] = defaultdict(dict)
    for advisory, opened, closed, recorded in db.execute(
        """SELECT advisory_id, opened_day, closed_day, seen_from FROM exposure_periods
           WHERE deployment_id = :deployment AND seen_until IS NULL
             AND (closed_day IS NULL OR (length(closed_day), closed_day) > (length(:day), :day))
             AND (closed_day IS NULL OR closed_day != opened_day)""",
        {"deployment": deployment, "day": day_text},
    ):
        if advisory in ids:
            existing[advisory][opened, closed] = recorded
    new_rows: list[tuple[str, str, str, str, str | None, int]] = []
    superseded_rows: list[tuple[int, str, str, int, str]] = []
    closed_rows: list[tuple[str, int, str, str, int, str]] = []
    for advisory, ecosystem, package, severity, exploited in candidates:
        previous = existing[advisory]
        opened = next(
            (
                start
                for start, _ in previous
                if (len(start), start) <= (len(day_text), day_text)
            ),
            None,
        )
        ranges, revisions = None, []
        for moment, value in revisions_by_advisory[advisory]:
            if moment[0] <= day:
                ranges = value
            else:
                revisions.append((moment, value))
        intervals = effective_intervals(
            ecosystem, transitions[(ecosystem, package)], revisions, opened, ranges
        )
        current[advisory] = (
            ecosystem,
            next((start for start, end in intervals if end is None), None),
            severity,
            exploited,
        )
        for interval in intervals:
            start, end = interval
            if interval in previous:
                del previous[interval]
            elif end is not None and (start, None) in previous:
                recorded = previous.pop((start, None))
                closed_rows.append(
                    (end, accepted, deployment, advisory, recorded, start)
                )
            else:
                new_rows.append((deployment, advisory, ecosystem, *interval, accepted))
        superseded_rows.extend(
            (accepted, deployment, advisory, recorded, opened)
            for (opened, _), recorded in previous.items()
        )
    db.executemany(
        "INSERT INTO exposure_periods VALUES (?, ?, ?, ?, ?, ?, NULL, NULL)", new_rows
    )
    # An existing open interval can gain a closing day while remaining open in earlier knowledge.
    db.executemany(
        """UPDATE exposure_periods SET closed_day = ?, close_seen_from = ?
           WHERE deployment_id = ? AND advisory_id = ? AND seen_from = ? AND opened_day = ?""",
        closed_rows,
    )
    db.executemany(
        """UPDATE exposure_periods SET seen_until = ?
           WHERE deployment_id = ? AND advisory_id = ? AND seen_from = ? AND opened_day = ?""",
        superseded_rows,
    )
    return current
