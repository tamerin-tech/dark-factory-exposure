"""Effective exposure intervals and the accepted order of new information."""

import json
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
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
CREATE INDEX IF NOT EXISTS advisory_revisions_by_day ON advisory_revisions (length(day), day);
CREATE TABLE IF NOT EXISTS exposure_periods (
    deployment_id TEXT NOT NULL,
    advisory_id TEXT NOT NULL,
    ecosystem TEXT NOT NULL,
    opened_day TEXT NOT NULL,
    closed_day TEXT,
    seen_from INTEGER NOT NULL,
    seen_until INTEGER,
    close_seen_from INTEGER,
    PRIMARY KEY (deployment_id, advisory_id, seen_from, opened_day)
) STRICT, WITHOUT ROWID;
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
    invalidate_repair_catalog()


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


RepairCatalog = tuple[
    list[tuple[str, str, str, int, bool, str | None]],
    set[str],
    dict[str, list[tuple[Moment, str]]],
]
_repair_catalog: ContextVar[
    dict[tuple[int, frozenset[Package]], RepairCatalog] | None
] = ContextVar("late_scan_advisories", default=None)


@contextmanager
def repair_batch():
    scope = _repair_catalog.set({})
    try:
        yield
    finally:
        _repair_catalog.reset(scope)


def invalidate_repair_catalog():
    cached = _repair_catalog.get()
    if cached is not None:
        cached.clear()


def read_repair_catalog(db, day, packages):
    cached = _repair_catalog.get()
    key = day, frozenset(packages)
    if cached is not None and key in cached:
        return cached[key]
    filters = ",".join("(?, ?)" for _ in packages)
    day_text = str(day)
    cursor = db.cursor()
    cursor.row_factory = None
    candidates = cursor.execute(
        f"""WITH boundary (width, value) AS (VALUES (?, ?)),
                  packages (ecosystem, package) AS (VALUES {filters})
            SELECT a.advisory_id, a.ecosystem, a.package, a.severity, a.exploited_day IS NOT NULL,
              CASE
                WHEN (length(a.published_day), a.published_day) > (b.width, b.value) THEN NULL
                WHEN (length(a.withdrawn_day), a.withdrawn_day) <= (b.width, b.value) THEN '[]'
                WHEN a.amended_day IS NULL OR (length(a.amended_day), a.amended_day) <= (b.width, b.value)
                    THEN a.ranges
                ELSE (SELECT ranges FROM advisory_revisions AS revision
                      WHERE revision.advisory_id = a.advisory_id
                        AND (length(revision.day), revision.day) <= (b.width, b.value)
                      ORDER BY revision.sequence DESC LIMIT 1)
              END
            FROM packages JOIN advisories AS a USING (ecosystem, package) CROSS JOIN boundary AS b""",
        (len(day_text), day_text, *chain.from_iterable(packages)),
    ).fetchall()
    ids = {row[0] for row in candidates}
    if not ids:
        return candidates, ids, {}
    placeholders = ",".join("?" for _ in ids)
    revisions_by_advisory: defaultdict[str, list[tuple[Moment, str]]] = defaultdict(
        list
    )
    for advisory, sequence, revised, ranges in cursor.execute(
        f"""SELECT advisory_id, sequence, day, ranges FROM advisory_revisions
            INDEXED BY advisory_revisions_by_day
            WHERE advisory_id IN ({placeholders}) AND (length(day), day) > (length(?), ?)
            ORDER BY advisory_id, sequence""",
        (*ids, day_text, day_text),
    ):
        revisions_by_advisory[advisory].append(((int(revised), sequence, 0), ranges))
    result = candidates, ids, revisions_by_advisory
    if cached is not None:
        cached.clear()
        cached[key] = result
    return result


def replace_periods(db, deployment, day, transitions, accepted):
    current: dict[str, tuple[str, str | None, str | None, int, bool]] = {}
    candidates, ids, revisions_by_advisory = read_repair_catalog(db, day, transitions)
    if not candidates:
        return current, False
    day_text = str(day)
    cursor = db.cursor()
    cursor.row_factory = None
    existing: defaultdict[str, dict[Interval, int]] = defaultdict(dict)
    open_at_start: dict[str, str] = {}
    open_now: dict[str, str] = {}
    start_key = len(day_text), day_text
    for advisory, opened, closed, recorded in cursor.execute(
        """SELECT advisory_id, opened_day, closed_day, seen_from FROM exposure_periods
           WHERE deployment_id = :deployment AND seen_until IS NULL
             AND (closed_day IS NULL OR (length(closed_day), closed_day) > (length(:day), :day))
             AND (closed_day IS NULL OR closed_day != opened_day)""",
        {"deployment": deployment, "day": day_text},
    ):
        if advisory in ids:
            existing[advisory][opened, closed] = recorded
            if (len(opened), opened) <= start_key:
                open_at_start[advisory] = opened
            if closed is None:
                open_now[advisory] = opened

    new_periods: defaultdict[Interval, list[str]] = defaultdict(list)
    changes: list[tuple[str, int, str, str | None]] = []
    shared_intervals: dict[tuple[Package, str | None, str | None], list[Interval]] = {}
    for advisory, ecosystem, package, severity, exploited, ranges in candidates:
        previous = existing[advisory]
        opened = open_at_start.get(advisory)
        key = ecosystem, package
        revisions = revisions_by_advisory.get(advisory, [])
        cache_key = key, opened, ranges
        intervals = shared_intervals.get(cache_key) if not revisions else None
        if intervals is None:
            intervals = effective_intervals(
                ecosystem, transitions[key], revisions, opened, ranges
            )
            if not revisions:
                shared_intervals[cache_key] = intervals
        before = open_now.get(advisory)
        after = intervals[-1][0] if intervals and intervals[-1][1] is None else None
        if before != after:
            current[advisory] = ecosystem, before, after, severity, exploited
        for interval in intervals:
            start, end = interval
            if interval in previous:
                del previous[interval]
            elif end is not None and (start, None) in previous:
                recorded = previous.pop((start, None))
                changes.append((advisory, recorded, start, end))
            else:
                new_periods[interval].append(advisory)
        for (opened, _), recorded in previous.items():
            changes.append((advisory, recorded, opened, None))

    for (opened, closed), advisories in new_periods.items():
        filters = ",".join("?" for _ in advisories)
        db.execute(
            f"""INSERT INTO exposure_periods
                SELECT ?, advisory_id, ecosystem, ?, ?, ?, NULL, NULL
                FROM advisories WHERE advisory_id IN ({filters})""",
            (deployment, opened, closed, accepted, *advisories),
        )
    # Join on the full period identity so different publication sequences can be updated together.
    # A closing correction preserves the earlier open view. A replacement ends that row's visibility.
    for offset in range(0, len(changes), 600):
        group = changes[offset : offset + 600]
        placeholders = ",".join(["(?, ?, ?, ?)"] * len(group))
        db.execute(
            f"""WITH revisions (advisory, recorded, opened, closed) AS (VALUES {placeholders})
                UPDATE exposure_periods AS e
                SET closed_day = COALESCE(revisions.closed, e.closed_day),
                    close_seen_from = CASE WHEN revisions.closed IS NULL THEN e.close_seen_from ELSE ? END,
                    seen_until = CASE WHEN revisions.closed IS NULL THEN ? ELSE e.seen_until END
                FROM revisions
                WHERE e.deployment_id = ? AND e.advisory_id = revisions.advisory
                  AND e.seen_from = revisions.recorded AND e.opened_day = revisions.opened""",
            (*chain.from_iterable(group), accepted, accepted, deployment),
        )
    return current, bool(new_periods or changes)
