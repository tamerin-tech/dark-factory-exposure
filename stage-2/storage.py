"""Crash-safe request journal and portable state transfer."""

import base64
import binascii
import gzip
import hashlib
import hmac
import io
import os
import sqlite3
import tempfile
import threading
import zlib
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from contract import (
    APIError,
    array,
    conflict,
    decode,
    encode,
    fields,
    find_route,
    invalid,
    package_id,
    package_record,
    validate_package,
    validate_request,
    validate_reset,
    validate_scan_packages,
    validate_version,
    version_order,
)
from exposure import State


SNAPSHOT_FORMAT = "exposure-journal-v2"
SNAPSHOT_VERSIONS = {"exposure-journal-v1": 1, SNAPSHOT_FORMAT: 2}
MAX_SNAPSHOT_BYTES = 768 * 1024 * 1024
REFUSAL_BATCH_DELAY = 0.004

SCHEMA = """
CREATE TABLE IF NOT EXISTS seed (id INTEGER PRIMARY KEY CHECK (id = 1), body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY,
    caller TEXT NOT NULL,
    idem TEXT NOT NULL,
    path TEXT NOT NULL,
    request BLOB NOT NULL,
    status INTEGER NOT NULL,
    response BLOB NOT NULL,
    wire_version INTEGER NOT NULL,
    UNIQUE (caller, idem)
);
"""
INSERT_EVENT = "INSERT INTO events(caller, idem, path, request, status, response, wire_version) VALUES (?, ?, ?, ?, ?, ?, ?)"
SELECT_EVENTS = "SELECT caller, idem, path, request, status, response, wire_version FROM events ORDER BY seq"


class JournalArchive:
    """Keep the portable journal compressed as requests commit."""

    def __init__(self, seed=None, prefix=b""):
        self.prefix = prefix
        self.compressed = bytearray()
        self.encoder = zlib.compressobj(level=1, wbits=31)
        if seed is not None:
            self.compressed.extend(self.encoder.compress(seed + b"\n"))

    def append(self, caller, key, path, request, status, response, wire_version):
        metadata = (caller, key, path, status)
        encoded = encode(metadata if wire_version == 1 else (*metadata, wire_version))
        self.compressed.extend(
            self.encoder.compress(b"\t".join((encoded, request, response)) + b"\n")
        )

    def pack(self):
        if not self.compressed:
            return self.prefix
        # A copied compressor can finish the snapshot while the live stream stays open.
        return b"".join((self.prefix, self.compressed, self.encoder.copy().flush()))


@dataclass(slots=True)
class PendingRefusal:
    caller: str
    key: str
    path: str
    request: bytes
    status: int
    body: bytes
    completed: threading.Event = field(default_factory=threading.Event)
    saved: bool = False

    def record(self):
        return self.caller, self.key, self.path, self.request, self.status, self.body, 2


@dataclass(frozen=True, slots=True)
class DeferredResponse:
    predecessor: PendingRefusal
    status: int
    body: bytes

    def resolve(self):
        self.predecessor.completed.wait()
        if not self.predecessor.saved:
            raise RuntimeError("Could not save the refused request.")
        return self.status, self.body


def open_database(path):
    return sqlite3.connect(path, isolation_level=None, check_same_thread=False)


def open_live_database(path):
    database = open_database(path)
    try:
        database.execute("PRAGMA journal_mode = WAL")
        database.execute("PRAGMA synchronous = FULL")
    except BaseException:
        database.close()
        raise
    return database


def sync_directory(path):
    descriptor = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def key_reuse():
    return conflict(
        "idempotency_key_reuse", "The key was already used for a different request."
    )


@contextmanager
def transaction(database):
    database.execute("BEGIN IMMEDIATE")
    try:
        yield
        database.execute("COMMIT")
    except BaseException:
        if database.in_transaction:
            database.execute("ROLLBACK")
        raise


def read_seed(database):
    row = database.execute("SELECT body FROM seed WHERE id = 1").fetchone()
    return row[0] if row else b"null"


def replace_seed(database, seed):
    database.execute("DELETE FROM events")
    database.execute("DELETE FROM seed")
    if seed is not None:
        database.execute("INSERT INTO seed(id, body) VALUES (1, ?)", (seed,))


def saved_upgrades(response):
    return decode(response)["plan"]["upgrades"]


def decode_scan_packages(raw, legacy):
    records = decode(raw)
    validate_scan_packages(records, legacy=legacy)
    if encode(records) != raw:
        raise invalid("The snapshot contains a noncanonical scan.")
    packages = dict(
        sorted((package_id(record), record["version"]) for record in records)
    )
    projected = [
        (
            {"package": package[1], "version": version}
            if legacy
            else package_record(package, version)
        )
        for package, version in packages.items()
    ]
    return packages, encode(projected)


