"""Durable exposure state, transaction boundaries and planner snapshots."""

import base64
import hashlib
import hmac
import json
import sqlite3
import zlib
from collections import OrderedDict, defaultdict
from collections.abc import Callable
from concurrent.futures import Future
from contextlib import contextmanager
from functools import cache
from itertools import chain
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Lock, Semaphore, Thread
from time import monotonic
from typing import Any

import historical
import provenance
import timeline
from validation import (
    affected,
    canonical_version,
    conflict,
    invalid,
    json_text,
    not_found,
    package_ecosystem,
)

SCHEMA = (
    """
CREATE TABLE IF NOT EXISTS clock (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    day TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS state_generation (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    generation INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS teams (team_id TEXT PRIMARY KEY) STRICT;
CREATE TABLE IF NOT EXISTS callers (
    fingerprint TEXT PRIMARY KEY,
    role TEXT NOT NULL CHECK (role IN ('feed', 'scanner', 'ops', 'team')),
    subject TEXT NOT NULL,
    issued_day TEXT NOT NULL,
    retired_day TEXT
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS active_caller ON callers (role, subject) WHERE retired_day IS NULL;
CREATE TABLE IF NOT EXISTS deployments (
    deployment_id TEXT PRIMARY KEY,
    team_id TEXT NOT NULL REFERENCES teams,
    criticality INTEGER NOT NULL CHECK (criticality BETWEEN 1 AND 5),
    windows TEXT NOT NULL CHECK (json_valid(windows)),
    last_scan_day TEXT,
    initial_criticality INTEGER NOT NULL CHECK (initial_criticality BETWEEN 1 AND 5),
    initial_windows TEXT NOT NULL CHECK (json_valid(initial_windows))
) STRICT;
CREATE INDEX IF NOT EXISTS deployments_by_team ON deployments (team_id, deployment_id);
CREATE TABLE IF NOT EXISTS releases (
    ecosystem TEXT NOT NULL CHECK (ecosystem IN ('plain', 'wren', 'heron', 'crane')),
    package TEXT NOT NULL,
    version_identity TEXT NOT NULL,
    version TEXT NOT NULL,
    day TEXT NOT NULL,
    yanked_day TEXT,
    requires TEXT NOT NULL CHECK (json_valid(requires) AND json_type(requires) = 'array'),
    PRIMARY KEY (ecosystem, package, version_identity)
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS releases_with_requirements
    ON releases (ecosystem, package, version_identity) WHERE requires <> '[]';
CREATE TABLE IF NOT EXISTS running (
    deployment_id TEXT NOT NULL REFERENCES deployments,
    ecosystem TEXT NOT NULL,
    package TEXT NOT NULL,
    version_identity TEXT NOT NULL,
    version TEXT NOT NULL,
    PRIMARY KEY (deployment_id, ecosystem, package),
    FOREIGN KEY (ecosystem, package, version_identity) REFERENCES releases
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS running_by_package ON running (ecosystem, package, deployment_id);
CREATE TABLE IF NOT EXISTS advisories (
    advisory_id TEXT PRIMARY KEY,
    ecosystem TEXT NOT NULL CHECK (ecosystem IN ('plain', 'wren', 'heron', 'crane')),
    package TEXT NOT NULL,
    ranges TEXT NOT NULL CHECK (json_valid(ranges)),
    severity INTEGER NOT NULL CHECK (severity BETWEEN 0 AND 100),
    likelihood INTEGER NOT NULL CHECK (likelihood BETWEEN 0 AND 1000),
    published_day TEXT NOT NULL,
    exploited_day TEXT,
    amended_day TEXT,
    withdrawn_day TEXT,
    exploited_observed_day TEXT,
    exploited_sequence INTEGER
) STRICT;
CREATE INDEX IF NOT EXISTS advisories_by_package ON advisories (ecosystem, package);
CREATE TABLE IF NOT EXISTS open_exposures (
    deployment_id TEXT NOT NULL,
    advisory_id TEXT NOT NULL,
    opened_day TEXT NOT NULL,
    fix_by TEXT NOT NULL,
    ecosystem TEXT NOT NULL CHECK (ecosystem IN ('plain', 'wren', 'heron', 'crane')),
    PRIMARY KEY (deployment_id, advisory_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS open_by_ecosystem ON open_exposures (ecosystem, deployment_id, advisory_id);
CREATE TABLE IF NOT EXISTS risk_by_due_date (
    fix_by TEXT PRIMARY KEY,
    open_count INTEGER NOT NULL,
    exploited_count INTEGER NOT NULL,
    weighted_risk INTEGER NOT NULL
) STRICT, WITHOUT ROWID;
DROP TRIGGER IF EXISTS risk_add_open;
DROP TRIGGER IF EXISTS risk_remove_open;
CREATE TRIGGER IF NOT EXISTS risk_mark_exploited AFTER UPDATE OF exploited_day ON advisories
WHEN OLD.exploited_day IS NULL AND NEW.exploited_day IS NOT NULL BEGIN
    UPDATE risk_by_due_date
    SET exploited_count = exploited_count + changes.count, weighted_risk = weighted_risk + changes.bonus
    FROM (
        SELECT e.fix_by, COUNT(*) AS count, 9 * NEW.severity * SUM(d.criticality) AS bonus
        FROM deployments AS d CROSS JOIN open_exposures AS e
             ON e.deployment_id = d.deployment_id AND e.advisory_id = NEW.advisory_id
        GROUP BY e.fix_by
    ) AS changes
    WHERE risk_by_due_date.fix_by = changes.fix_by;
END;
CREATE TRIGGER IF NOT EXISTS risk_change_criticality AFTER UPDATE OF criticality ON deployments
WHEN NEW.criticality <> OLD.criticality BEGIN
    UPDATE risk_by_due_date SET weighted_risk = weighted_risk + changes.delta
    FROM (
        SELECT e.fix_by, (NEW.criticality - OLD.criticality) *
               SUM(a.severity * (1 + 9 * (a.exploited_day IS NOT NULL))) AS delta
        FROM open_exposures AS e JOIN advisories AS a USING (advisory_id)
        WHERE e.deployment_id = NEW.deployment_id GROUP BY e.fix_by
    ) AS changes
    WHERE risk_by_due_date.fix_by = changes.fix_by;
END;
CREATE TABLE IF NOT EXISTS history (
    sequence INTEGER PRIMARY KEY,
    deployment_id TEXT NOT NULL REFERENCES deployments,
    operation TEXT NOT NULL CHECK (operation IN ('scan', 'change')),
    request TEXT NOT NULL CHECK (json_valid(request)),
    accepted_sequence INTEGER NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS freezes (
    sequence INTEGER PRIMARY KEY,
    deployment_id TEXT NOT NULL REFERENCES deployments,
    from_day TEXT NOT NULL,
    until_day TEXT NOT NULL,
    day TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS plans (
    day TEXT PRIMARY KEY,
    slots INTEGER NOT NULL CHECK (slots BETWEEN 0 AND 1000),
    upgrades TEXT NOT NULL CHECK (json_valid(upgrades))
) STRICT;
CREATE TABLE IF NOT EXISTS responses (
    role TEXT NOT NULL,
    subject TEXT NOT NULL,
    request_key TEXT NOT NULL,
    path TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status INTEGER NOT NULL CHECK (status BETWEEN 200 AND 499),
    body TEXT NOT NULL CHECK (json_valid(body)),
    PRIMARY KEY (role, subject, request_key)
) STRICT, WITHOUT ROWID;
"""
    + historical.SCHEMA
    + timeline.SCHEMA
)


