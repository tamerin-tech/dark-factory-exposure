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
    Package,
    array,
    conflict,
    decode,
    encode,
    fields,
    find_route,
    integer,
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
from history import RiskCheckpoint


WIRE_VERSION = 4
SNAPSHOT_FORMAT = "exposure-journal-v4"
SNAPSHOT_VERSIONS = {
    "exposure-journal-v1": 1,
    "exposure-journal-v2": 2,
    "exposure-journal-v3": 3,
    SNAPSHOT_FORMAT: WIRE_VERSION,
}
MAX_SNAPSHOT_BYTES = 768 * 1024 * 1024
REFUSAL_BATCH_DELAY = 0.004

SCHEMA = """
CREATE TABLE IF NOT EXISTS seed (id INTEGER PRIMARY KEY CHECK (id = 1), body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS history_floor (day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stage3_floor (day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY,
    caller TEXT NOT NULL,
    idem TEXT NOT NULL,
    path TEXT NOT NULL,
    request BLOB NOT NULL,
    status INTEGER NOT NULL,
    response BLOB NOT NULL,
    wire_version INTEGER NOT NULL,
    risk_checkpoint BLOB,
    UNIQUE (caller, idem)
);
"""
INSERT_EVENT = "INSERT INTO events(caller, idem, path, request, status, response, wire_version, risk_checkpoint) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
SELECT_EVENTS = "SELECT caller, idem, path, request, status, response, wire_version, risk_checkpoint FROM events ORDER BY seq"


class JournalArchive:
    """Keep the portable journal compressed as requests commit."""

    def __init__(self, seed=None, prefix=b""):
        self.prefix = prefix
        self.compressed = bytearray()
        self.encoder = zlib.compressobj(level=1, wbits=31)
        if seed is not None:
            self.compressed.extend(self.encoder.compress(seed + b"\n"))

    def append(
        self, caller, key, path, request, status, response, wire_version, checkpoint
    ):
        metadata = (caller, key, path, status)
        encoded = encode(metadata if wire_version == 1 else (*metadata, wire_version))
        segments: tuple[bytes, ...] = (encoded, request, response)
        if checkpoint is not None:
            segments = (*segments, checkpoint)
        self.compressed.extend(self.encoder.compress(b"\t".join(segments) + b"\n"))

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
        return (
            self.caller,
            self.key,
            self.path,
            self.request,
            self.status,
            self.body,
            WIRE_VERSION,
            None,
        )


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
    database.execute("DELETE FROM history_floor")
    database.execute("DELETE FROM stage3_floor")
    if seed is not None:
        database.execute("INSERT INTO seed(id, body) VALUES (1, ?)", (seed,))


def saved_upgrades(response):
    return decode(response)["plan"]["upgrades"]


@dataclass(slots=True)
class ReplayScan:
    packages: dict[Package, str]
    encoded_packages: bytes
    known_releases: bool = False


def scan_decoder(state):
    @lru_cache(maxsize=1024)
    def packages_for(raw, legacy):
        records = decode(raw)
        validate_scan_packages(records, legacy=legacy)
        if encode(records) != raw:
            raise invalid("The snapshot contains a noncanonical scan.")
        packages = state.intern_inventory(
            dict(sorted((package_id(record), record["version"]) for record in records))
        )
        projected = [
            (
                {"package": package[1], "version": version}
                if legacy
                else package_record(package, version)
            )
            for package, version in packages.items()
        ]
        return ReplayScan(packages, encode(projected))

    return packages_for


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


def event_checkpoint(state, day, wire_version, raw):
    if (wire_version >= 3 and day > state.day) != (raw is not None):
        raise invalid("The snapshot has a missing or unexpected risk checkpoint.")
    return (
        RiskCheckpoint.from_record(decode(raw), state.day) if raw is not None else None
    )


def check_scan_event(
    state,
    resource_id,
    request,
    status,
    response,
    packages_for,
    wire_version,
    raw_checkpoint,
):
    day, scan = read_scan(request, packages_for, wire_version == 1)
    deployment = state.deployments[resource_id]
    try:
        state.check_day(day, scan=wire_version >= 4)
        if not scan.known_releases:
            # A successful lookup stays valid as replay adds releases.
            state.check_scan_releases(scan.packages)
            scan.known_releases = True
    except APIError as exc:
        expected_status, expected_response = exc.status, encode(exc.body)
    else:
        expected_status = 200
        if deployment.last_scan_day is not None and day < deployment.last_scan_day:
            expected_response = encode({"deployment": deployment.record()})
        else:
            empty = encode({"deployment": deployment.record(packages={}, scan_day=day)})
            expected_response = empty.replace(
                b'"packages":[]', b'"packages":' + scan.encoded_packages, 1
            )
    if status != expected_status or response != expected_response:
        raise invalid(
            "The snapshot contains a scan response that cannot be reproduced."
        )
    if status == 200:
        checkpoint = event_checkpoint(state, day, wire_version, raw_checkpoint)
        state.replay_scan(deployment, scan.packages, day, checkpoint)