def read_scan(request, packages_for, legacy):
    # The journal stores canonical JSON. Reusing decoded package lists keeps full-history replay bounded.
    prefix, separator, packages = request.partition(b',"packages":')
    day = prefix.removeprefix(b'{"day":')
    if (
        not separator
        or not prefix.startswith(b'{"day":')
        or not packages.endswith(b"}")
        or not day.isdigit()
        or (len(day) > 1 and day.startswith(b"0"))
    ):
        raise invalid("The snapshot contains an invalid scan.")
    return int(day), packages_for(packages[:-1], legacy)


def check_scan_event(
    state, resource_id, request, status, response, packages_for, legacy
):
    day, (packages, encoded_packages) = read_scan(request, packages_for, legacy)
    deployment = state.deployments[resource_id]
    try:
        state.check_day(day)
        state.check_scan_releases(packages)
    except APIError as exc:
        expected_status, expected_response = exc.status, encode(exc.body)
    else:
        empty = encode({"deployment": deployment.record(packages={}, scan_day=day)})
        expected_status = 200
        expected_response = empty.replace(
            b'"packages":[]', b'"packages":' + encoded_packages, 1
        )
    if status != expected_status or response != expected_response:
        raise invalid(
            "The snapshot contains a scan response that cannot be reproduced."
        )
    if status == 200:
        state.apply_scan(deployment, packages, day)
        state.day = day


def validate_saved_plan(state, request, response, legacy):
    document = fields(decode(response), ("plan",))
    plan = fields(document["plan"], ("day", "slots", "upgrades"))
    if type(plan["day"]) is not int or type(plan["slots"]) is not int:
        raise invalid("The snapshot contains an invalid plan.")
    if plan["day"] != request["day"] or plan["slots"] != request["slots"]:
        raise invalid("The snapshot contains an invalid plan.")
    seen = set()
    slots = set()
    for upgrade in array(plan["upgrades"], "upgrades"):
        required = ("deployment_id", "package", "version")
        fields(upgrade, required if legacy else (*required, "ecosystem"))
        package = validate_package(upgrade)
        dep_id, version = upgrade["deployment_id"], upgrade["version"]
        target = validate_version(package[0], version)
        if not isinstance(dep_id, str):
            raise invalid("The snapshot contains an invalid upgrade.")
        deployment = state.deployments.get(dep_id)
        release = state.find_release(package, version)
        if (
            deployment is None
            or plan["day"] % 7 not in deployment.windows
            or deployment.frozen(plan["day"])
            or (dep_id, package) in seen
            or release is None
            or release.yanked_day is not None
            or version != release.version
        ):
            raise invalid("The snapshot contains an invalid upgrade.")
        current = deployment.packages.get(package)
        if current is None or target <= version_order(package[0], current):
            raise invalid("The snapshot contains an invalid upgrade.")
        if not state.closes_exposure(package, current, version):
            raise invalid("The snapshot contains an upgrade that closes no exposure.")
        seen.add((dep_id, package))
        slots.add((package, dep_id) if package[0] == "plain" else (package, target))
    if len(slots) > plan["slots"]:
        raise invalid("The snapshot contains a plan that uses too many slots.")
    return plan["upgrades"]


def rebuild(database):
    seed = read_seed(database)
    state = State(decode(seed), replaying=True)
    archive = JournalArchive(seed)
    packages_for = lru_cache(maxsize=1024)(decode_scan_packages)
    for caller, key, path, request, status, response, wire_version in database.execute(
        SELECT_EVENTS
    ):
        if status in (200, 201):
            route, resource_id = find_route("POST", path)
            if route.operation == "scan":
                day, (packages, _) = read_scan(request, packages_for, wire_version == 1)
                state.apply_scan(state.deployments[resource_id], packages, day)
                state.day = day
            else:
                body = decode(request)
                outcome = state.prepare(
                    route.operation,
                    resource_id,
                    body,
                    lambda **_: saved_upgrades(response),
                    state.caller_by_identity(caller),
                )
                state.apply(outcome, body["day"])
        archive.append(caller, key, path, request, status, response, wire_version)
    state.finish_replay()
    return state, archive


def legacy_response(operation, body):
    if operation in ("release", "publish", "exploit"):
        root = "release" if operation == "release" else "advisory"
        return {
            root: {
                name: value for name, value in body[root].items() if name != "ecosystem"
            }
        }
    if operation == "change":
        deployment = body["deployment"]
        packages = [
            {"package": row["package"], "version": row["version"]}
            for row in deployment["packages"]
        ]
        return {"deployment": {**deployment, "packages": packages}}
    return body


