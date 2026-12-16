import json
import re
import sqlite3
from bisect import bisect_left, bisect_right
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from operator import itemgetter
from threading import Lock
from typing import Callable
from urllib.parse import parse_qsl, unquote, urlsplit

from history import History, restore_stage_one_history
from policy import choose_upgrades
from storage import (
    FORMAT,
    LEGACY_FORMAT,
    Store,
    encode,
    open_archive,
    put_record,
    read_records,
    read_scan_exposures,
)
from validation import (
    ID,
    RequestError,
    conflict,
    decode_body,
    invalid,
    not_found,
    package_key,
    require_ecosystem,
    require_integer,
    require_string,
    validate_advisory,
    validate_change,
    validate_exploited,
    validate_freeze,
    validate_plan,
    validate_release,
    validate_reset,
    validate_scan,
    validate_token,
    validate_yank,
)
from versions import parse_version


def team_caller(team_id):
    return f"team:{team_id}"


def remedy_days(severity):
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    if severity >= 40:
        return 90
    return 180


def name_ecosystem(record):
    return record if "ecosystem" in record else {**record, "ecosystem": "plain"}


def release_key(record):
    package = package_key(record)
    return package, parse_version(package[0], record["version"])


def version_record_name(record):
    return "/".join((*package_key(record), record["version"]))


def package_inventory(packages):
    return {package_key(row): row["version"] for row in packages}


def parse_query(query):
    try:
        return parse_qsl(
            query, keep_blank_values=True, strict_parsing=True, errors="strict"
        )
    except ValueError:
        invalid("The query parameters are invalid.")


def compile_ranges(ecosystem, intervals):
    return tuple(
        tuple(
            None
            if interval[field] is None
            else parse_version(ecosystem, interval[field])
            for field in ("introduced", "fixed")
        )
        for interval in intervals
    )


def contains(intervals, version):
    return any(
        (introduced is None or introduced <= version)
        and (fixed is None or version < fixed)
        for introduced, fixed in intervals
    )