def validate_saved_plan(state, request, response, wire_version):
    document = fields(decode(response), ("plan",))
    plan = fields(document["plan"], ("day", "slots", "upgrades"))
    if type(plan["day"]) is not int or type(plan["slots"]) is not int:
        raise invalid("The snapshot contains an invalid plan.")
    if plan["day"] != request["day"] or plan["slots"] != request["slots"]:
        raise invalid("The snapshot contains an invalid plan.")
    seen = set()
    slots = set()
    deployments: dict[str, dict] = {}
    for upgrade in array(plan["upgrades"], "upgrades"):
        required = ("deployment_id", "package", "version")
        fields(upgrade, required if wire_version == 1 else (*required, "ecosystem"))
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
        if wire_version < 3 and not state.closes_exposure(package, current, version):
            raise invalid("The snapshot contains an upgrade that closes no exposure.")
        deployments.setdefault(dep_id, {})[package] = version
        seen.add((dep_id, package))
        slots.add((package, dep_id) if package[0] == "plain" else (package, target))
    if len(slots) > plan["slots"]:
        raise invalid("The snapshot contains a plan that uses too many slots.")
    if wire_version >= 3:
        check_plan_dependencies(state, deployments)
    return plan["upgrades"]


def check_plan_dependencies(state, deployments):
    for deployment_id, upgrades in deployments.items():
        installed = {**state.deployments[deployment_id].packages, **upgrades}
        versions = {
            package: version_order(package[0], version)
            for package, version in installed.items()
        }
        for package, version in versions.items():
            ecosystem = package[0]
            for requirement in state.release_requirements.get((*package, version), ()):
                target = (ecosystem, requirement["package"])
                if package not in upgrades and target not in upgrades:
                    continue
                actual = versions.get(target)
                lower, upper = (
                    requirement["range"]["introduced"],
                    requirement["range"]["fixed"],
                )
                if (
                    actual is None
                    or (lower is not None and actual < version_order(ecosystem, lower))
                    or (upper is not None and actual >= version_order(ecosystem, upper))
                ):
                    raise invalid(
                        "The snapshot contains a plan with an unmet requirement."
                    )


def rebuild(database):
    seed = read_seed(database)
    state = State(decode(seed), replaying=True)
    floor = database.execute("SELECT day FROM history_floor").fetchone()
    state.history_floor = int(floor[0]) if floor is not None else 0
    floor = database.execute("SELECT day FROM stage3_floor").fetchone()
    state.stage3_floor = int(floor[0]) if floor is not None else 0
    archive = JournalArchive(seed)
    packages_for = scan_decoder(state)
    for row in database.execute(SELECT_EVENTS):
        caller, _, path, request, status, response, wire_version, raw_checkpoint = row
        if status in (200, 201):
            route, resource_id = find_route("POST", path)
            if route.operation == "scan":
                day, scan = read_scan(request, packages_for, wire_version == 1)
                checkpoint = event_checkpoint(state, day, wire_version, raw_checkpoint)
                state.replay_scan(
                    state.deployments[resource_id], scan.packages, day, checkpoint
                )
            else:
                body = decode(request)
                day = body["day"]
                checkpoint = event_checkpoint(state, day, wire_version, raw_checkpoint)
                outcome = state.prepare(
                    route.operation,
                    resource_id,
                    body,
                    lambda **_: saved_upgrades(response),
                    state.caller_by_identity(caller),
                )
                state.apply(outcome, day, checkpoint)
        archive.append(*row)
    state.finish_replay()
    return state, archive


def previous_response(operation, body, wire_version):
    if operation == "release" and wire_version < 3:
        release = dict(body["release"])
        release.pop("requires")
        if wire_version == 1:
            release.pop("ecosystem")
        return {"release": release}
    if operation in ("publish", "exploit") and wire_version < 4:
        omitted = {"amended_day", "withdrawn_day"}
        if wire_version == 1:
            omitted.add("ecosystem")
        return {
            "advisory": {
                name: value
                for name, value in body["advisory"].items()
                if name not in omitted
            }
        }
    if operation == "change" and wire_version == 1:
        deployment = body["deployment"]
        packages = [
            {"package": row["package"], "version": row["version"]}
            for row in deployment["packages"]
        ]
        return {"deployment": {**deployment, "packages": packages}}
    return body


