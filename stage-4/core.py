import json
import re
import sqlite3
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from operator import itemgetter
from threading import Lock
from typing import Callable
from urllib.parse import parse_qsl, unquote, urlsplit

from history import History, decode_openings, restore_legacy_history
from policy import choose_upgrades
from storage import (
    LEGACY_FORMAT,
    PREVIOUS_FORMAT,
    STAGE_TWO_FORMATS,
    Store,
    encode,
    open_archive,
    put_record,
    read_records,
    read_scan_exposures,
)
from temporal import (
    OpeningDays,
    Timeline,
    compile_ranges,
    contains,
    remedy_days,
    summarize,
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
    validate_acceptance,
    validate_advisory,
    validate_amendment,
    validate_change,
    validate_exploited,
    validate_freeze,
    validate_plan,
    validate_release,
    validate_reset,
    validate_scan,
    validate_token,
    validate_withdrawal,
    validate_yank,
)
from versions import parse_version


def team_caller(team_id):
    return f"team:{team_id}"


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


@dataclass(frozen=True)
class PlanningExposures:
    """Ordered exposure rows, with the deployment ID supplied by the group."""

    groups: tuple[tuple[str, tuple[dict, ...]], ...]

    def __iter__(self) -> Iterator[dict]:
        for deployment_id, rows in self.groups:
            for row in rows:
                yield {**row, "deployment_id": deployment_id}