class State:
    def __init__(self):
        self.day = 0
        self.tokens = {}
        self.callers = {}
        self.used_tokens = set()
        self.deployments = {}
        self.deployment_ids = []
        self.inventory = {}
        self.via = {}
        self.deployments_by_package = defaultdict(set)
        self.releases = {}
        self.dependencies = {}
        self.yanked = set()
        self.freezes = {}
        self.advisories = {}
        self.advisories_by_package = defaultdict(set)
        self.advisories_by_ecosystem = defaultdict(set)
        self.advisory_order: list[str] = []
        self.advisory_bits: dict[str, int] = {}
        self.ecosystem_masks = defaultdict(int)
        self.ranges = {}
        self.fix_intervals = {}
        self.opened = {}
        self.opening_masks = {}
        self.dirty_openings: set[str] = set()
        self.plans = {}
        self.risk_by_deadline = {}
        self.history = History()

    @classmethod
    def load(cls, database):
        state = cls()
        metadata = read_records(database, "metadata")
        state.day = metadata.get("day", 0)
        require_integer(state.day, 0)
        state.history = History.load(database, metadata)
        require_integer(state.history.floor, 0, state.day)
        for caller, token in read_records(database, "token").items():
            if not isinstance(token, str) or token in state.callers:
                invalid("The exported callers are invalid.")
            state.set_token(caller, token)
        state.used_tokens.update(
            json.loads(key) for key in read_records(database, "used_token")
        )
        for release in read_records(database, "release").values():
            state.add_release(name_ecosystem(release))
        state.yanked.update(
            release_key(yank) for yank in read_records(database, "yank").values()
        )
        advisories = read_records(database, "advisory")
        order = read_records(database, "advisory_order")
        for advisory_id in [
            *sorted(advisories.keys() - order.keys()),
            *sorted(order, key=order.__getitem__),
        ]:
            state.add_advisory(name_ecosystem(advisories[advisory_id]))
        for deployment in read_records(database, "deployment").values():
            deployment["packages"] = [
                name_ecosystem(row) for row in deployment["packages"]
            ]
            state.add_deployment(deployment)
        for freeze in read_records(database, "freeze").values():
            state.add_freeze(freeze)
        # Publication opens exposures across the fleet once. A later scan can
        # record a new opening day for that pair or mark it closed with NULL.
        for advisory_id, deployments in read_records(
            database, "publication_openings"
        ).items():
            published_day = state.advisories[advisory_id]["published_day"]
            require_integer(published_day, 0, state.day)
            for deployment_id in deployments:
                state.opened[deployment_id][advisory_id] = published_day
        for deployment_id, advisory_id, opened_day in read_scan_exposures(database):
            if opened_day is None:
                state.opened[deployment_id].pop(advisory_id, None)
            else:
                day = int(opened_day)
                require_integer(day, 0, state.day)
                state.opened[deployment_id][advisory_id] = day
        for deployment_id, exposures in state.opened.items():
            for advisory_id, opened_day in exposures.items():
                state.adjust_risk(deployment_id, advisory_id, opened_day, 1)
                state.adjust_opening_mask(deployment_id, advisory_id, opened_day, True)
        state.deployment_ids = sorted(state.deployments)
        state.dirty_openings.update(state.deployment_ids)
        state.plans = {
            plan["day"]: {
                **plan,
                "upgrades": [name_ecosystem(row) for row in plan["upgrades"]],
            }
            for plan in read_records(database, "plan").values()
        }
        return state

    def set_token(self, caller, token):
        previous = self.tokens.get(caller)
        if previous is not None:
            del self.callers[previous]
        self.tokens[caller] = token
        self.callers[token] = caller
        self.used_tokens.add(token)

    def add_release(self, release):
        key = release_key(release)
        ecosystem = key[0][0]
        release = {**release, "requires": release.get("requires", [])}
        self.releases[key] = release
        self.dependencies[key] = tuple(
            (ecosystem, row["package"]) for row in release["requires"]
        )
        return release

    def add_advisory(self, advisory):
        advisory_id = advisory["advisory_id"]
        package = package_key(advisory)
        self.advisories[advisory_id] = advisory
        self.advisories_by_package[package].add(advisory_id)
        self.advisories_by_ecosystem[package[0]].add(advisory_id)
        bit = 1 << len(self.advisory_order)
        self.advisory_order.append(advisory_id)
        self.advisory_bits[advisory_id] = bit
        self.ecosystem_masks[package[0]] |= bit
        self.ranges[advisory_id] = compile_ranges(package[0], advisory["ranges"])
        self.fix_intervals[advisory_id] = remedy_days(advisory["severity"])

    def add_deployment(self, deployment):
        deployment_id = deployment["deployment_id"]
        self.deployments[deployment_id] = deployment
        inventory = package_inventory(deployment["packages"])
        self.inventory[deployment_id] = inventory
        for package in inventory:
            self.deployments_by_package[package].add(deployment_id)
        self.opened[deployment_id] = {}
        self.opening_masks[deployment_id] = {}

    def derive_via(self, inventory):
        edges = {
            package: tuple(
                target
                for target in self.dependencies[
                    package, parse_version(package[0], version)
                ]
                if target in inventory
            )
            for package, version in inventory.items()
        }
        required = {target for targets in edges.values() for target in targets}
        via: dict[tuple[str, str], list[str]] = {package: [] for package in inventory}
        for root in sorted(inventory.keys() - required):
            pending = [root]
            visited = set()
            while pending:
                package = pending.pop()
                if package in visited:
                    continue
                visited.add(package)
                via[package].append(root[1])
                pending.extend(edges[package])
        return via

    def current_via(self, deployment_id):
        if deployment_id not in self.via:
            self.via[deployment_id] = self.derive_via(self.inventory[deployment_id])
        return self.via[deployment_id]

    def add_freeze(self, freeze):
        intervals = self.freezes.setdefault(freeze["deployment_id"], [])
        start, end = freeze["from"], freeze["until"]
        left = bisect_left(intervals, start, key=itemgetter(0))
        if left and intervals[left - 1][1] + 1 >= start:
            left -= 1
            start = intervals[left][0]
        right = left
        while right < len(intervals) and intervals[right][0] <= end + 1:
            end = max(end, intervals[right][1])
            right += 1
        intervals[left:right] = [(start, end)]

    def is_frozen(self, deployment_id, day):
        intervals = self.freezes.get(deployment_id, ())
        index = bisect_right(intervals, day, key=itemgetter(0)) - 1
        return index >= 0 and day <= intervals[index][1]

    def adjust_risk(self, deployment_id, advisory_id, opened_day, sign):
        advisory = self.advisories[advisory_id]
        deadline = opened_day + self.fix_intervals[advisory_id]
        criticality = self.deployments[deployment_id]["criticality"]
        exploited = advisory["exploited_day"] is not None
        counts = self.risk_by_deadline.setdefault(deadline, [0, 0, 0])
        counts[0] += sign
        counts[1] += sign * exploited
        counts[2] += (
            sign * criticality * advisory["severity"] * (10 if exploited else 1)
        )
        if counts[0] == 0:
            del self.risk_by_deadline[deadline]

    def adjust_opening_mask(self, deployment_id, advisory_id, opened_day, is_open):
        masks = self.opening_masks[deployment_id]
        bit = self.advisory_bits[advisory_id]
        if is_open:
            masks[opened_day] = masks.get(opened_day, 0) | bit
        else:
            masks[opened_day] ^= bit
            if not masks[opened_day]:
                del masks[opened_day]
        self.dirty_openings.add(deployment_id)

    def checkpoint(self):
        return {
            "openings": {
                key: tuple(self.opening_masks[key].items())
                for key in self.dirty_openings
            },
            "risk": [
                (deadline, *counts)
                for deadline, counts in self.risk_by_deadline.items()
            ],
        }

    def update_exposure(self, deployment_id, advisory_id, is_open, day):
        opened = self.opened[deployment_id]
        if is_open == (advisory_id in opened):
            return False
        if is_open:
            opened[advisory_id] = day
            self.adjust_risk(deployment_id, advisory_id, day, 1)
            self.adjust_opening_mask(deployment_id, advisory_id, day, True)
        else:
            opened_day = opened.pop(advisory_id)
            self.adjust_risk(deployment_id, advisory_id, opened_day, -1)
            self.adjust_opening_mask(deployment_id, advisory_id, opened_day, False)
        return True

    def exposure_facts(self, advisory_id, day):
        advisory = self.advisories[advisory_id]
        exploited_day = advisory["exploited_day"]
        return (
            package_key(advisory),
            self.fix_intervals[advisory_id],
            exploited_day is not None and exploited_day <= day,
        )

    def exposure(
        self, deployment_id, advisory_id, opened_day, day, inventory=None, via=None
    ):
        (ecosystem, package), fix_interval, exploited = self.exposure_facts(
            advisory_id, day
        )
        deadline = opened_day + fix_interval
        if inventory is None:
            inventory = self.inventory[deployment_id]
        result = {
            "deployment_id": deployment_id,
            "advisory_id": advisory_id,
            "ecosystem": ecosystem,
            "package": package,
            "version": inventory[ecosystem, package],
            "opened_day": opened_day,
            "fix_by": deadline,
            "exploited": exploited,
            "overdue": day > deadline,
        }
        if via is not None:
            result["via"] = via[ecosystem, package]
        return result

    def planning_exposures(self, deployment_ids, day):
        # A fleet plan can visit the same advisory on every deployment. Resolve
        # its package and day-specific properties once for the whole plan.
        advisory_inputs = {
            advisory_id: self.exposure_facts(advisory_id, day)
            for advisory_id in self.advisories
        }
        exposures = []
        for deployment_id in deployment_ids:
            inventory = self.inventory[deployment_id]
            for advisory_id, opened_day in sorted(self.opened[deployment_id].items()):
                package, fix_interval, exploited = advisory_inputs[advisory_id]
                deadline = opened_day + fix_interval
                exposures.append(
                    {
                        "deployment_id": deployment_id,
                        "advisory_id": advisory_id,
                        "ecosystem": package[0],
                        "package": package[1],
                        "version": inventory[package],
                        "opened_day": opened_day,
                        "fix_by": deadline,
                        "exploited": exploited,
                        "overdue": day > deadline,
                    }
                )
        return exposures