def check_event(state, row, packages_for):
    identity, idem, path, request, status, response, wire_version, raw_checkpoint = row
    if (
        not isinstance(identity, str)
        or not isinstance(idem, str)
        or not 1 <= len(idem) <= 200
        or not isinstance(path, str)
        or type(status) is not int
        or status not in (200, 201, 404, 409)
        or (status not in (200, 201) and raw_checkpoint is not None)
    ):
        raise invalid("The snapshot contains an invalid journal record.")
    route, resource_id = find_route("POST", path)
    caller = state.caller_by_identity(identity)
    if (
        caller is None
        or route is None
        or (
            (wire_version == 1 and route.operation in ("freeze", "yank"))
            or (wire_version < 4 and route.operation in ("amend", "withdraw", "accept"))
        )
    ):
        raise invalid("The snapshot contains an invalid journal caller or operation.")
    try:
        state.authorize(route, caller, resource_id)
    except APIError as exc:
        raise invalid("The snapshot contains an unauthorized journal record.") from exc
    if route.operation == "scan":
        check_scan_event(
            state,
            resource_id,
            request,
            status,
            response,
            packages_for,
            wire_version,
            raw_checkpoint,
        )
        return
    body = decode(request)
    validate_request(
        route.operation,
        body,
        wire_version=wire_version,
        advisory_ecosystem=state.advisories[resource_id].package[0]
        if route.operation == "amend"
        else None,
    )
    try:
        accepted = state.prepare(
            route.operation,
            resource_id,
            body,
            lambda **_: validate_saved_plan(state, body, response, wire_version),
            caller,
        )
    except APIError as exc:
        if exc.status != status or encode(exc.body) != response:
            raise invalid(
                "The snapshot contains a journal response that cannot be reproduced."
            ) from exc
    else:
        expected = previous_response(route.operation, accepted.body, wire_version)
        if accepted.status != status or encode(expected) != response:
            raise invalid(
                "The snapshot contains a journal response that cannot be reproduced."
            )
        checkpoint = event_checkpoint(state, body["day"], wire_version, raw_checkpoint)
        state.apply(accepted, body["day"], checkpoint)


def snapshot_checksum(packed, floor, stage3_floor=None):
    digest = hashlib.sha256()
    if stage3_floor is not None:
        digest.update(encode((floor, stage3_floor)) + b"\n")
    elif floor is not None:
        digest.update(encode(floor) + b"\n")
    digest.update(packed)
    return digest.hexdigest()


def snapshot_bytes(packed, floor, stage3_floor):
    checksum = snapshot_checksum(packed, floor, stage3_floor).encode("ascii")
    journal = base64.b64encode(packed)
    return (
        b'{"format":"'
        + SNAPSHOT_FORMAT.encode()
        + b'","checksum":"'
        + checksum
        + b'","journal":"'
        + journal
        + b'","floor":'
        + encode(floor)
        + b',"stage3_floor":'
        + encode(stage3_floor)
        + b"}"
    )


def unpack_snapshot(document):
    fields(document, ("format", "checksum", "journal"), ("floor", "stage3_floor"))
    if (
        not isinstance(document["format"], str)
        or document["format"] not in SNAPSHOT_VERSIONS
        or not isinstance(document["journal"], str)
        or not isinstance(document["checksum"], str)
    ):
        raise invalid("The body is not an Exposure snapshot.")
    snapshot_version = SNAPSHOT_VERSIONS[document["format"]]
    if (snapshot_version >= 3) != ("floor" in document) or (
        (snapshot_version >= 4) != ("stage3_floor" in document)
    ):
        raise invalid("The snapshot history floor is invalid.")
    floor = integer(document["floor"], "history floor") if "floor" in document else None
    stage3_floor = (
        integer(document["stage3_floor"], "Stage 3 floor")
        if "stage3_floor" in document
        else None
    )
    try:
        packed = base64.b64decode(document["journal"], validate=True)
        checksum = snapshot_checksum(packed, floor, stage3_floor)
        matches = hmac.compare_digest(checksum, document["checksum"])
    except (ValueError, TypeError, binascii.Error) as exc:
        raise invalid("The snapshot encoding is invalid.") from exc
    if not matches:
        raise invalid("The snapshot checksum is invalid.")
    return packed, snapshot_version, floor, stage3_floor