class State:
    def __init__(self):
        self.day = 0
        self.sequence = 0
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
        self.package_masks = defaultdict(int)
        self.ranges = {}
        self.fix_intervals = {}
        self.amendment_sequences: dict[str, int] = {}
        self.opened = {}
        self.opening_masks = {}
        self.dirty_openings: set[str] = set()
        self.planned_days: set[int] = set()
        self.history = History()
        self.timeline = Timeline()
        self.summaries = {}

    @classmethod
    def load(cls, database):
        state = cls()
        metadata = read_records(database, "metadata")
        state.day = metadata.get("day", 0)
        require_integer(state.day, 0)
        (state.sequence,) = database.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM retries"
        ).fetchone()
        state.history = History.load(database, metadata)
        for floor in (
            state.history.floor,
            state.history.known_floor,
            state.history.scan_floor,
        ):
            require_integer(floor, 0, state.day)
        state.timeline = Timeline.load(database, metadata)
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
        amendments = read_records(database, "amendment_openings")
        # A range amendment saves one current opening table for the advisory.
        # Scans after that amendment can replace individual opening days.
        for advisory_id, deployments in read_records(
            database, "publication_openings"
        ).items():
            advisory = state.advisories[advisory_id]
            if advisory["withdrawn_day"] is not None or advisory_id in amendments:
                continue
            published_day = advisory["published_day"]
            require_integer(published_day, 0, state.day)
            for deployment_id in deployments:
                state.opened[deployment_id][advisory_id] = published_day
        for advisory_id, amendment in amendments.items():
            if state.advisories[advisory_id]["withdrawn_day"] is not None:
                continue
            sequence = amendment["sequence"]
            require_integer(sequence, 1, state.sequence)
            state.amendment_sequences[advisory_id] = sequence
            for deployment_id, day in amendment["openings"].items():
                require_integer(day, 0, state.day)
                state.opened[deployment_id][advisory_id] = day
        for deployment_id, advisory_id, opened_day in read_scan_exposures(database):
            if state.advisories[advisory_id]["withdrawn_day"] is not None:
                continue
            amendment_sequence = state.amendment_sequences.get(advisory_id)
            if amendment_sequence is not None:
                sequence, separator, day_text = (opened_day or "").partition("/")
                if not separator or int(sequence) <= amendment_sequence:
                    continue
                opened_day = day_text or None
            if opened_day is None:
                state.opened[deployment_id].pop(advisory_id, None)
            else:
                day = int(opened_day)
                require_integer(day, 0, state.day)
                state.opened[deployment_id][advisory_id] = day
        for deployment_id, exposures in state.opened.items():
            for advisory_id, opened_day in exposures.items():
                state.adjust_opening_mask(deployment_id, advisory_id, opened_day, True)
        state.deployment_ids = sorted(state.deployments)
        state.dirty_openings.update(state.deployment_ids)
        # The committed retry response holds the complete plan. The separate
        # day index also accepts archives that stored a second copy there.
        state.planned_days = {
            int(name)
            for (name,) in database.execute(
                "SELECT name FROM records WHERE kind = 'plan'"
            )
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
        advisory.setdefault("amended_day", None)
        advisory.setdefault("withdrawn_day", None)
        advisory_id = advisory["advisory_id"]
        package = package_key(advisory)
        self.advisories[advisory_id] = advisory
        self.advisories_by_package[package].add(advisory_id)
        self.advisories_by_ecosystem[package[0]].add(advisory_id)
        bit = 1 << len(self.advisory_order)
        self.advisory_order.append(advisory_id)
        self.advisory_bits[advisory_id] = bit
        self.ecosystem_masks[package[0]] |= bit
        self.package_masks[package] |= bit
        self.ranges[advisory_id] = (
            compile_ranges(package[0], advisory["ranges"])
            if advisory["withdrawn_day"] is None
            else ()
        )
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
        }

    def update_exposure(self, deployment_id, advisory_id, is_open, day):
        opened = self.opened[deployment_id]
        if is_open == (advisory_id in opened):
            return False
        if is_open:
            opened[advisory_id] = day
            self.adjust_opening_mask(deployment_id, advisory_id, day, True)
        else:
            opened_day = opened.pop(advisory_id)
            self.adjust_opening_mask(deployment_id, advisory_id, opened_day, False)
        return True

    def exposure_facts(self, advisory_id, day, known=None):
        advisory = self.advisories[advisory_id]
        exploited_day = advisory["exploited_day"]
        fix_interval = self.fix_intervals[advisory_id]
        if day < self.day:
            revision = self.timeline.advisory_at(advisory_id, day)
            if revision is not None:
                fix_interval = remedy_days(revision.severity)
        return (
            package_key(advisory),
            fix_interval,
            exploited_day is not None
            and exploited_day <= day
            and (
                known is None
                or self.timeline.exploit_reports.get(advisory_id, 0) <= known
            ),
        )

    def exposure(
        self,
        deployment_id,
        advisory_id,
        opened_day,
        day,
        inventory=None,
        via=None,
        known=None,
    ):
        (ecosystem, package), fix_interval, exploited = self.exposure_facts(
            advisory_id, day, known
        )
        deadline = opened_day + fix_interval
        accepted_until = self.timeline.accepted_until(deployment_id, advisory_id, day)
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
            "overdue": accepted_until is None and day > deadline,
            "accepted_until": accepted_until,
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
        groups = []
        layouts: dict[tuple, tuple[dict, ...]] = {}
        for deployment_id in deployment_ids:
            inventory = self.inventory[deployment_id]
            accepted = self.timeline.accepted_on(deployment_id, day)
            layout = (
                tuple(inventory.items()),
                tuple(self.opening_masks[deployment_id].items()),
                tuple(accepted.items()),
            )
            if layout not in layouts:
                rows = []
                for advisory_id, opened_day in sorted(
                    self.opened[deployment_id].items()
                ):
                    package, fix_interval, exploited = advisory_inputs[advisory_id]
                    deadline = opened_day + fix_interval
                    accepted_until = accepted.get(advisory_id)
                    rows.append(
                        {
                            "advisory_id": advisory_id,
                            "ecosystem": package[0],
                            "package": package[1],
                            "version": inventory[package],
                            "opened_day": opened_day,
                            "fix_by": deadline,
                            "exploited": exploited,
                            "overdue": accepted_until is None and day > deadline,
                            "accepted_until": accepted_until,
                        }
                    )
                layouts[layout] = tuple(rows)
            groups.append((deployment_id, layouts[layout]))
        return PlanningExposures(tuple(groups))