@dataclass(frozen=True)
class Route:
    method: str
    pattern: re.Pattern[str]
    roles: tuple[str, ...]
    handler: str
    validator: Callable[[dict], None] | None = None
    resource: str | None = None

    def validate_mutation(self, headers, raw_body):
        assert self.validator is not None
        body = decode_body(raw_body)
        self.validator(body)
        require_integer(body["day"], 0)
        keys = headers.get_all("Idempotency-Key", [])
        if len(keys) != 1 or not 1 <= len(keys[0]) <= 200:
            invalid("An Idempotency-Key of 1 to 200 characters is required.")
        return body, keys[0]


ROUTES = (
    Route("POST", re.compile(r"/tokens"), ("ops",), "rotate_token", validate_token),
    Route(
        "POST", re.compile(r"/releases"), ("feed",), "publish_release", validate_release
    ),
    Route("POST", re.compile(r"/yanks"), ("feed",), "yank_release", validate_yank),
    Route(
        "POST",
        re.compile(r"/freezes"),
        ("ops", "team"),
        "create_freeze",
        validate_freeze,
    ),
    Route(
        "POST",
        re.compile(r"/advisories"),
        ("feed",),
        "publish_advisory",
        validate_advisory,
    ),
    Route(
        "POST",
        re.compile(r"/advisories/([^/]+)/exploited"),
        ("feed",),
        "flag_exploited",
        validate_exploited,
        "advisories",
    ),
    Route(
        "GET",
        re.compile(r"/advisories/([^/]+)"),
        ("ops",),
        "get_advisory",
        resource="advisories",
    ),
    Route(
        "POST",
        re.compile(r"/deployments/([^/]+)/scans"),
        ("scanner",),
        "report_scan",
        validate_scan,
        "deployments",
    ),
    Route(
        "POST",
        re.compile(r"/deployments/([^/]+)/changes"),
        ("ops",),
        "change_deployment",
        validate_change,
        "deployments",
    ),
    Route(
        "GET",
        re.compile(r"/deployments/([^/]+)"),
        ("ops", "team"),
        "get_deployment",
        resource="deployments",
    ),
    Route("GET", re.compile(r"/exposures"), ("ops", "team"), "get_exposures"),
    Route("POST", re.compile(r"/plans"), ("ops",), "create_plan", validate_plan),
    Route("GET", re.compile(r"/summary"), ("ops",), "get_summary"),
)