STAGE_2_TABLES = {
    "clock": 2,
    "teams": 1,
    "callers": 5,
    "deployments": 7,
    "releases": 6,
    "running": 5,
    "advisories": 8,
    "open_exposures": 5,
    "closed_exposures": 6,
    "history": 4,
    "freezes": 5,
    "plans": 3,
    "responses": 7,
}
STAGE_3_TABLES = {
    **STAGE_2_TABLES,
    "releases": 7,
    "history_bounds": 2,
    "risk_history": 2,
}
TABLES = {
    **{
        name: width
        for name, width in STAGE_3_TABLES.items()
        if name != "closed_exposures"
    },
    "advisories": 12,
    "history": 5,
    "accepted_order": 4,
    "knowledge_boundaries": 2,
    "late_scans": 3,
    "advisory_revisions": 5,
    "exposure_periods": 8,
    "acceptances": 5,
}
STATE_FORMAT = "exposure-stage-4-v1"
STAGE_3_FORMAT = "exposure-stage-3-v1"
STAGE_2_FORMAT = "exposure-stage-2-v1"
LEGACY_FORMAT = "exposure-stage-1-v1"
LEGACY_TABLES = {
    name: {"releases": 3, "running": 3, "advisories": 7, "open_exposures": 4}.get(
        name, width
    )
    for name, width in STAGE_2_TABLES.items()
    if name != "freezes"
}

EXPOSURE_QUERY = """
SELECT e.deployment_id, e.advisory_id, a.ecosystem, a.package, r.version, e.opened_day, e.fix_by,
       a.exploited_day IS NOT NULL AS exploited, c.until_day AS accepted_until
FROM open_exposures AS e
JOIN advisories AS a ON a.advisory_id = e.advisory_id
JOIN running AS r ON r.deployment_id = e.deployment_id AND r.ecosystem = a.ecosystem AND r.package = a.package
LEFT JOIN latest_acceptances AS c ON c.deployment_id = e.deployment_id AND c.advisory_id = e.advisory_id
    AND (length(c.until_day), c.until_day) >= (length(:day), :day)
"""