def check_event(
    state, identity, idem, path, request, status, response, packages_for, legacy
):
    if (
        not isinstance(identity, str)
        or not isinstance(idem, str)
        or not 1 <= len(idem) <= 200
        or not isinstance(path, str)
        or type(status) is not int
        or status not in (200, 201, 404, 409)
    ):
        raise invalid("The snapshot contains an invalid journal record.")
    route, resource_id = find_route("POST", path)
    caller = state.caller_by_identity(identity)
    if caller is None or (
        legacy and route is not None and route.operation in ("freeze", "yank")
    ):
        raise invalid("The snapshot contains an invalid journal caller or operation.")
    try:
        state.authorize(route, caller, resource_id)
    except APIError as exc:
        raise invalid("The snapshot contains an unauthorized journal record.") from exc
    if route.operation == "scan":
        check_scan_event(
            state, resource_id, request, status, response, packages_for, legacy
        )
        return
    body = decode(request)
    validate_request(route.operation, body, legacy=legacy)
    try:
        accepted = state.prepare(
            route.operation,
            resource_id,
            body,
            lambda **_: validate_saved_plan(state, body, response, legacy),
            caller,
        )
    except APIError as exc:
        if exc.status != status or encode(exc.body) != response:
            raise invalid(
                "The snapshot contains a journal response that cannot be reproduced."
            ) from exc
    else:
        expected = (
            legacy_response(route.operation, accepted.body) if legacy else accepted.body
        )
        if accepted.status != status or encode(expected) != response:
            raise invalid(
                "The snapshot contains a journal response that cannot be reproduced."
            )
        state.apply(accepted, body["day"])


def snapshot_bytes(packed):
    checksum = hashlib.sha256(packed).hexdigest().encode("ascii")
    journal = base64.b64encode(packed)
    return (
        b'{"format":"'
        + SNAPSHOT_FORMAT.encode()
        + b'","checksum":"'
        + checksum
        + b'","journal":"'
        + journal
        + b'"}'
    )


def unpack_snapshot(document):
    fields(document, ("format", "checksum", "journal"))
    if (
        not isinstance(document["format"], str)
        or document["format"] not in SNAPSHOT_VERSIONS
        or not isinstance(document["journal"], str)
        or not isinstance(document["checksum"], str)
    ):
        raise invalid("The body is not an Exposure snapshot.")
    try:
        packed = base64.b64decode(document["journal"], validate=True)
        checksum = hashlib.sha256(packed).hexdigest()
        matches = hmac.compare_digest(checksum, document["checksum"])
    except (ValueError, TypeError, binascii.Error) as exc:
        raise invalid("The snapshot encoding is invalid.") from exc
    if not matches:
        raise invalid("The snapshot checksum is invalid.")
    return packed, SNAPSHOT_VERSIONS[document["format"]]


def load_snapshot(database, packed, snapshot_version):
    packages_for = lru_cache(maxsize=1024)(decode_scan_packages)
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream, transaction(database):
            seed = stream.readline(MAX_SNAPSHOT_BYTES + 1)
            if not seed.endswith(b"\n"):
                raise invalid("The snapshot is missing its initial state.")
            initial = decode(seed[:-1])
            if initial is not None:
                validate_reset(initial)
            state = State(initial, replaying=True)
            replace_seed(database, seed[:-1] if initial is not None else None)
            total = len(seed)
            while line := stream.readline(MAX_SNAPSHOT_BYTES - total + 1):
                total += len(line)
                if total > MAX_SNAPSHOT_BYTES or not line.endswith(b"\n"):
                    raise invalid("The snapshot journal exceeds its size limit.")
                metadata, request, response = line[:-1].split(b"\t", 2)
                record = array(decode(metadata), "journal record", 4, 5)
                caller, idem, path, status = record[:4]
                wire_version = 1
                if len(record) == 5:
                    if (
                        snapshot_version < 2
                        or type(record[4]) is not int
                        or record[4] != 2
                    ):
                        raise invalid(
                            "The snapshot contains an unsupported journal record."
                        )
                    wire_version = 2
                check_event(
                    state,
                    caller,
                    idem,
                    path,
                    request,
                    status,
                    response,
                    packages_for,
                    wire_version == 1,
                )
                database.execute(
                    INSERT_EVENT,
                    (caller, idem, path, request, status, response, wire_version),
                )
            state.finish_replay()
    except (EOFError, OSError, ValueError, zlib.error, sqlite3.IntegrityError) as exc:
        raise invalid("The snapshot journal is invalid.") from exc
    return state