def load_snapshot(database, packed, snapshot_version, floor, stage3_floor):
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream, transaction(database):
            seed = stream.readline(MAX_SNAPSHOT_BYTES + 1)
            if not seed.endswith(b"\n"):
                raise invalid("The snapshot is missing its initial state.")
            initial = decode(seed[:-1])
            if initial is not None:
                validate_reset(initial)
            state = State(initial, replaying=True)
            packages_for = scan_decoder(state)
            state.stage3_floor = stage3_floor or 0
            replace_seed(database, seed[:-1] if initial is not None else None)
            total = len(seed)
            previous_version = 1
            legacy_day = 0
            stage3_day = 0
            had_stage_two = False
            while line := stream.readline(MAX_SNAPSHOT_BYTES - total + 1):
                total += len(line)
                if total > MAX_SNAPSHOT_BYTES or not line.endswith(b"\n"):
                    raise invalid("The snapshot journal exceeds its size limit.")
                metadata, request, response, *extras = line[:-1].split(b"\t", 3)
                record = array(decode(metadata), "journal record", 4, 5)
                caller, idem, path, status = record[:4]
                wire_version = 1
                if len(record) == 5:
                    if (
                        type(record[4]) is not int
                        or not 2 <= record[4] <= snapshot_version
                    ):
                        raise invalid(
                            "The snapshot contains an unsupported journal record."
                        )
                    wire_version = record[4]
                if wire_version < previous_version or (extras and wire_version < 3):
                    raise invalid(
                        "The snapshot contains an unsupported journal record."
                    )
                previous_version = wire_version
                row = (
                    caller,
                    idem,
                    path,
                    request,
                    status,
                    response,
                    wire_version,
                    extras[0] if extras else None,
                )
                check_event(state, row, packages_for)
                database.execute(INSERT_EVENT, row)
                if wire_version < 3:
                    legacy_day = state.day
                    had_stage_two |= wire_version == 2
                if wire_version < 4:
                    stage3_day = state.day
            if (
                floor is not None
                and floor != legacy_day
                and (floor != 0 or had_stage_two)
            ):
                raise invalid("The snapshot history floor does not match its journal.")
            state.history_floor = (
                (legacy_day if snapshot_version == 2 else 0) if floor is None else floor
            )
            if snapshot_version == 3:
                state.stage3_floor = state.day
            elif state.stage3_floor not in (0, stage3_day):
                raise invalid("The snapshot Stage 3 floor does not match its journal.")
            database.execute(
                "INSERT INTO history_floor(day) VALUES (?)", (str(state.history_floor),)
            )
            database.execute(
                "INSERT INTO stage3_floor(day) VALUES (?)", (str(state.stage3_floor),)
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
        self.cached_plan: tuple[str, str, tuple[str, bytes, int, bytes]] | None = None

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
            self.cached_plan = None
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
        cached = self.cached_plan
        if cached is not None and cached[:2] == (caller.identity, key):
            prior = cached[2]
        else:
            prior = self.database.execute(
                "SELECT path, request, status, response FROM events WHERE caller = ? AND idem = ?",
                (caller.identity, key),
            ).fetchone()
        if prior is not None:
            prior_path, prior_request, status, response = prior
            if path != prior_path or request != prior_request:
                raise key_reuse()
            if operation == "plan" and status == 201:
                self.cached_plan = (caller.identity, key, prior)
            return status, response
        try:
            accepted = self.state.prepare(
                operation, resource_id, body, self.select_upgrades, caller
            )
        except APIError as exc:
            return self._defer_refusal(
                caller.identity, key, path, request, exc.status, encode(exc.body)
            )
        status, response = accepted.status, encode(accepted.body)
        checkpoint = self.state.checkpoint_for(body["day"])
        raw_checkpoint = encode(checkpoint.record()) if checkpoint is not None else None
        row = (
            caller.identity,
            key,
            path,
            request,
            status,
            response,
            WIRE_VERSION,
            raw_checkpoint,
        )
        with transaction(self.database):
            self._insert_refusals()
            self.database.execute(INSERT_EVENT, row)
        self.state.apply(accepted, body["day"], checkpoint)
        self._complete_refusals(saved=True)
        self.archive.append(*row)
        if operation == "plan":
            self.cached_plan = (caller.identity, key, (path, request, status, response))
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
                floor = self.state.history_floor
                stage3_floor = self.state.stage3_floor
            snapshot = snapshot_bytes(packed, floor, stage3_floor)
            self.cached_export = (generation, snapshot)
            return snapshot

    def import_snapshot(self, raw):
        request_digest = hashlib.sha256(raw).digest()
        with self.import_lock:
            with self.lock:
                self._flush_refusals()
                if self.last_import == (self.generation, request_digest):
                    return
            packed, snapshot_version, floor, stage3_floor = unpack_snapshot(decode(raw))
            with tempfile.TemporaryDirectory(dir=self.directory) as directory:
                staged_path = Path(directory) / "restore.sqlite3"
                with closing(open_database(staged_path)) as replacement:
                    replacement.execute("PRAGMA synchronous = OFF")
                    replacement.executescript(SCHEMA)
                    state = load_snapshot(
                        replacement, packed, snapshot_version, floor, stage3_floor
                    )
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
                    self.cached_plan = None
                    self.generation += 1
                    sync_directory(self.directory)
                    self.last_import = (self.generation, request_digest)