def fingerprint(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class Store:
    def __init__(self, path):
        self.path = str(path)
        self.write_lock = Lock()
        self.read_slots = Semaphore(2)
        self.submit_lock = Lock()
        self.closed = False
        self.pending: Queue[tuple[Callable, Future] | None] = Queue()
        self.export_lock = Lock()
        self.export_cache: tuple[int, bytes] | None = None
        self.summary_lock = Lock()
        self.summary_cache: OrderedDict[tuple[int, int | None, int | None], Future] = (
            OrderedDict()
        )
        self.checkpoint_needed = Event()
        self.checkpoint_stop = Event()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.anchor = self.connect()
        try:
            self.anchor.execute("PRAGMA journal_mode = WAL")
            self.anchor.executescript(SCHEMA)
            self.anchor.execute("INSERT OR IGNORE INTO clock VALUES (1, '0')")
            self.anchor.execute("INSERT OR IGNORE INTO history_bounds VALUES (1, '0')")
            self.anchor.execute(
                "INSERT OR IGNORE INTO accepted_order VALUES (1, 0, '0', '0')"
            )
            self.anchor.execute("INSERT OR IGNORE INTO state_generation VALUES (1, 0)")
            self.export_queries = {name: self.export_query(name) for name in TABLES}
            if not self.anchor.execute(
                "SELECT 1 FROM risk_by_due_date LIMIT 1"
            ).fetchone():
                rebuild_risk(self.anchor)
        except BaseException:
            self.anchor.close()
            raise
        self.writer = Thread(target=self.run_writer, daemon=True)
        self.checkpointer = Thread(target=self.run_checkpointer, daemon=True)
        self.writer.start()
        self.checkpointer.start()

    def close(self):
        with self.submit_lock:
            if self.closed:
                return
            self.closed = True
            self.pending.put(None)
        self.writer.join()
        self.checkpoint_stop.set()
        self.checkpointer.join()
        self.anchor.close()

    def export_query(self, table):
        columns = ", ".join(
            row["name"] for row in self.anchor.execute(f"PRAGMA table_info({table})")
        )
        return f"SELECT json_group_array(json_array({columns})) FROM {table}"

    def write_request(self, action):
        completed: Future = Future()
        with self.submit_lock:
            if self.closed:
                raise RuntimeError("The state store is closing.")
            self.pending.put((action, completed))
        return completed.result()

    def run_writer(self):
        db = self.connect()
        db.execute("PRAGMA cache_size = -65536")
        db.execute("PRAGMA wal_autocheckpoint = 0")
        try:
            self.drain_writes(db)
        finally:
            db.close()

    def run_checkpointer(self):
        # Full synchronous commits make replies durable. Move WAL copying off the writer.
        db = self.connect()
        try:
            page_size = db.execute("PRAGMA page_size").fetchone()[0]
            wal_limit = 8_000 * page_size
            wal_pressure = 24_000 * page_size
            wal_path = Path(self.path + "-wal")
            while not self.checkpoint_stop.wait(0.35):
                if not self.checkpoint_needed.is_set():
                    continue
                try:
                    size = wal_path.stat().st_size
                    if size < wal_limit:
                        continue
                except FileNotFoundError:
                    continue
                # Write bursts can finish from the durable WAL before copying it to the main file.
                if size < wal_pressure and (
                    self.write_lock.locked() or not self.pending.empty()
                ):
                    continue
                self.checkpoint_needed.clear()
                try:
                    _, frames, copied = db.execute(
                        "PRAGMA wal_checkpoint(PASSIVE)"
                    ).fetchone()
                except sqlite3.OperationalError:
                    self.checkpoint_needed.set()
                else:
                    if copied < frames:
                        self.checkpoint_needed.set()
        finally:
            db.close()

    def drain_writes(self, db):
        stopping = False
        while not stopping:
            first = self.pending.get()
            if first is None:
                break
            batch = [first]
            # Requests arriving alone can begin immediately.
            deadline = monotonic() + (0.008 if not self.pending.empty() else 0)
            for _ in range(49):
                try:
                    entry = self.pending.get(timeout=max(0.0, deadline - monotonic()))
                except Empty:
                    break
                if entry is None:
                    stopping = True
                    break
                batch.append(entry)
            self.write_batch(db, batch)

    def write_batch(self, db, batch):
        outcomes: list[tuple[Any, Exception | None]] = []
        responses: dict[tuple[str, str, str], tuple[str, str, int, bytes]] = {}
        try:
            # Savepoints isolate each request. No reply can leave before the shared commit.
            with self.transaction(write=True, connection=db):
                for action, _ in batch:
                    db.execute("SAVEPOINT request")
                    try:
                        result = action(db, responses)
                    except Exception as error:
                        db.execute("ROLLBACK TO request")
                        outcomes.append((None, error))
                    else:
                        outcomes.append((result, None))
                    db.execute("RELEASE request")
        except Exception as error:
            for _, completed in batch:
                completed.set_exception(error)
        else:
            for (_, completed), (result, failure) in zip(batch, outcomes, strict=True):
                if failure is None:
                    completed.set_result(result)
                else:
                    completed.set_exception(failure)

    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = FULL")
        db.execute("PRAGMA temp_store = MEMORY")
        return db

    @contextmanager
    def transaction(self, write=False, connection=None):
        # Queue local writers instead of sending them through SQLite's busy backoff.
        with self.write_lock if write else self.read_slots:
            db = self.connect() if connection is None else connection
            try:
                if write and connection is None:
                    db.execute("PRAGMA wal_autocheckpoint = 0")
                    db.execute("PRAGMA cache_size = -65536")
                changes_before = db.total_changes
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
                changed = write and db.total_changes != changes_before
                if changed:
                    db.execute(
                        "UPDATE state_generation SET generation = generation + 1 WHERE singleton = 1"
                    )
                db.commit()
                if changed:
                    self.checkpoint_needed.set()
            except BaseException:
                db.rollback()
                raise
            finally:
                if connection is None:
                    db.close()

    def reset(self, body):
        with self.transaction(write=True) as db:
            clear(db)
            db.execute("INSERT INTO clock VALUES (1, '0')")
            db.execute("INSERT INTO history_bounds VALUES (1, '0')")
            db.execute("INSERT INTO accepted_order VALUES (1, 0, '0', '0')")
            db.executemany(
                "INSERT INTO teams VALUES (?)",
                [(team["team_id"],) for team in body["teams"]],
            )
            callers = [
                (fingerprint(body[f"{role}_token"]), role, "")
                for role in ("feed", "scanner", "ops")
            ]
            callers.extend(
                (fingerprint(team["token"]), "team", team["team_id"])
                for team in body["teams"]
            )
            db.executemany("INSERT INTO callers VALUES (?, ?, ?, '0', NULL)", callers)
            deployments = [
                {
                    "id": entry["deployment_id"],
                    "team": entry["team_id"],
                    "criticality": entry["criticality"],
                    "windows": json_text(entry["windows"]),
                }
                for entry in body["deployments"]
            ]
            db.executemany(
                """INSERT INTO deployments VALUES (:id, :team, :criticality, :windows, NULL, :criticality, :windows)""",
                deployments,
            )

    def export_state(self):
        with self.export_lock:
            with self.transaction() as db:
                generation = db.execute(
                    "SELECT generation FROM state_generation WHERE singleton = 1"
                ).fetchone()[0]
                if self.export_cache is not None and self.export_cache[0] == generation:
                    return self.export_cache[1]
                encoded = bytearray(b"{")
                for index, (name, query) in enumerate(self.export_queries.items()):
                    if index:
                        encoded.extend(b",")
                    encoded.extend(json_text(name).encode("ascii"))
                    encoded.extend(b":")
                    encoded.extend(db.execute(query).fetchone()[0].encode("utf-8"))
                encoded.extend(b"}")
            checksum = hashlib.sha256(encoded).hexdigest()
            packed = base64.b64encode(zlib.compress(encoded, level=1)).decode("ascii")
            snapshot = json_text(
                {"format": STATE_FORMAT, "sha256": checksum, "state": packed}
            ).encode("utf-8")
            self.export_cache = (generation, snapshot)
            return snapshot

    def read_summary(self, db, day, knowledge):
        generation = db.execute(
            "SELECT generation FROM state_generation WHERE singleton = 1"
        ).fetchone()[0]
        key = generation, day, knowledge
        with self.summary_lock:
            existing = self.summary_cache.get(key)
            if existing is not None:
                self.summary_cache.move_to_end(key)
            else:
                pending: Future = Future()
                self.summary_cache[key] = pending
                if len(self.summary_cache) > 128:
                    self.summary_cache.popitem(last=False)
        if existing is not None:
            return existing.result()
        try:
            result = summary(db, day, knowledge)
        except BaseException as error:
            with self.summary_lock:
                self.summary_cache.pop(key, None)
            pending.set_exception(error)
            raise
        pending.set_result(result)
        return result

    def import_state(self, body):
        try:
            state = validated_snapshot(body)
            with self.transaction(write=True) as db:
                clear(db)
                for name, columns in TABLES.items():
                    placeholders = ",".join("?" for _ in range(columns))
                    db.executemany(
                        f"INSERT INTO {name} VALUES ({placeholders})", state[name]
                    )
                rebuild_risk(db)
                timeline.rebuild_acceptances(db)
        except (
            sqlite3.IntegrityError,
            sqlite3.ProgrammingError,
            OverflowError,
            UnicodeError,
            ValueError,
            TypeError,
            KeyError,
            RecursionError,
            zlib.error,
        ):
            invalid("The import document is invalid.")


def validated_snapshot(body):
    if (
        type(body) is not dict
        or body.keys() != {"format", "sha256", "state"}
        or body["format"]
        not in (STATE_FORMAT, STAGE_3_FORMAT, STAGE_2_FORMAT, LEGACY_FORMAT)
    ):
        invalid("The import document has an unsupported format.")
    state, checksum = body["state"], body["sha256"]
    source = body["format"]
    tables = {
        STATE_FORMAT: TABLES,
        STAGE_3_FORMAT: STAGE_3_TABLES,
        STAGE_2_FORMAT: STAGE_2_TABLES,
        LEGACY_FORMAT: LEGACY_TABLES,
    }[source]
    if type(state) is str:
        unpacked = zlib.decompress(base64.b64decode(state, validate=True))
        digest = hashlib.sha256(unpacked).hexdigest()
        state = json.loads(unpacked)
    else:
        digest = fingerprint(json_text(state))
    if type(state) is not dict or state.keys() != tables.keys():
        invalid("The import document is missing state.")
    if (
        type(checksum) is not str
        or not checksum.isascii()
        or not hmac.compare_digest(checksum, digest)
    ):
        invalid("The import document checksum is invalid.")
    for name, columns in tables.items():
        rows = state[name]
        if type(rows) is not list or any(
            type(row) is not list
            or len(row) != columns
            or any(type(value) not in (str, int, type(None)) for value in row)
            for row in rows
        ):
            invalid("The import document contains invalid state rows.")
    if (
        len(state["clock"]) != 1
        or state["clock"][0][0] != 1
        or not decimal_day(state["clock"][0][1])
    ):
        invalid("The import document contains an invalid day.")
    if source == LEGACY_FORMAT:
        state = migrate_legacy_state(state)
    if source in (LEGACY_FORMAT, STAGE_2_FORMAT):
        state["releases"] = [(*row, "[]") for row in state["releases"]]
        floor = state["clock"][0][1] if source == STAGE_2_FORMAT else "0"
        state["history_bounds"] = [(1, floor)]
        state["risk_history"] = (
            historical.legacy_risk_history(state) if source == LEGACY_FORMAT else []
        )
    if source != STATE_FORMAT:
        state = migrate_timeline(state, source)
    if (
        len(state["history_bounds"]) != 1
        or state["history_bounds"][0][0] != 1
        or not decimal_day(state["history_bounds"][0][1])
        or int(state["history_bounds"][0][1]) > int(state["clock"][0][1])
    ):
        invalid("The import document contains an invalid history floor.")
    order = state["accepted_order"]
    if (
        len(order) != 1
        or order[0][0] != 1
        or type(order[0][1]) is not int
        or order[0][1] < 0
        or any(
            not decimal_day(day) or int(day) > int(state["clock"][0][1])
            for day in order[0][2:]
        )
    ):
        invalid("The import document contains invalid knowledge boundaries.")
    # Exposure rows are derived from known deployments and advisories during normal writes.
    # Check those references explicitly for imported rows before opening a write transaction.
    deployments = {row[0] for row in state["deployments"]}
    advisories = {row[0] for row in state["advisories"]}
    for table in ("open_exposures", "exposure_periods"):
        if any(
            row[0] not in deployments or row[1] not in advisories
            for row in state[table]
        ):
            invalid("The import document contains an unknown exposure reference.")
    return state


def migrate_timeline(state, source):
    highest_day = state["clock"][0][1]
    inherited_floor = highest_day if source == STAGE_3_FORMAT else "0"
    ecosystem_by_advisory = {row[0]: row[1] for row in state["advisories"]}
    state["advisory_revisions"] = [
        (advisory, 0, day, ranges, severity)
        for advisory, _, _, ranges, severity, _, day, _ in state["advisories"]
    ]
    state["advisories"] = [
        (*row, None, None, row[7], 0 if row[7] is not None else None)
        for row in state["advisories"]
    ]
    state["exposure_periods"] = [
        (
            deployment,
            advisory,
            ecosystem_by_advisory[advisory],
            opened,
            closed,
            0,
            None,
            None,
        )
        for _, deployment, advisory, opened, _, closed in state.pop("closed_exposures")
        if opened != closed
    ]
    state["exposure_periods"].extend(
        (deployment, advisory, ecosystem, opened, None, 0, None, None)
        for deployment, advisory, opened, _, ecosystem in state["open_exposures"]
    )
    state["history"] = [(*row, 0) for row in state["history"]]
    state.update(
        accepted_order=[(1, 1, inherited_floor, inherited_floor)],
        knowledge_boundaries=[(1, highest_day)],
        late_scans=[],
        acceptances=[],
    )
    return state


def migrate_legacy_state(state):
    # Completed HTTP bodies retain their original bytes in the responses table.
    return {
        **state,
        "releases": [
            ("plain", package, canonical_version("plain", version), version, day, None)
            for package, version, day in state["releases"]
        ],
        "running": [
            (deployment, "plain", package, canonical_version("plain", version), version)
            for deployment, package, version in state["running"]
        ],
        "advisories": [
            (advisory_id, "plain", *values)
            for advisory_id, *values in state["advisories"]
        ],
        "open_exposures": [(*row, "plain") for row in state["open_exposures"]],
        "freezes": [],
        "plans": [
            (
                day,
                slots,
                json_text(
                    [
                        {**upgrade, "ecosystem": "plain"}
                        for upgrade in json.loads(upgrades)
                    ]
                ),
            )
            for day, slots, upgrades in state["plans"]
        ],
    }


def decimal_day(value):
    return (
        type(value) is str
        and value.isascii()
        and value.isdecimal()
        and (value == "0" or not value.startswith("0"))
    )


def clear(db):
    db.execute("DELETE FROM risk_by_due_date")
    db.execute("DELETE FROM latest_acceptances")
    for name in reversed(TABLES):
        db.execute(f"DELETE FROM {name}")


def rebuild_risk(db):
    db.execute("""
        INSERT INTO risk_by_due_date
        SELECT e.fix_by, COUNT(*), SUM(a.exploited_day IS NOT NULL),
               SUM(d.criticality * a.severity * (1 + 9 * (a.exploited_day IS NOT NULL)))
        FROM open_exposures AS e
        JOIN deployments AS d USING (deployment_id)
        JOIN advisories AS a USING (advisory_id)
        GROUP BY e.fix_by
    """)


def adjust_risk(db, deltas):
    if not deltas:
        return
    placeholders = ",".join(["(?, ?, ?, ?)"] * len(deltas))
    rows = ((fix_by, *delta) for fix_by, delta in deltas.items())
    db.execute(
        f"""
        INSERT INTO risk_by_due_date VALUES {placeholders}
        ON CONFLICT (fix_by) DO UPDATE SET
            open_count = open_count + excluded.open_count,
            exploited_count = exploited_count + excluded.exploited_count,
            weighted_risk = weighted_risk + excluded.weighted_risk
    """,
        tuple(chain.from_iterable(rows)),
    )
    db.execute("DELETE FROM risk_by_due_date WHERE open_count = 0")


def insert_exposures(db, rows, *, update=False):
    if rows:
        placeholders = ",".join(["(?, ?, ?, ?, ?)"] * len(rows))
        on_conflict = (
            """ON CONFLICT (deployment_id, advisory_id) DO UPDATE SET
               opened_day = excluded.opened_day, fix_by = excluded.fix_by"""
            if update
            else ""
        )
        db.execute(
            f"INSERT INTO open_exposures VALUES {placeholders} {on_conflict}",
            tuple(chain.from_iterable(rows)),
        )


def weight_delta(delta, sign, criticality, severity, exploited):
    delta[0] += sign
    delta[1] += sign * exploited
    delta[2] += sign * criticality * severity * (1 + 9 * exploited)


def current_day(db):
    return int(db.execute("SELECT day FROM clock WHERE singleton = 1").fetchone()[0])


def active_caller(db, token):
    return db.execute(
        "SELECT role, subject FROM callers WHERE fingerprint = ? AND retired_day IS NULL",
        (fingerprint(token),),
    ).fetchone()


def rotate(db, body, _resource):
    day = str(body["day"])
    if "team_id" in body:
        subject = body["team_id"]
        if (
            db.execute("SELECT 1 FROM teams WHERE team_id = ?", (subject,)).fetchone()
            is None
        ):
            not_found()
        role = "team"
        target = {"team_id": subject}
    else:
        role, subject = body["role"], ""
        target = {"role": role}
    new_fingerprint = fingerprint(body["token"])
    if db.execute(
        "SELECT 1 FROM callers WHERE fingerprint = ?", (new_fingerprint,)
    ).fetchone():
        conflict("token_taken", "That token is already in use or has been used before.")
    db.execute(
        "UPDATE callers SET retired_day = ? WHERE role = ? AND subject = ? AND retired_day IS NULL",
        (day, role, subject),
    )
    db.execute(
        "INSERT INTO callers VALUES (?, ?, ?, ?, NULL)",
        (new_fingerprint, role, subject, day),
    )
    return 200, {"token": {**target, "day": body["day"]}}


def publish_release(db, body, _resource):
    ecosystem, package, identity = release_identity(body)
    if db.execute(
        "SELECT 1 FROM releases WHERE ecosystem = ? AND package = ? AND version_identity = ?",
        (ecosystem, package, identity),
    ).fetchone():
        conflict("already_released", "That package version has already been released.")
    requires = body.get("requires", [])
    db.execute(
        "INSERT INTO releases VALUES (?, ?, ?, ?, ?, NULL, ?)",
        (
            ecosystem,
            package,
            identity,
            body["version"],
            str(body["day"]),
            json_text(requires),
        ),
    )
    return 201, {"release": {**body, "ecosystem": ecosystem, "requires": requires}}


def release_identity(body):
    ecosystem = package_ecosystem(body)
    return ecosystem, body["package"], canonical_version(ecosystem, body["version"])


def yank(db, body, _resource):
    key = release_identity(body)
    selector = "WHERE ecosystem = ? AND package = ? AND version_identity = ?"
    row = db.execute(
        f"SELECT version, yanked_day FROM releases {selector}", key
    ).fetchone()
    if row is None:
        conflict("unknown_release", "That package version has not been released.")
    if row["yanked_day"] is not None:
        conflict("already_yanked", "That release has already been yanked.")
    db.execute(
        f"UPDATE releases SET yanked_day = ? {selector}", (str(body["day"]), *key)
    )
    return 200, {"yank": {**body, "ecosystem": key[0], "version": row["version"]}}


def advisory_response(row):
    return {
        "advisory_id": row["advisory_id"],
        "ecosystem": row["ecosystem"],
        "package": row["package"],
        "ranges": json.loads(row["ranges"]),
        "severity": row["severity"],
        "likelihood": row["likelihood"],
        "published_day": int(row["published_day"]),
        "exploited_day": day_or_none(row["exploited_day"]),
        "amended_day": day_or_none(row["amended_day"]),
        "withdrawn_day": day_or_none(row["withdrawn_day"]),
    }


def day_or_none(value):
    return int(value) if value is not None else None


def advisory_by_id(db, advisory_id, _caller):
    row = db.execute(
        "SELECT * FROM advisories WHERE advisory_id = ?", (advisory_id,)
    ).fetchone()
    if row is None:
        not_found()
    return row


def delivery_buffer(severity):
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    if severity >= 40:
        return 90
    return 180


def publish_advisory(db, body, _resource):
    advisory_id, package, day = body["advisory_id"], body["package"], body["day"]
    ecosystem = package_ecosystem(body)
    if db.execute(
        "SELECT 1 FROM advisories WHERE advisory_id = ?", (advisory_id,)
    ).fetchone():
        conflict("already_exists", "That advisory id is already in use.")
    ranges = json_text(body["ranges"])
    severity, likelihood = body["severity"], body["likelihood"]
    db.execute(
        "INSERT INTO advisories VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, NULL, NULL)",
        (advisory_id, ecosystem, package, ranges, severity, likelihood, str(day)),
    )
    timeline.write_revision(db, advisory_id, day, ranges, severity)
    versions = db.execute(
        """
        SELECT deployment_id, version, criticality
        FROM running JOIN deployments USING (deployment_id) WHERE ecosystem = ? AND package = ?
    """,
        (ecosystem, package),
    )
    fix_by, opened_day = str(day + delivery_buffer(severity)), str(day)
    exposures, criticality_sum = [], 0
    for deployment_id, version, criticality in versions:
        if affected(ecosystem, version, ranges):
            exposures.append(
                (deployment_id, advisory_id, opened_day, fix_by, ecosystem)
            )
            criticality_sum += criticality
    if exposures:
        insert_exposures(db, exposures)
        timeline.start_periods(db, exposures, timeline.sequence(db))
        adjust_risk(db, {fix_by: (len(exposures), 0, severity * criticality_sum)})
    advisory = {
        name: body[name]
        for name in ("advisory_id", "package", "ranges", "severity", "likelihood")
    }
    return 201, {
        "advisory": {
            **advisory,
            "ecosystem": ecosystem,
            "published_day": day,
            "exploited_day": None,
            "amended_day": None,
            "withdrawn_day": None,
        }
    }


def mark_exploited(db, body, advisory):
    require_live_advisory(advisory)
    if advisory["exploited_day"] is not None:
        conflict("already_exploited", "That advisory has already been flagged.")
    effective = body.get("since", body["day"])
    if effective < int(advisory["published_day"]):
        conflict("before_publication", "Exploitation cannot begin before publication.")
    db.execute(
        """UPDATE advisories SET exploited_day = ?, exploited_observed_day = ?, exploited_sequence = ?
           WHERE advisory_id = ?""",
        (
            str(effective),
            str(body["day"]),
            timeline.sequence(db),
            advisory["advisory_id"],
        ),
    )
    return 200, {
        "advisory": {**advisory_response(advisory), "exploited_day": effective}
    }


def require_live_advisory(advisory):
    if advisory["withdrawn_day"] is not None:
        conflict("withdrawn", "The advisory has been withdrawn.")


def amend_advisory(db, body, advisory):
    require_live_advisory(advisory)
    advisory_id, day = advisory["advisory_id"], body["day"]
    ranges = json_text(body["ranges"]) if "ranges" in body else advisory["ranges"]
    severity = body.get("severity", advisory["severity"])
    if (ranges, severity) != (advisory["ranges"], advisory["severity"]):
        update_advisory_exposures(db, advisory, day, ranges, severity)
    db.execute(
        "UPDATE advisories SET ranges = ?, severity = ?, amended_day = ? WHERE advisory_id = ?",
        (ranges, severity, str(day), advisory_id),
    )
    timeline.write_revision(db, advisory_id, day, ranges, severity)
    return 200, {
        "advisory": {
            **advisory_response(advisory),
            "ranges": json.loads(ranges),
            "severity": severity,
            "amended_day": day,
        }
    }


def withdraw_advisory(db, body, advisory):
    require_live_advisory(advisory)
    advisory_id, day = advisory["advisory_id"], body["day"]
    update_advisory_exposures(db, advisory, day, "[]", advisory["severity"])
    db.execute(
        "UPDATE advisories SET withdrawn_day = ? WHERE advisory_id = ?",
        (str(day), advisory_id),
    )
    timeline.write_revision(db, advisory_id, day, "[]", advisory["severity"])
    return 200, {"advisory": {**advisory_response(advisory), "withdrawn_day": day}}


def update_advisory_exposures(db, advisory, day, ranges, severity):
    advisory_id, ecosystem = advisory["advisory_id"], advisory["ecosystem"]
    exploited = advisory["exploited_day"] is not None
    previous = {
        deployment: (opened, due, criticality)
        for deployment, opened, due, criticality in db.execute(
            """SELECT e.deployment_id, e.opened_day, e.fix_by, d.criticality
               FROM deployments AS d CROSS JOIN open_exposures AS e
               ON e.deployment_id = d.deployment_id AND e.advisory_id = ?""",
            (advisory_id,),
        )
    }
    current = (
        {}
        if ranges == "[]"
        else {
            deployment: criticality
            for deployment, version, criticality in db.execute(
                """SELECT deployment_id, version, criticality FROM running
               JOIN deployments USING (deployment_id) WHERE ecosystem = ? AND package = ?""",
                (ecosystem, advisory["package"]),
            )
            if affected(ecosystem, version, ranges)
        }
    )
    closed = sorted(previous.keys() - current.keys())
    if closed:
        conditions = "WHERE advisory_id = ?"
        parameters = [advisory_id]
        if len(closed) == len(previous):
            conditions += (
                " AND deployment_id IN (SELECT deployment_id FROM deployments)"
            )
        else:
            conditions += (
                " AND deployment_id IN (" + ",".join("?" for _ in closed) + ")"
            )
            parameters.extend(closed)
        timeline.end_periods(db, conditions, parameters, str(day))
        db.execute(f"DELETE FROM open_exposures {conditions}", parameters)
    rows, opened_rows = [], []
    risk: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for opened, due, criticality in previous.values():
        weight_delta(risk[due], -1, criticality, advisory["severity"], exploited)
    for deployment, criticality in current.items():
        opened = previous[deployment][0] if deployment in previous else str(day)
        due = str(int(opened) + delivery_buffer(severity))
        row = deployment, advisory_id, opened, due, ecosystem
        if deployment not in previous:
            opened_rows.append(row)
            rows.append(row)
        elif previous[deployment][1] != due:
            rows.append(row)
        weight_delta(risk[due], 1, criticality, severity, exploited)
    insert_exposures(db, rows, update=True)
    timeline.start_periods(db, opened_rows, timeline.sequence(db))
    adjust_risk(db, risk)


def deployment_by_id(db, deployment_id, caller):
    row = db.execute(
        "SELECT * FROM deployments WHERE deployment_id = ?", (deployment_id,)
    ).fetchone()
    if row is None or (
        caller["role"] == "team" and row["team_id"] != caller["subject"]
    ):
        not_found()
    return row


def freeze(db, body, caller):
    deployment_id = body["deployment_id"]
    deployment_by_id(db, deployment_id, caller)
    db.execute(
        "INSERT INTO freezes (deployment_id, from_day, until_day, day) VALUES (?, ?, ?, ?)",
        (deployment_id, str(body["from"]), str(body["until"]), str(body["day"])),
    )
    return 201, {"freeze": body}


def accept(db, body, caller):
    deployment, advisory = body["deployment_id"], body["advisory_id"]
    deployment_by_id(db, deployment, caller)
    if (
        db.execute(
            "SELECT 1 FROM open_exposures WHERE deployment_id = ? AND advisory_id = ?",
            (deployment, advisory),
        ).fetchone()
        is None
    ):
        conflict("not_exposed", "The deployment has no open exposure to this advisory.")
    day, until = body["day"], body["until"]
    timeline.record_acceptance(db, deployment, advisory, day, until)
    return 201, {
        "acceptance": {
            "deployment_id": deployment,
            "advisory_id": advisory,
            "from": day,
            "until": until,
        }
    }


def deployment_response(row, packages):
    return {
        "deployment_id": row["deployment_id"],
        "team_id": row["team_id"],
        "criticality": row["criticality"],
        "windows": json.loads(row["windows"]),
        "packages": packages,
        "last_scan_day": day_or_none(row["last_scan_day"]),
    }


def deployment_packages(db, deployment_id):
    return [
        dict(row)
        for row in db.execute(
            "SELECT ecosystem, package, version FROM running WHERE deployment_id = ? ORDER BY ecosystem, package",
            (deployment_id,),
        )
    ]


def scan(db, body, deployment):
    deployment_id = deployment["deployment_id"]
    day = body["day"]
    packages = [
        {**entry, "ecosystem": package_ecosystem(entry)} for entry in body["packages"]
    ]
    packages.sort(key=lambda row: (row["ecosystem"], row["package"]))
    versions = {
        (entry["ecosystem"], entry["package"]): entry["version"] for entry in packages
    }
    accepted = timeline.sequence(db)
    db.execute(
        "INSERT INTO history (deployment_id, operation, request, accepted_sequence) VALUES (?, 'scan', ?, ?)",
        (deployment_id, json_text(body), accepted),
    )
    if day < current_day(db):
        identities = installation_identities(db, versions)
        day, packages = repair_late_scan(
            db, deployment, day, accepted, versions, identities
        )
    else:
        changed, removed = replace_inventory(db, deployment_id, versions)
        reconcile_exposures(db, deployment, changed, removed, day, accepted)
    db.execute(
        "UPDATE deployments SET last_scan_day = ? WHERE deployment_id = ?",
        (str(day), deployment_id),
    )
    return 200, {
        "deployment": {
            **deployment_response(deployment, packages),
            "last_scan_day": day,
        }
    }


def installation_identities(db, versions):
    identities = {
        key: canonical_version(key[0], version) for key, version in versions.items()
    }
    if identities:
        placeholders = ",".join(["(?, ?, ?)"] * len(identities))
        releases = ((*key, identity) for key, identity in identities.items())
        missing = db.execute(
            f"""WITH installed (ecosystem, package, version_identity) AS (VALUES {placeholders})
                SELECT 1 FROM installed LEFT JOIN releases USING (ecosystem, package, version_identity)
                WHERE releases.version_identity IS NULL LIMIT 1""",
            tuple(chain.from_iterable(releases)),
        ).fetchone()
        if missing is not None:
            conflict(
                "unknown_release",
                "The scan refers to a package version that has not been released.",
            )
    return identities


def replace_inventory(db, deployment_id, new_versions, identities=None):
    old_versions = {
        (ecosystem, package): version
        for ecosystem, package, version in db.execute(
            "SELECT ecosystem, package, version FROM running WHERE deployment_id = ?",
            (deployment_id,),
        )
    }
    changed = {
        name: version
        for name, version in new_versions.items()
        if old_versions.get(name) != version
    }
    removed = old_versions.keys() - new_versions.keys()
    if identities is None:
        identities = installation_identities(db, changed)
    db.executemany(
        "DELETE FROM running WHERE deployment_id = ? AND ecosystem = ? AND package = ?",
        [(deployment_id, *key) for key in removed],
    )
    if changed:
        placeholders = ",".join(["(?, ?, ?, ?, ?)"] * len(changed))
        installations = (
            (deployment_id, *key, identities[key], version)
            for key, version in changed.items()
        )
        db.execute(
            f"""INSERT INTO running VALUES {placeholders}
                ON CONFLICT (deployment_id, ecosystem, package) DO UPDATE SET
                    version_identity = excluded.version_identity, version = excluded.version""",
            tuple(chain.from_iterable(installations)),
        )
    return changed, removed


def repair_late_scan(db, deployment, day, accepted, versions, identities):
    deployment_id = deployment["deployment_id"]
    previous = {
        (row["ecosystem"], row["package"]): row["version"]
        for row in historical.latest_scan(db, deployment_id, str(day), accepted - 1)[1]
    }
    transitions = timeline.package_transitions(
        day, accepted, previous, versions, timeline.future_scans(db, deployment_id, day)
    )
    if transitions:
        active, changed = timeline.replace_periods(
            db, deployment_id, day, transitions, accepted
        )
        if changed:
            db.execute(
                "INSERT INTO late_scans VALUES (?, ?, ?)",
                (accepted, str(day), deployment_id),
            )
            update_after_late_scan(db, deployment_id, deployment["criticality"], active)
    latest = day_or_none(deployment["last_scan_day"])
    if latest is None or day >= latest:
        replace_inventory(db, deployment_id, versions, identities)
        latest = day
    return latest, deployment_packages(db, deployment_id)


def update_after_late_scan(db, deployment, criticality, active):
    if not active:
        return
    rows, remove = [], []
    retime: defaultdict[tuple[str, str], list[str]] = defaultdict(list)
    risk: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    due_day = cache(lambda opened, days: str(int(opened) + days))
    for advisory, (ecosystem, old, opened, severity, exploited) in active.items():
        buffer = delivery_buffer(severity)
        if old is not None:
            if opened is None:
                remove.append((deployment, advisory))
            weight_delta(
                risk[due_day(old, buffer)], -1, criticality, severity, exploited
            )
        if opened is not None:
            due = due_day(opened, buffer)
            if old is None:
                rows.append((deployment, advisory, opened, due, ecosystem))
            else:
                retime[opened, due].append(advisory)
            weight_delta(risk[due], 1, criticality, severity, exploited)
    db.executemany(
        "DELETE FROM open_exposures WHERE deployment_id = ? AND advisory_id = ?", remove
    )
    insert_exposures(db, rows)
    for (opened, due), advisories in retime.items():
        placeholders = ",".join("?" for _ in advisories)
        db.execute(
            f"""UPDATE open_exposures SET opened_day = ?, fix_by = ?
                WHERE deployment_id = ? AND advisory_id IN ({placeholders})""",
            (opened, due, deployment, *advisories),
        )
    adjust_risk(db, risk)


def reconcile_exposures(db, deployment, changed, removed, day, accepted):
    packages = changed.keys() | removed
    if not packages:
        return
    deployment_id, criticality = deployment["deployment_id"], deployment["criticality"]
    placeholders = ",".join("(?, ?)" for _ in packages)
    cursor = db.cursor()
    cursor.row_factory = None
    candidates = cursor.execute(
        f"""WITH changed_packages (ecosystem, package) AS (VALUES {placeholders})
        SELECT a.advisory_id, a.ecosystem, a.package, a.ranges, a.severity, a.exploited_day IS NOT NULL, e.fix_by
        FROM changed_packages JOIN advisories AS a USING (ecosystem, package)
        LEFT JOIN open_exposures AS e ON e.advisory_id = a.advisory_id AND e.deployment_id = ?
        WHERE a.withdrawn_day IS NULL
    """,
        (*chain.from_iterable(packages), deployment_id),
    )
    opened, closed = [], []
    next_fix_by = {delay: str(day + delay) for delay in (7, 30, 90, 180)}
    deltas: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    day_text = str(day)
    for (
        advisory_id,
        ecosystem,
        package,
        ranges,
        severity,
        exploited,
        fix_by,
    ) in candidates:
        version = changed.get((ecosystem, package))
        exposed = version is not None and affected(ecosystem, version, ranges)
        if exposed == (fix_by is not None):
            continue
        if exposed:
            fix_by = next_fix_by[delivery_buffer(severity)]
            opened.append((deployment_id, advisory_id, day_text, fix_by, ecosystem))
        else:
            closed.append(advisory_id)
        sign = 1 if exposed else -1
        weight_delta(deltas[fix_by], sign, criticality, severity, exploited)
    if closed:
        selector = "WHERE deployment_id = ?"
        close_parameters = [deployment_id]
        total = db.execute(
            f"SELECT COUNT(*) FROM open_exposures {selector}", close_parameters
        ).fetchone()[0]
        if total != len(closed):
            placeholders = ",".join("?" for _ in closed)
            selector += f" AND advisory_id IN ({placeholders})"
            close_parameters.extend(closed)
        timeline.end_periods(db, selector, close_parameters, day_text)
        db.execute(f"DELETE FROM open_exposures {selector}", close_parameters)
    opened.sort()
    insert_exposures(db, opened)
    timeline.start_periods(db, opened, accepted)
    adjust_risk(db, deltas)


def change(db, body, deployment):
    deployment_id = deployment["deployment_id"]
    criticality = body.get("criticality", deployment["criticality"])
    windows = json_text(body["windows"]) if "windows" in body else deployment["windows"]
    db.execute(
        "UPDATE deployments SET criticality = ?, windows = ? WHERE deployment_id = ?",
        (criticality, windows, deployment_id),
    )
    db.execute(
        "INSERT INTO history (deployment_id, operation, request, accepted_sequence) VALUES (?, 'change', ?, ?)",
        (deployment_id, json_text(body), timeline.sequence(db)),
    )
    current = {**dict(deployment), "criticality": criticality, "windows": windows}
    return 200, {
        "deployment": deployment_response(
            current, deployment_packages(db, deployment_id)
        )
    }


def exposure_response(row, day, via):
    (
        deployment_id,
        advisory_id,
        ecosystem,
        package,
        version,
        opened_day,
        fix_by,
        exploited,
        accepted_until,
    ) = row
    fix_by = int(fix_by)
    return {
        "deployment_id": deployment_id,
        "advisory_id": advisory_id,
        "ecosystem": ecosystem,
        "package": package,
        "version": version,
        "opened_day": int(opened_day),
        "fix_by": fix_by,
        "exploited": bool(exploited),
        "overdue": accepted_until is None and day > fix_by,
        "accepted_until": day_or_none(accepted_until),
        "via": via,
    }


def exposure_page(
    db, deployment_id, team_id, limit, after, ecosystem, as_of=None, knowledge=None
):
    current = current_day(db)
    historical_view = as_of is not None and as_of < current
    day = current if as_of is None else as_of
    conditions, params = [], {"day": str(day), "count": limit + 1}
    if deployment_id is not None:
        conditions.append("e.deployment_id = :deployment")
        params["deployment"] = deployment_id
    if team_id is not None:
        conditions.append(
            "e.deployment_id IN (SELECT deployment_id FROM deployments WHERE team_id = :team)"
        )
        params["team"] = team_id
    if after is not None:
        conditions.append(
            "(e.deployment_id, e.advisory_id) > (:after_deployment, :after_advisory)"
        )
        params["after_deployment"], params["after_advisory"] = after
    if ecosystem is not None:
        params["ecosystem"] = ecosystem
    if historical_view:
        params["knowledge"] = timeline.sequence(db) if knowledge is None else knowledge
        if historical.saved_risk_buckets(db, str(day)) is None:
            original = timeline.end_of_day_cutoff(db, day)
            deployments, _ = historical.retroactive_scope(
                db, day, original, params["knowledge"]
            )
            if not deployments:
                return {"exposures": [], "has_more": False}
        entries = historical.exposure_rows(db, conditions, params)
        deployment_ids = {row[0] for row in entries[:limit]}
        packages = {
            deployment: {
                (row["ecosystem"], row["package"]): row["version"]
                for row in historical.latest_scan(
                    db, deployment, str(day), params["knowledge"]
                )[1]
            }
            for deployment in deployment_ids
        }
        sources = provenance.historical_sources(db, packages)
        rows = [
            (
                *entry[:4],
                packages[entry[0]][(entry[2], entry[3])],
                entry[4],
                int(entry[4]) + delivery_buffer(entry[5]),
                *entry[6:],
            )
            for entry in entries[:limit]
        ]
    else:
        if ecosystem is not None:
            conditions.append("e.ecosystem = :ecosystem")
        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        entries = db.execute(
            f"{EXPOSURE_QUERY} {where} ORDER BY e.deployment_id, e.advisory_id LIMIT :count",
            params,
        ).fetchall()
        rows = entries[:limit]
        sources = provenance.current_sources(db, {row[0] for row in rows})
    return {
        "exposures": [
            exposure_response(
                row, day, sources.get(row[0], {}).get((row[2], row[3]), [row[3]])
            )
            for row in rows
        ],
        "has_more": len(entries) > limit,
    }


def summary(db, as_of=None, knowledge=None):
    current = current_day(db)
    if as_of is not None and as_of < current:
        if knowledge is None:
            knowledge = timeline.sequence(db)
        original = timeline.end_of_day_cutoff(db, as_of)
        totals = {
            "day": as_of,
            "open_exposures": 0,
            "overdue": 0,
            "exploited_open": 0,
            "risk": 0,
        }
        for fix_by, count, exploited, risk in historical.risk_buckets(db, str(as_of)):
            overdue = as_of > int(fix_by)
            totals["open_exposures"] += count
            totals["overdue"] += count if overdue else 0
            totals["exploited_open"] += exploited
            totals["risk"] += risk * (5 if overdue else 1)
        if (
            totals["open_exposures"]
            and db.execute("SELECT 1 FROM acceptances LIMIT 1").fetchone()
        ):
            accepted = historical.exposure_totals(
                db, as_of, original, accepted_only=True
            )
            totals["overdue"] -= accepted["overdue"]
            totals["risk"] -= accepted["risk"]
        scope = historical.retroactive_scope(db, as_of, original, knowledge)
        if any(scope):
            before = historical.exposure_totals(db, as_of, original, scope=scope)
            after = historical.exposure_totals(db, as_of, knowledge, scope=scope)
            for name in before.keys():
                totals[name] += after[name] - before[name]
        return totals
    day = str(current)
    row = db.execute(
        """
        WITH buckets AS (
            SELECT open_count, exploited_count, weighted_risk, fix_by FROM risk_by_due_date
            UNION ALL
            SELECT -1, 0, -d.criticality * a.severity * (1 + 9 * (a.exploited_day IS NOT NULL)), e.fix_by
            FROM latest_acceptances AS c CROSS JOIN open_exposures AS e USING (deployment_id, advisory_id)
            JOIN advisories AS a USING (advisory_id)
            JOIN deployments AS d USING (deployment_id)
            WHERE (length(c.until_day), c.until_day) >= (length(:day), :day)
        ), contributions AS (
            SELECT open_count, exploited_count, weighted_risk,
                   (length(fix_by), fix_by) < (length(:day), :day) AS overdue
            FROM buckets
        )
        SELECT COALESCE((SELECT SUM(open_count) FROM risk_by_due_date), 0) AS open_exposures,
               COALESCE(SUM(overdue * open_count), 0) AS overdue,
               COALESCE(SUM(exploited_count), 0) AS exploited_open,
               COALESCE(SUM(weighted_risk * (1 + 4 * overdue)), 0) AS risk
        FROM contributions
    """,
        {"day": day},
    ).fetchone()
    return {"day": int(day), **dict(row)}


def plan(db, body, _resource, policy):
    from planner import choose_upgrades

    day, slots = body["day"], body["slots"]
    if db.execute("SELECT 1 FROM plans WHERE day = ?", (str(day),)).fetchone():
        conflict("already_planned", "A plan already exists for that day.")
    package_lists: dict[str, list[dict[str, str]]] = {
        row[0]: [] for row in db.execute("SELECT deployment_id FROM deployments")
    }
    for deployment_id, ecosystem, package, version in db.execute(
        "SELECT deployment_id, ecosystem, package, version FROM running ORDER BY deployment_id, ecosystem, package"
    ):
        package_lists[deployment_id].append(
            {"ecosystem": ecosystem, "package": package, "version": version}
        )
    deployments = [
        deployment_response(row, package_lists[row["deployment_id"]])
        for row in db.execute("SELECT * FROM deployments ORDER BY deployment_id")
    ]
    decode_requirements = cache(json.loads)
    releases = [
        {
            "ecosystem": ecosystem,
            "package": package,
            "version": version,
            "day": int(released),
            "yanked_day": day_or_none(yanked),
            "requires": decode_requirements(requires),
        }
        for ecosystem, package, version, released, yanked, requires in db.execute(
            "SELECT ecosystem, package, version, day, yanked_day, requires FROM releases ORDER BY ecosystem, package, version"
        )
    ]
    advisories = [
        {
            **advisory_response(row),
            "exploited_observed_day": day_or_none(row["exploited_observed_day"]),
        }
        for row in db.execute(
            "SELECT * FROM advisories WHERE withdrawn_day IS NULL ORDER BY advisory_id"
        )
    ]
    exposures = planner_exposures(db, day, package_lists, advisories)
    freezes = [
        {
            "deployment_id": deployment,
            "from": int(first),
            "until": int(last),
            "day": int(placed),
        }
        for deployment, first, last, placed in db.execute(
            "SELECT deployment_id, from_day, until_day, day FROM freezes ORDER BY sequence"
        )
    ]
    upgrades = choose_upgrades(
        day=day,
        slots=slots,
        deployments=deployments,
        releases=releases,
        advisories=advisories,
        exposures=exposures,
        freezes=freezes,
        policy=policy,
    )
    encoded_upgrades = json_text(upgrades)
    db.execute(
        "INSERT INTO plans VALUES (?, ?, ?)", (str(day), slots, encoded_upgrades)
    )
    plan_header = json_text({"day": day, "slots": slots})
    # Persist and return the same serialized upgrade array.
    return 201, '{"plan":' + plan_header[:-1] + ',"upgrades":' + encoded_upgrades + "}}"


def planner_exposures(db, day, package_lists, advisories):
    advisory_facts = {
        row["advisory_id"]: (
            (row["ecosystem"], row["package"]),
            row["exploited_day"] is not None,
        )
        for row in advisories
    }
    parse_day = cache(int)
    accepted: defaultdict[str, dict[str, int]] = defaultdict(dict)
    for (deployment, advisory), until in timeline.current_acceptances(db, day).items():
        accepted[deployment][advisory] = until
    # Reuse exact exposure facts within a plan when the intervals, installations,
    # and active acceptances match. Each deployment still has its own records.
    projections: dict[tuple, list[dict]] = {}
    cursor = db.cursor()
    cursor.row_factory = None
    rows = []
    for deployment_id, packages in package_lists.items():
        cursor.execute(
            """SELECT group_concat(advisory_id), group_concat(opened_day), group_concat(fix_by)
               FROM open_exposures WHERE deployment_id = ?""",
            (deployment_id,),
        )
        columns = cursor.fetchone()
        advisory_ids, opened_days, due_days = columns
        if advisory_ids is None:
            continue
        installations = tuple(
            (row["ecosystem"], row["package"], row["version"]) for row in packages
        )
        covering = accepted.get(deployment_id, {})
        key = columns, installations, frozenset(covering.items())
        prior = projections.get(key)
        if prior is not None:
            for detail in prior:
                row = detail.copy()
                row["deployment_id"] = deployment_id
                rows.append(row)
            continue
        versions = {
            (ecosystem, package): version
            for ecosystem, package, version in installations
        }
        exposure_records = []
        # IDs and decimal days contain no commas and the three columns are non-null.
        for advisory_id, opened_day, fix_by in zip(
            advisory_ids.split(","),
            opened_days.split(","),
            due_days.split(","),
            strict=True,
        ):
            package_key, exploited = advisory_facts[advisory_id]
            due = parse_day(fix_by)
            accepted_until = covering.get(advisory_id)
            exposure_records.append(
                {
                    "deployment_id": deployment_id,
                    "advisory_id": advisory_id,
                    "ecosystem": package_key[0],
                    "package": package_key[1],
                    "version": versions[package_key],
                    "opened_day": parse_day(opened_day),
                    "fix_by": due,
                    "exploited": exploited,
                    "overdue": accepted_until is None and day > due,
                    "accepted_until": accepted_until,
                }
            )
        if len(projections) == 16:
            del projections[next(iter(projections))]
        projections[key] = exposure_records
        rows.extend(exposure_records)
    return rows