@dataclass(frozen=True)
class Route:
    method: str
    pattern: re.Pattern[str]
    roles: tuple[str, ...]
    handler: str
    validator: Callable[..., None] | None = None
    resource: str | None = None

    def validate_mutation(self, headers, raw_body, record=None):
        assert self.validator is not None
        body = decode_body(raw_body)
        if self.validator is validate_amendment:
            validate_amendment(body, None if record is None else record["ecosystem"])
        else:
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
        "POST",
        re.compile(r"/advisories/([^/]+)/amendments"),
        ("feed",),
        "amend_advisory",
        validate_amendment,
        "advisories",
    ),
    Route(
        "POST",
        re.compile(r"/advisories/([^/]+)/withdrawal"),
        ("feed",),
        "withdraw_advisory",
        validate_withdrawal,
        "advisories",
    ),
    Route(
        "POST",
        re.compile(r"/acceptances"),
        ("ops", "team"),
        "accept_risk",
        validate_acceptance,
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

        body, key = route.validate_mutation(headers, raw_body, record)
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
                self.state.sequence = self.store.remember(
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
                    earliest = self.state.day
                    if handler == "report_scan":
                        earliest = max(self.state.history.scan_floor, earliest - 14)
                    if day < earliest:
                        message = (
                            "The scan day precedes the allowed window."
                            if handler == "report_scan"
                            else "The day precedes the highest accepted day."
                        )
                        conflict("stale_time", message)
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
                self.state.sequence = sequence
                if status in (200, 201):
                    if handler != "report_scan":
                        self.state.timeline.record(sequence, path, body, self.state.day)
                    self.state.summaries.clear()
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
        state.timeline = Timeline(body)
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
                    archive_format = body["format"]
                    if (
                        archive_format == LEGACY_FORMAT
                        or archive_format in STAGE_TWO_FORMATS
                    ):
                        with incoming:
                            restore_legacy_history(incoming, state)
                            if archive_format in STAGE_TWO_FORMATS:
                                state.history.floor = state.day
                                put_record(
                                    incoming, "metadata", "history_floor", state.day
                                )
                    elif archive_format == PREVIOUS_FORMAT:
                        with incoming:
                            state.history.known_floor = state.history.scan_floor = (
                                state.day
                            )
                            put_record(incoming, "metadata", "known_floor", state.day)
                            put_record(incoming, "metadata", "scan_floor", state.day)
                except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
                    invalid("The exported state records are invalid.")
                with self.lock:
                    incoming.backup(self.store.db)
                    self.store.clear_retry_cache()
                    self.state = state
                    self.archive_cache = None
                    self.import_cache = raw_body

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
        self.require_active_advisory(advisory)
        since = body.get("since", body["day"])
        if since < advisory["published_day"]:
            conflict("before_publication", "The exploit date precedes publication.")
        if advisory["exploited_day"] is not None:
            conflict(
                "already_exploited", "That advisory is already flagged as exploited."
            )
        advisory["exploited_day"] = since
        self.store.put("advisory", advisory["advisory_id"], advisory)
        return 200, {"advisory": advisory}

    def require_active_advisory(self, advisory):
        if advisory["withdrawn_day"] is not None:
            conflict("withdrawn", "That advisory has been withdrawn.")

    def amend_advisory(self, body, advisory, _caller):
        self.require_active_advisory(advisory)
        advisory_id = advisory["advisory_id"]
        day = body["day"]
        if "severity" in body:
            advisory["severity"] = body["severity"]
            self.state.fix_intervals[advisory_id] = remedy_days(body["severity"])
        if "ranges" in body:
            advisory["ranges"] = body["ranges"]
            self.state.ranges[advisory_id] = compile_ranges(
                advisory["ecosystem"], body["ranges"]
            )
            self.refresh_advisory_openings(advisory, day)
        advisory["amended_day"] = day
        self.store.put("advisory", advisory_id, advisory)
        return 200, {"advisory": advisory}

    def withdraw_advisory(self, body, advisory, _caller):
        self.require_active_advisory(advisory)
        state = self.state
        advisory_id = advisory["advisory_id"]
        day = body["day"]
        advisory["withdrawn_day"] = day
        state.ranges[advisory_id] = ()
        # The persisted withdrawal is terminal. It retires every current
        # opening when state is loaded, including entries from older archives.
        for deployment_id in state.deployments_by_package[package_key(advisory)]:
            state.update_exposure(deployment_id, advisory_id, False, day)
        self.store.put("advisory", advisory_id, advisory)
        return 200, {"advisory": advisory}

    def refresh_advisory_openings(self, advisory, day):
        state = self.state
        advisory_id = advisory["advisory_id"]
        package = package_key(advisory)
        ranges = state.ranges[advisory_id]
        coverage = {}
        changed = False
        openings = {}
        for deployment_id in state.deployments_by_package[package]:
            current = state.inventory[deployment_id][package]
            if current not in coverage:
                coverage[current] = bool(ranges) and contains(
                    ranges, parse_version(package[0], current)
                )
            is_open = coverage[current]
            if state.update_exposure(deployment_id, advisory_id, is_open, day):
                changed = True
            if is_open:
                openings[deployment_id] = state.opened[deployment_id][advisory_id]
        if changed:
            sequence = state.sequence + 1
            self.store.put(
                "amendment_openings",
                advisory_id,
                {"sequence": sequence, "openings": openings},
            )
            state.amendment_sequences[advisory_id] = sequence

    def accept_risk(self, body, _record, caller):
        state = self.state
        deployment_id, advisory_id = body["deployment_id"], body["advisory_id"]
        deployment = state.deployments.get(deployment_id)
        if deployment is None or caller not in (
            "ops",
            team_caller(deployment["team_id"]),
        ):
            raise not_found()
        if advisory_id not in state.opened[deployment_id]:
            conflict(
                "not_exposed", "The deployment has no open exposure to that advisory."
            )
        return 201, {
            "acceptance": {
                "deployment_id": deployment_id,
                "advisory_id": advisory_id,
                "from": body["day"],
                "until": body["until"],
            }
        }

    def report_scan(self, body, deployment, _caller):
        state = self.state
        deployment_id = deployment["deployment_id"]
        for row in body["packages"]:
            if release_key(row) not in state.releases:
                conflict(
                    "unknown_release",
                    "The scan references an unreleased package version.",
                )

        day = body["day"]
        observation = state.timeline.add_scan(
            deployment_id,
            day,
            state.sequence + 1,
            max(state.day, day),
            body["packages"],
        )
        inventory = dict(observation.inventory)
        packages = [
            {"ecosystem": ecosystem, "package": name, "version": version}
            for (ecosystem, name), version in observation.inventory
        ]
        if day < state.day:
            self.correct_late_scan(deployment_id, day)
            if (
                deployment["last_scan_day"] is None
                or day >= deployment["last_scan_day"]
            ):
                self.install_scan(deployment, packages, inventory, day)
            return 200, {"deployment": deployment}

        previous = state.inventory[deployment_id]
        openings = OpeningDays(state.opening_masks[deployment_id].items())
        mask = openings.mask
        for package in previous.keys() | inventory.keys():
            current = inventory.get(package)
            if previous.get(package) == current:
                continue
            mask &= ~state.package_masks[package]
            mask |= state.timeline.covered_package(
                state, package, current, state.timeline.package_phases.get(package)
            )
        if openings.replace(mask, day):
            self.save_deployment_openings(deployment_id, openings.days)
        self.install_scan(deployment, packages, inventory, day)
        return 200, {"deployment": deployment}

    def correct_late_scan(self, deployment_id, day):
        state = self.state
        masks, patch = state.timeline.correct_openings(state, deployment_id, day)
        state.history.save_patch(self.store.db, deployment_id, state.day, patch)
        self.save_deployment_openings(deployment_id, masks)

    def save_deployment_openings(self, deployment_id, masks):
        state = self.state
        previous = state.opening_masks[deployment_id]
        if previous == masks:
            return
        closed = decode_openings(
            ((day, mask & ~masks.get(day, 0)) for day, mask in previous.items()),
            state.advisory_order,
        )
        opened = decode_openings(
            ((day, mask & ~previous.get(day, 0)) for day, mask in masks.items()),
            state.advisory_order,
        )
        rows = []
        sequence_prefix = f"{state.sequence + 1}/"
        for advisory_id in closed.keys() | opened.keys():
            opening = opened.get(advisory_id)
            day_text = str(opening) if opening is not None else None
            if advisory_id in state.amendment_sequences:
                day_text = sequence_prefix + (day_text or "")
            rows.append((deployment_id, advisory_id, day_text))
        self.store.save_opening_rows(rows)
        current = state.opened[deployment_id]
        for advisory_id in closed:
            current.pop(advisory_id)
        current.update(opened)
        state.opening_masks[deployment_id] = masks
        state.dirty_openings.add(deployment_id)

    def install_scan(self, deployment, packages, inventory, day):
        state = self.state
        deployment_id = deployment["deployment_id"]
        previous = state.inventory[deployment_id]
        for package in previous.keys() - inventory.keys():
            state.deployments_by_package[package].remove(deployment_id)
        for package in inventory.keys() - previous.keys():
            state.deployments_by_package[package].add(deployment_id)
        if inventory != previous:
            state.via.pop(deployment_id, None)
        state.inventory[deployment_id] = inventory
        deployment.update(packages=packages, last_scan_day=day)
        self.save_deployment(deployment)

    def change_deployment(self, body, deployment, _caller):
        deployment.update({key: value for key, value in body.items() if key != "day"})
        self.save_deployment(deployment)
        return 200, {"deployment": deployment}

    def create_plan(self, body, _record, _caller):
        state = self.state
        day, slots = body["day"], body["slots"]
        if day in state.planned_days:
            conflict("already_planned", "A plan already exists for that day.")
        upgrades = []
        if slots:
            weekday = day % 7
            eligible_ids = [
                deployment_id
                for deployment_id in state.deployment_ids
                if weekday in state.deployments[deployment_id]["windows"]
                and not state.is_frozen(deployment_id, day)
            ]
            upgrades = choose_upgrades(
                day,
                slots,
                [state.deployments[deployment_id] for deployment_id in eligible_ids],
                [
                    {**release, "yanked": key in state.yanked}
                    for key, release in state.releases.items()
                ],
                [
                    advisory
                    for advisory in state.advisories.values()
                    if advisory["withdrawn_day"] is None
                ],
                state.planning_exposures(eligible_ids, day),
                policy=self.policy_mode,
            )
        plan = {"day": day, "slots": slots, "upgrades": upgrades}
        state.planned_days.add(day)
        self.store.put("plan", str(day), None)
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

    def read_time(self, as_of, known):
        day = self.as_of(as_of)
        state = self.state
        if not known:
            return day, state.day
        if (
            not as_of
            or len(known) != 1
            or not known[0].isascii()
            or not known[0].isdecimal()
        ):
            invalid("Specify one integer known day together with as_of.")
        knowledge_day = int(known[0])
        if not max(day, state.history.known_floor) <= knowledge_day <= state.day:
            invalid("The known day is outside the available history.")
        return day, knowledge_day

    def deployment_at(self, deployment_id, day):
        state = self.state
        if day == state.day:
            return state.deployments[deployment_id]
        observation = state.timeline.scan_at(deployment_id, day, state.day)
        settings = state.timeline.settings_at(deployment_id, day)
        return {
            **settings,
            "packages": [
                {"ecosystem": ecosystem, "package": name, "version": version}
                for (ecosystem, name), version in observation.inventory
            ]
            if observation
            else [],
            "last_scan_day": observation.day if observation else None,
        }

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
        known_values = [value for name, value in pairs if name == "known"]
        clock_duplicates = max(0, len(as_of_values) - 1) + max(0, len(known_values) - 1)
        if len(params) + clock_duplicates != len(pairs) or params.keys() - {
            "deployment_id",
            "after",
            "limit",
            "ecosystem",
            "as_of",
            "known",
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

        day, known = self.read_time(as_of_values, known_values)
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
                opened = decode_openings(
                    state.history.masks_at(current_id, day, known),
                    state.advisory_order,
                    ecosystem_mask,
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
                observation = state.timeline.scan_at(current_id, day, known)
                inventory = dict(observation.inventory) if observation else {}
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
                        known,
                    )
                )
            if start + remaining < len(advisory_ids):
                return {"exposures": exposures, "has_more": True}
        return {"exposures": exposures, "has_more": False}

    def get_summary(self, _team_id, query, _record):
        state = self.state
        pairs = parse_query(query)
        clock = self.read_time(
            [value for name, value in pairs if name == "as_of"],
            [value for name, value in pairs if name == "known"],
        )
        if clock not in state.summaries:
            if len(state.summaries) >= 128:
                state.summaries.clear()
            state.summaries[clock] = summarize(state, *clock)
        return state.summaries[clock]