class Service:
    def __init__(self, filename, policy_mode="candidate"):
        self.store = Store(filename)
        self.state = State.load(self.store.db)
        self.policy_mode = policy_mode
        self.lock = Lock()
        self.import_lock = Lock()
        self.archive_cache: bytes | None = None
        self.import_cache: bytes | None = None

    def handle(self, method, target, headers, raw_body):
        try:
            parsed = urlsplit(target)
            path = unquote(parsed.path)
        except ValueError:
            path = ""
        try:
            if method == "GET" and path == "/health":
                return 200, encode({"status": "ok"})
            if method == "POST" and path == "/_test/import":
                self.import_state(raw_body)
                return 204, b""
            with self.lock:
                if method == "POST" and path == "/_test/reset":
                    self.reset(decode_body(raw_body))
                    return 204, b""
                if method == "GET" and path == "/_test/export":
                    if self.archive_cache is None:
                        self.archive_cache = encode(self.store.archive())
                    return 200, self.archive_cache
                return self.dispatch(
                    method, path, parsed.query if path else "", headers, raw_body
                )
        except RequestError as error:
            return error.status, encode(error.body)

    def authenticate(self, headers):
        values = headers.get_all("Authorization", [])
        if len(values) == 1 and values[0][:7].lower() == "bearer ":
            caller = self.state.callers.get(values[0][7:])
            if caller is not None:
                return caller
        raise RequestError(
            401, "unauthenticated", "A current bearer token is required."
        )

    def dispatch(self, method, path, query, headers, raw_body):
        caller = self.authenticate(headers)
        role, _, team_id = caller.partition(":")
        for route in ROUTES:
            if method != route.method:
                continue
            match = route.pattern.fullmatch(path)
            if match is not None:
                path_id = match[1] if route.resource is not None else ""
                break
        else:
            raise not_found()

        if role not in route.roles:
            raise RequestError(
                403, "forbidden", "This caller cannot perform the operation."
            )
        record = None
        if route.resource is not None:
            record = getattr(self.state, route.resource).get(path_id)
            if record is None or (role == "team" and record["team_id"] != team_id):
                refusal = not_found()
                if route.validator is not None:
                    self.remember_missing_record(
                        caller, path, route, headers, raw_body, refusal
                    )
                raise refusal
        if route.validator is None:
            result = getattr(self, route.handler)(team_id, query, record)
            return 200, encode(result)

        body, key = route.validate_mutation(headers, raw_body)
        return self.write(caller, key, path, body, route.handler, record)

    def remember_missing_record(self, caller, path, route, headers, raw_body, refusal):
        # Preserve a keyed 404 for a later retry after the record is created.
        # While the record is absent, its 404 takes precedence over key checks.
        try:
            body, key = route.validate_mutation(headers, raw_body)
        except RequestError:
            return
        if self.store.retry(caller, key) is None:
            with self.store.db:
                self.store.remember(
                    caller,
                    key,
                    path,
                    encode(body),
                    refusal.status,
                    encode(refusal.body),
                )
            self.archive_cache = self.import_cache = None

    def write(self, caller, key, path, body, handler, record):
        request = encode(body)
        previous = self.store.retry(caller, key)
        if previous is not None:
            previous_path, previous_request, status, response = previous
            if previous_path != path or previous_request != request:
                conflict(
                    "idempotency_key_reuse",
                    "The caller used this key for a different request.",
                )
            return status, response

        day = body["day"]
        try:
            with self.store.db:
                checkpoint = None
                previous_dirty = self.state.dirty_openings
                try:
                    if day < self.state.day:
                        conflict(
                            "stale_time", "The day precedes the highest accepted day."
                        )
                    if day > self.state.day:
                        checkpoint = self.state.checkpoint()
                        self.state.dirty_openings = set()
                    status, result = getattr(self, handler)(body, record, caller)
                except RequestError as error:
                    self.state.dirty_openings = previous_dirty
                    status, result = error.status, error.body
                else:
                    if checkpoint is not None:
                        previous_day = self.state.day
                        self.store.put("history_day", str(previous_day), checkpoint)
                        self.state.history.append_checkpoint(previous_day, checkpoint)
                        self.store.put("metadata", "day", day)
                        self.state.day = day
                response = encode(result)
                sequence = self.store.remember(
                    caller, key, path, request, status, response
                )
                if status == 200 and handler in ("report_scan", "change_deployment"):
                    deployment_id = result["deployment"]["deployment_id"]
                    self.store.put(
                        "history_revision", f"{deployment_id}/{day}", sequence
                    )
                    self.state.history.add_revision(deployment_id, day, sequence)
        except Exception:
            # The transaction rolled back. Rebuild the derived state before
            # releasing the lock so a later caller sees the committed snapshot.
            self.state = State.load(self.store.db)
            raise
        self.archive_cache = self.import_cache = None
        return status, response

    def reset(self, body):
        validate_reset(body)
        state = State()
        with self.store.db:
            self.store.clear()
            self.store.put("metadata", "reset", body)
            for role in ("feed", "scanner", "ops"):
                self.save_token(state, role, body[f"{role}_token"])
            for team in body["teams"]:
                self.save_token(state, team_caller(team["team_id"]), team["token"])
            for entry in body["deployments"]:
                record = {**entry, "packages": [], "last_scan_day": None}
                state.add_deployment(record)
                self.save_deployment(record)
        state.deployment_ids = sorted(state.deployments)
        state.history.base = {
            key: value.copy() for key, value in state.deployments.items()
        }
        self.state = state
        self.archive_cache = self.import_cache = None

    def import_state(self, raw_body):
        # Only one snapshot needs decoding at a time. Other endpoints can use
        # the old state while the replacement is read and checked.
        with self.import_lock:
            with self.lock:
                if raw_body == self.import_cache:
                    return
            body = decode_body(raw_body)
            with closing(open_archive(body)) as incoming:
                try:
                    state = State.load(incoming)
                    if body["format"] == LEGACY_FORMAT:
                        with incoming:
                            restore_stage_one_history(incoming, state, contains)
                    elif body["format"] != FORMAT:
                        self.bootstrap_history(incoming, state)
                except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
                    invalid("The exported state records are invalid.")
                with self.lock:
                    incoming.backup(self.store.db)
                    self.store.clear_retry_cache()
                    self.state = state
                    self.archive_cache = None
                    self.import_cache = raw_body

    def bootstrap_history(self, database, state):
        history = state.history
        history.floor = state.day
        history.base = {key: record.copy() for key, record in state.deployments.items()}
        with database:
            put_record(database, "metadata", "history_floor", history.floor)
            for key, record in history.base.items():
                put_record(database, "history_base", key, record)

    def save_token(self, state, caller, token):
        state.set_token(caller, token)
        self.store.put("token", caller, token)
        self.store.put("used_token", encode(token).decode("ascii"), None)

    def save_deployment(self, deployment):
        self.store.put("deployment", deployment["deployment_id"], deployment)

    def rotate_token(self, body, _record, _caller):
        if "team_id" in body:
            target = {"team_id": body["team_id"]}
            caller = team_caller(body["team_id"])
        else:
            target = {"role": body["role"]}
            caller = body["role"]
        if caller not in self.state.tokens:
            raise not_found()
        if body["token"] in self.state.used_tokens:
            conflict("token_taken", "That token is or was assigned to a caller.")
        self.save_token(self.state, caller, body["token"])
        return 200, {"token": {**target, "day": body["day"]}}

    def publish_release(self, body, _record, _caller):
        key = release_key(body)
        if key in self.state.releases:
            conflict("already_released", "That package version is already released.")
        release = self.state.add_release(name_ecosystem(body))
        self.store.put("release", version_record_name(release), release)
        return 201, {"release": release}

    def yank_release(self, body, _record, _caller):
        state = self.state
        key = release_key(body)
        release = state.releases.get(key)
        if release is None:
            conflict("unknown_release", "The requested package version is unreleased.")
        if key in state.yanked:
            conflict("already_yanked", "That release is already yanked.")
        yank = {field: release[field] for field in ("ecosystem", "package", "version")}
        yank["day"] = body["day"]
        state.yanked.add(key)
        self.store.put("yank", version_record_name(release), yank)
        return 200, {"yank": yank}

    def create_freeze(self, body, _record, caller):
        state = self.state
        deployment_id = body["deployment_id"]
        deployment = state.deployments.get(deployment_id)
        if deployment is None or caller not in (
            "ops",
            team_caller(deployment["team_id"]),
        ):
            raise not_found()
        state.add_freeze(body)
        name = "/".join(
            str(body[field]) for field in ("deployment_id", "from", "until", "day")
        )
        self.store.put("freeze", name, body)
        return 201, {"freeze": body}

    def publish_advisory(self, body, _record, _caller):
        state = self.state
        advisory_id, package = body["advisory_id"], package_key(body)
        if advisory_id in state.advisories:
            conflict("already_exists", "That advisory already exists.")
        day = body["day"]
        advisory = {key: value for key, value in body.items() if key != "day"}
        advisory.update(ecosystem=package[0], published_day=day, exploited_day=None)
        state.add_advisory(advisory)
        self.store.put("advisory", advisory_id, advisory)
        self.store.put("advisory_order", advisory_id, len(state.advisory_order) - 1)
        intervals = state.ranges[advisory_id]
        opened = []
        for deployment_id in state.deployments_by_package[package]:
            version = parse_version(package[0], state.inventory[deployment_id][package])
            if contains(intervals, version):
                state.update_exposure(deployment_id, advisory_id, True, day)
                opened.append(deployment_id)
        if opened:
            self.store.put("publication_openings", advisory_id, sorted(opened))
        return 201, {"advisory": advisory}

    def flag_exploited(self, body, advisory, _caller):
        state = self.state
        if advisory["exploited_day"] is not None:
            conflict(
                "already_exploited", "That advisory is already flagged as exploited."
            )
        advisory_id = advisory["advisory_id"]
        affected = [
            (deployment_id, opened[advisory_id])
            for deployment_id, opened in state.opened.items()
            if advisory_id in opened
        ]
        for deployment_id, opened_day in affected:
            state.adjust_risk(deployment_id, advisory_id, opened_day, -1)
        advisory["exploited_day"] = body["day"]
        for deployment_id, opened_day in affected:
            state.adjust_risk(deployment_id, advisory_id, opened_day, 1)
        self.store.put("advisory", advisory_id, advisory)
        return 200, {"advisory": advisory}

    def report_scan(self, body, deployment, _caller):
        state = self.state
        deployment_id = deployment["deployment_id"]
        packages = sorted(map(name_ecosystem, body["packages"]), key=package_key)
        inventory = package_inventory(packages)
        for row in packages:
            if release_key(row) not in state.releases:
                conflict(
                    "unknown_release",
                    "The scan references an unreleased package version.",
                )

        previous = state.inventory[deployment_id]
        for package in previous.keys() - inventory.keys():
            state.deployments_by_package[package].remove(deployment_id)
        for package in inventory.keys() - previous.keys():
            state.deployments_by_package[package].add(deployment_id)
        day = body["day"]
        opened: list[str] = []
        closed: list[str] = []
        for package in previous.keys() | inventory.keys():
            current = inventory.get(package)
            if previous.get(package) == current:
                continue
            version = (
                parse_version(package[0], current) if current is not None else None
            )
            for advisory_id in state.advisories_by_package[package]:
                is_open = version is not None and contains(
                    state.ranges[advisory_id], version
                )
                if state.update_exposure(deployment_id, advisory_id, is_open, day):
                    (opened if is_open else closed).append(advisory_id)
        self.store.save_scan_exposures(deployment_id, opened, closed, day)
        if inventory != previous:
            state.via.pop(deployment_id, None)
        state.inventory[deployment_id] = inventory
        deployment.update(packages=packages, last_scan_day=day)
        self.save_deployment(deployment)
        return 200, {"deployment": deployment}

    def change_deployment(self, body, deployment, _caller):
        state = self.state
        deployment_id = deployment["deployment_id"]
        criticality = body.get("criticality", deployment["criticality"])
        if criticality != deployment["criticality"]:
            opened = state.opened[deployment_id]
            for advisory_id, opened_day in opened.items():
                state.adjust_risk(deployment_id, advisory_id, opened_day, -1)
            deployment["criticality"] = criticality
            for advisory_id, opened_day in opened.items():
                state.adjust_risk(deployment_id, advisory_id, opened_day, 1)
        if "windows" in body:
            deployment["windows"] = body["windows"]
        self.save_deployment(deployment)
        return 200, {"deployment": deployment}

    def create_plan(self, body, _record, _caller):
        state = self.state
        day, slots = body["day"], body["slots"]
        if day in state.plans:
            conflict("already_planned", "A plan already exists for that day.")
        upgrades = []
        if slots:
            eligible_ids = [
                deployment_id
                for deployment_id in state.deployment_ids
                if not state.is_frozen(deployment_id, day)
            ]
            upgrades = choose_upgrades(
                day,
                slots,
                [state.deployments[deployment_id] for deployment_id in eligible_ids],
                [
                    {**release, "yanked": key in state.yanked}
                    for key, release in state.releases.items()
                ],
                list(state.advisories.values()),
                state.planning_exposures(eligible_ids, day),
                policy=self.policy_mode,
            )
        plan = {"day": day, "slots": slots, "upgrades": upgrades}
        state.plans[day] = plan
        self.store.put("plan", str(day), plan)
        return 201, {"plan": plan}

    def get_advisory(self, _team_id, _query, record):
        return {"advisory": record}

    def as_of(self, values):
        state = self.state
        if not values:
            return state.day
        if len(values) != 1 or not values[0].isascii() or not values[0].isdecimal():
            invalid("The as_of day must be an integer within the available history.")
        day = int(values[0])
        if not state.history.floor <= day <= state.day:
            invalid("The as_of day is outside the available history.")
        return day

    def deployment_at(self, deployment_id, day):
        state = self.state
        if day == state.day:
            return state.deployments[deployment_id]
        return state.history.deployment_at(self.store.db, deployment_id, day)

    def get_deployment(self, _team_id, query, record):
        day = self.as_of(
            [value for name, value in parse_query(query) if name == "as_of"]
        )
        return {"deployment": self.deployment_at(record["deployment_id"], day)}

    def get_exposures(self, team_id, query, _record):
        state = self.state
        pairs = parse_query(query)
        params = dict(pairs)
        deployment_id = params.get("deployment_id")
        if deployment_id is not None:
            deployment = state.deployments.get(deployment_id)
            if deployment is None or (team_id and deployment["team_id"] != team_id):
                raise not_found()
        as_of_values = [value for name, value in pairs if name == "as_of"]
        as_of_duplicates = max(0, len(as_of_values) - 1)
        if len(params) + as_of_duplicates != len(pairs) or params.keys() - {
            "deployment_id",
            "after",
            "limit",
            "ecosystem",
            "as_of",
        }:
            invalid("The exposure query has unexpected or repeated parameters.")
        limit = params.get("limit", "100")
        if not limit.isascii() or not limit.isdecimal() or not 1 <= int(limit) <= 500:
            invalid("The exposure limit must be an integer from 1 to 500.")
        limit = int(limit)
        ecosystem = params.get("ecosystem")
        matching_advisories = None
        if ecosystem is not None:
            require_ecosystem(ecosystem)
            matching_advisories = state.advisories_by_ecosystem.get(ecosystem, set())
        cursor_deployment, cursor_advisory = "", ""
        if "after" in params:
            parts = params["after"].split("/")
            if len(parts) != 2:
                invalid("An exposure cursor requires two IDs separated by a slash.")
            for part in parts:
                require_string(part, ID)
            cursor_deployment, cursor_advisory = parts

        day = self.as_of(as_of_values)
        historical = day != state.day
        ecosystem_mask = (
            None if ecosystem is None else state.ecosystem_masks.get(ecosystem, 0)
        )

        exposures: list[dict] = []
        deployment_ids = (
            [deployment_id] if deployment_id is not None else state.deployment_ids
        )
        for current_id in deployment_ids:
            if current_id < cursor_deployment:
                continue
            if team_id and state.deployments[current_id]["team_id"] != team_id:
                continue
            if historical:
                opened = state.history.openings_at(
                    current_id, day, state.advisory_order, ecosystem_mask
                )
                advisory_ids = sorted(opened)
            else:
                opened = state.opened[current_id]
                advisory_ids = sorted(
                    opened
                    if matching_advisories is None
                    else opened.keys() & matching_advisories
                )
            start = (
                bisect_right(advisory_ids, cursor_advisory)
                if current_id == cursor_deployment
                else 0
            )
            if start == len(advisory_ids):
                continue
            remaining = limit - len(exposures)
            if remaining == 0:
                return {"exposures": exposures, "has_more": True}
            if historical:
                inventory = package_inventory(
                    self.deployment_at(current_id, day)["packages"]
                )
                via = state.derive_via(inventory)
            else:
                inventory = state.inventory[current_id]
                via = state.current_via(current_id)
            for advisory_id in advisory_ids[start : start + remaining]:
                exposures.append(
                    state.exposure(
                        current_id,
                        advisory_id,
                        opened[advisory_id],
                        day,
                        inventory,
                        via,
                    )
                )
            if start + remaining < len(advisory_ids):
                return {"exposures": exposures, "has_more": True}
        return {"exposures": exposures, "has_more": False}

    def get_summary(self, _team_id, query, _record):
        state = self.state
        day = self.as_of(
            [value for name, value in parse_query(query) if name == "as_of"]
        )
        risk_rows = (
            ((deadline, *counts) for deadline, counts in state.risk_by_deadline.items())
            if day == state.day
            else state.history.risk_at(day)
        )
        open_exposures = overdue = exploited = risk = 0
        for deadline, count, exploited_count, weight in risk_rows:
            open_exposures += count
            exploited += exploited_count
            if day > deadline:
                overdue += count
                weight *= 5
            risk += weight
        return {
            "day": day,
            "open_exposures": open_exposures,
            "overdue": overdue,
            "exploited_open": exploited,
            "risk": risk,
        }