class Repository:
    def __init__(self, directory, select_upgrades):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.directory / "exposure.sqlite3"
        self.database = open_live_database(self.path)
        self.database.executescript(SCHEMA)
        self.state, self.archive = rebuild(self.database)
        self.select_upgrades = select_upgrades
        self.lock = threading.Lock()
        self.export_lock = threading.Lock()
        self.import_lock = threading.Lock()
        self.generation = 0
        self.cached_export = None
        self.last_import = None
        self.pending_refusals: dict[tuple[str, str], PendingRefusal] = {}

    def close(self):
        with self.lock:
            self._flush_refusals()
            self.database.close()

    def reset(self, body):
        validate_reset(body)
        state = State(body)
        seed = encode(body)
        with self.lock:
            self._flush_refusals()
            with transaction(self.database):
                replace_seed(self.database, seed)
            self.state = state
            self.archive = JournalArchive(seed)
            self.generation += 1

    def mutate(self, caller, key, path, operation, resource_id, body):
        """Run under the request lock. Commit both the operation and its reply before use."""
        request = encode(body)
        pending = self.pending_refusals.get((caller.identity, key))
        if pending is not None:
            if pending.path != path or pending.request != request:
                error = key_reuse()
                return DeferredResponse(pending, error.status, encode(error.body))
            return DeferredResponse(pending, pending.status, pending.body)
        prior = self.database.execute(
            "SELECT path, request, status, response FROM events WHERE caller = ? AND idem = ?",
            (caller.identity, key),
        ).fetchone()
        if prior is not None:
            prior_path, prior_request, status, response = prior
            if path != prior_path or request != prior_request:
                raise key_reuse()
            return status, response
        accepted = None
        with transaction(self.database):
            try:
                accepted = self.state.prepare(
                    operation, resource_id, body, self.select_upgrades, caller
                )
            except APIError as exc:
                status, response = exc.status, encode(exc.body)
            else:
                status, response = accepted.status, encode(accepted.body)
                self._insert_refusals()
                self.database.execute(
                    INSERT_EVENT,
                    (caller.identity, key, path, request, status, response, 2),
                )
        if accepted is None:
            return self._defer_refusal(
                caller.identity, key, path, request, status, response
            )
        self.state.apply(accepted, body["day"])
        self._complete_refusals(saved=True)
        self.archive.append(caller.identity, key, path, request, status, response, 2)
        self.generation += 1
        return status, response

    def _defer_refusal(self, caller, key, path, request, status, response):
        first = not self.pending_refusals
        entry = PendingRefusal(caller, key, path, request, status, response)
        self.pending_refusals[caller, key] = entry
        if first:
            timer = threading.Timer(REFUSAL_BATCH_DELAY, self._flush_refusals_in_thread)
            timer.daemon = True
            try:
                timer.start()
            except RuntimeError:
                self._flush_refusals()
        return DeferredResponse(entry, status, response)

    def _insert_refusals(self):
        if self.pending_refusals:
            self.database.executemany(
                INSERT_EVENT,
                (entry.record() for entry in self.pending_refusals.values()),
            )

    def _complete_refusals(self, *, saved):
        for entry in self.pending_refusals.values():
            if saved:
                self.archive.append(*entry.record())
                self.generation += 1
            entry.saved = saved
            entry.completed.set()
        self.pending_refusals.clear()

    def _flush_refusals(self):
        if not self.pending_refusals:
            return
        try:
            with transaction(self.database):
                self._insert_refusals()
        except sqlite3.Error:
            self._complete_refusals(saved=False)
            raise
        self._complete_refusals(saved=True)

    def _flush_refusals_in_thread(self):
        with self.lock:
            try:
                self._flush_refusals()
            except sqlite3.Error:
                # Waiting requests receive the failure without logging request data.
                pass

    def export(self):
        with self.export_lock:
            with self.lock:
                self._flush_refusals()
                generation = self.generation
                if (
                    self.cached_export is not None
                    and self.cached_export[0] == generation
                ):
                    return self.cached_export[1]
                packed = self.archive.pack()
            snapshot = snapshot_bytes(packed)
            self.cached_export = (generation, snapshot)
            return snapshot

    def import_snapshot(self, raw):
        request_digest = hashlib.sha256(raw).digest()
        with self.import_lock:
            with self.lock:
                self._flush_refusals()
                if self.last_import == (self.generation, request_digest):
                    return
            packed, snapshot_version = unpack_snapshot(decode(raw))
            with tempfile.TemporaryDirectory(dir=self.directory) as directory:
                staged_path = Path(directory) / "restore.sqlite3"
                with closing(open_database(staged_path)) as replacement:
                    replacement.execute("PRAGMA synchronous = OFF")
                    replacement.executescript(SCHEMA)
                    state = load_snapshot(replacement, packed, snapshot_version)
                with staged_path.open("rb") as staged_file:
                    os.fsync(staged_file.fileno())
                archive = JournalArchive(prefix=packed)
                with self.lock:
                    self._flush_refusals()
                    # Closing the only connection checkpoints and removes the old WAL.
                    self.database.close()
                    try:
                        os.replace(staged_path, self.path)
                    finally:
                        self.database = open_live_database(self.path)
                    self.state = state
                    self.archive = archive
                    self.generation += 1
                    sync_directory(self.directory)
                    self.last_import = (self.generation, request_digest)
