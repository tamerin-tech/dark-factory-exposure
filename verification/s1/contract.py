"""Specification-based, black-box checks for the Stage 1 HTTP service."""

import argparse
import copy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http.client import HTTPConnection
from itertools import count
import json
import sys
from threading import Barrier
from time import monotonic
from urllib.parse import urlencode, urlsplit


MISSING = object()
RELEASE = "/releases"
ADVISORY = "/advisories"
FLAG = "/advisories/A1/exploited"
DEPLOYMENT = "/deployments/D1"
SCAN = f"{DEPLOYMENT}/scans"
CHANGE = f"{DEPLOYMENT}/changes"
ROTATE = "/tokens"
PLAN = "/plans"
EXPOSURES = "/exposures"
SUMMARY = "/summary"
RESET = "/_test/reset"
EXPORT = "/_test/export"
IMPORT = "/_test/import"
KNOWN_BEARERS = set()


def caller(name):
    """Produce a short synthetic bearer value for a fixture caller."""
    value = f"v-{name}"
    KNOWN_BEARERS.add(value)
    return value


def redacted(message):
    for value in sorted(KNOWN_BEARERS, key=len, reverse=True):
        message = message.replace(value, "<redacted>")
    return message


def reset_body(deployments=2, teams=2):
    return {
        "teams": [
            {"team_id": f"T{i}", "token": caller(f"team{i}")}
            for i in range(1, teams + 1)
        ],
        "deployments": [
            {
                "deployment_id": f"D{i}",
                "team_id": f"T{1 + (i - 1) % teams}",
                "criticality": 3,
                "windows": [0, 1, 2, 3, 4, 5, 6],
            }
            for i in range(1, deployments + 1)
        ],
        **{f"{role}_token": caller(role) for role in ("feed", "scanner", "ops")},
    }


def release(package="lib-test", version="1.9.0", day=0):
    return {"package": package, "version": version, "day": day}


def installed(package="lib-test", version="1.9.0"):
    return {"package": package, "version": version}


def advisory(advisory_id="A1", package="lib-test", severity=90, day=0):
    return {
        "advisory_id": advisory_id,
        "package": package,
        "ranges": [{"introduced": "1.0.0", "fixed": "1.10.0"}],
        "severity": severity,
        "likelihood": 120,
        "day": day,
    }


def query(path, **params):
    return f"{path}?{urlencode(params)}"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def equal(actual, expected, context):
    require(
        type(actual) is type(expected) and actual == expected,
        f"{context}: expected {expected!r}, observed {actual!r}",
    )


def named(actual, expected, context):
    if isinstance(expected, dict):
        require(isinstance(actual, dict), f"{context}: expected an object")
        for field, value in expected.items():
            require(field in actual, f"{context}: missing field {field}")
            named(actual[field], value, f"{context}.{field}")
    elif isinstance(expected, list):
        require(isinstance(actual, list), f"{context}: expected a list")
        equal(len(actual), len(expected), f"{context} length")
        for index, (item, value) in enumerate(zip(actual, expected)):
            named(item, value, f"{context}[{index}]")
    else:
        equal(actual, expected, context)


@dataclass(frozen=True)
class Response:
    status: int
    body: object
    elapsed: float
    content_type: str

    def answer(self):
        return self.status, self.body


class Http:
    def __init__(self, url):
        target = urlsplit(url)
        require(target.scheme == "http" and target.hostname, "expected an HTTP URL")
        self.hostname = target.hostname
        self.port = target.port or 80
        self.serial = count()
        self.slowest = 0.0
        self.slowest_transfer = 0.0

    def request(self, method, path, who=None, body=MISSING, *, key=MISSING):
        headers = {}
        if who is not None:
            headers["Authorization"] = f"Bearer {caller(who)}"
        if key is not MISSING:
            headers["Idempotency-Key"] = key
        payload = None
        if body is not MISSING:
            payload = body if isinstance(body, bytes) else json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        timed_transfer = method == "POST" and path in (RESET, IMPORT)
        limit = 5 if timed_transfer else 0.5
        connection = HTTPConnection(self.hostname, self.port, timeout=limit)
        started = monotonic()
        try:
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            status = response.status
            content_type = response.getheader("Content-Type", "")
            data = response.read()
        except OSError as error:
            raise AssertionError(f"{method} {path}: HTTP {type(error).__name__}") from None
        finally:
            connection.close()
        elapsed = monotonic() - started
        require(elapsed <= limit, f"{method} {path}: {elapsed:.3f}s exceeds {limit}s")
        if timed_transfer:
            self.slowest_transfer = max(self.slowest_transfer, elapsed)
        else:
            self.slowest = max(self.slowest, elapsed)
        try:
            answer = json.loads(data) if data else None
        except (ValueError, UnicodeError):
            answer = "<response is not JSON>"
        return Response(status, answer, elapsed, content_type)

    def post(self, path, who, body, *, key=None):
        if key is None:
            key = f"case-{next(self.serial)}"
        return self.request("POST", path, who, body, key=key)

    def get(self, path, who):
        return self.request("GET", path, who)

    def reset(self, body=None):
        response = self.request("POST", RESET, body=reset_body() if body is None else body)
        good(response, 204, RESET)


def good(response, status, where, expected=MISSING):
    equal(response.status, status, f"{where} status")
    if expected is not MISSING:
        named(response.body, expected, where)
    if status == 204:
        equal(response.body, None, f"{where} body")
    return response.body


def error(response, status, code, where):
    equal(response.status, status, f"{where} status")
    require(
        isinstance(response.body, dict) and set(response.body) == {"error"},
        f"{where}: expected error envelope",
    )
    item = response.body["error"]
    require(
        isinstance(item, dict) and set(item) == {"code", "message"},
        f"{where}: expected code and message",
    )
    equal(item["code"], code, f"{where} error code")
    require(isinstance(item["message"], str), f"{where}: error message is not text")


def reject(response, where):
    error(response, 422, "validation_failed", where)


def read_summary(http, day, open_exposures=0, overdue=0, exploited_open=0, risk=0):
    return good(
        http.get(SUMMARY, "ops"),
        200,
        SUMMARY,
        {
            "day": day,
            "open_exposures": open_exposures,
            "overdue": overdue,
            "exploited_open": exploited_open,
            "risk": risk,
        },
    )


def startup_and_auth(http):
    good(http.get("/health", None), 200, "health")
    http.reset()
    read_summary(http, 0)
    empty = reset_body()["deployments"][0]
    good(
        http.get(DEPLOYMENT, "team1"),
        200,
        "own unscanned deployment",
        {"deployment": {**empty, "packages": [], "last_scan_day": None}},
    )
    for method, path, authorized in (
        ("POST", RELEASE, {"feed"}),
        ("POST", ADVISORY, {"feed"}),
        ("POST", FLAG, {"feed"}),
        ("GET", "/advisories/A1", {"ops"}),
        ("POST", SCAN, {"scanner"}),
        ("GET", DEPLOYMENT, {"ops", "team1", "team2"}),
        ("POST", CHANGE, {"ops"}),
        ("GET", EXPOSURES, {"ops", "team1", "team2"}),
        ("POST", ROTATE, {"ops"}),
        ("POST", PLAN, {"ops"}),
        ("GET", SUMMARY, {"ops"}),
    ):
        for who in (None, "unknown"):
            response = http.request(method, path, who)
            error(response, 401, "unauthenticated", f"{method} {path} authentication")
        for who in {"ops", "feed", "scanner", "team1", "team2"} - authorized:
            response = http.request(method, path, who)
            error(response, 403, "forbidden", f"{method} {path} with wrong role")
    for path, who in (
        (DEPLOYMENT, "team2"),
        ("/deployments/unlisted", "ops"),
        ("/advisories/unlisted", "ops"),
        (query(EXPOSURES, deployment_id="D1"), "team2"),
        (query(EXPOSURES, deployment_id="unlisted"), "ops"),
    ):
        error(http.get(path, who), 404, "not_found", f"inaccessible GET {path}")


def lifecycle(http):
    http.reset()
    for version, day in (("1.9.0", 0), ("1.10.0", 0), ("2.0.0", 0)):
        body = release(version=version, day=day)
        good(http.post(RELEASE, "feed", body), 201, RELEASE, {"release": body})
    second = release(package="a-pkg", version="0.0.0", day=0)
    good(http.post(RELEASE, "feed", second), 201, RELEASE)
    error(http.post(RELEASE, "feed", release()), 409, "already_released", RELEASE)
    scan = {"day": 1, "packages": [installed(), installed("a-pkg", "0.0.0")]}
    expected_scan = {
        "deployment": {
            **reset_body()["deployments"][0],
            "packages": list(reversed(scan["packages"])),
            "last_scan_day": 1,
        }
    }
    good(http.post(SCAN, "scanner", scan), 200, SCAN, expected_scan)
    good(http.get(DEPLOYMENT, "team1"), 200, DEPLOYMENT, expected_scan)
    read_summary(http, 1)
    severities = (0, 39, 40, 69, 70, 89, 90, 100)
    for index, severity in enumerate(severities, 1):
        body = advisory(f"A{index}", severity=severity, day=2)
        expected = {field: value for field, value in body.items() if field != "day"}
        expected.update(published_day=2, exploited_day=None)
        good(http.post(ADVISORY, "feed", body), 201, ADVISORY, {"advisory": expected})
        good(http.get(f"/advisories/A{index}", "ops"), 200, "read advisory", {"advisory": expected})
    future = advisory("A9", package="future", day=2)
    good(http.post(ADVISORY, "feed", future), 201, "advisory on unreleased package")
    error(
        http.post(ADVISORY, "feed", advisory(day=2)),
        409,
        "already_exists",
        "duplicate advisory",
    )
    expected_open = [
        {
            "deployment_id": "D1",
            "advisory_id": f"A{index}",
            "package": "lib-test",
            "version": "1.9.0",
            "opened_day": 2,
            "fix_by": 2 + allowance,
            "exploited": False,
            "overdue": False,
        }
        for index, allowance in enumerate((180, 180, 90, 90, 30, 30, 7, 7), 1)
    ]
    good(
        http.get(EXPOSURES, "ops"),
        200,
        "published exposures",
        {"exposures": expected_open, "has_more": False},
    )
    good(
        http.get(EXPOSURES, "team2"),
        200,
        "team filtering",
        {"exposures": [], "has_more": False},
    )
    good(
        http.post("/advisories/A8/exploited", "feed", {"day": 3}),
        200,
        "first exploited flag",
        {"advisory": {"exploited_day": 3}},
    )
    error(
        http.post("/advisories/A8/exploited", "feed", {"day": 4}),
        409,
        "already_exploited",
        "repeated exploited flag",
    )
    read_summary(http, 3, 8, 0, 1, (sum(severities) + 900) * 3)
    good(
        http.post(CHANGE, "ops", {"day": 9, "criticality": 5, "windows": [2, 3]}),
        200,
        CHANGE,
        {"deployment": {"criticality": 5, "windows": [2, 3], "last_scan_day": 1}},
    )
    read_summary(http, 9, 8, 0, 1, (sum(severities) + 900) * 5)
    good(
        http.post(PLAN, "ops", {"slots": 0, "day": 10}),
        201,
        "zero-slot plan advances day",
        {"plan": {"day": 10, "slots": 0, "upgrades": []}},
    )
    read_summary(http, 10, 8, 2, 1, (sum(severities) + 900 + 4 * (90 + 1000)) * 5)
    good(
        http.post(SCAN, "scanner", {"day": 11, "packages": [installed(version="1.10.0")]}),
        200,
        "exclusive fixed boundary",
    )
    read_summary(http, 11)
    good(http.post(SCAN, "scanner", {**scan, "day": 12}), 200, "reopen exposure")
    page = good(http.get(EXPOSURES, "team1"), 200, "reopened exposure")
    row = page["exposures"][-1]
    named(row, {"advisory_id": "A8", "opened_day": 12, "fix_by": 19, "exploited": True}, "reopened")
    good(http.post(SCAN, "scanner", {"day": 12, "packages": []}), 200, "empty scan")
    read_summary(http, 12)
    error(
        http.post(SCAN, "scanner", {"day": 13, "packages": [installed(version="1.99.0")]}),
        409,
        "unknown_release",
        "unreleased scan version",
    )
    read_summary(http, 12)


def shape_cases(value, path=()):
    """Delete, replace or add one member independently at each depth."""
    if isinstance(value, dict):
        yield path + ("unexpected",), "extra member", 1
        for key, item in value.items():
            here = path + (key,)
            yield here, "missing", MISSING
            yield from shape_cases(item, here)
        if path:
            yield path, "list for object", []
            yield path, "null for object", None
    elif isinstance(value, list):
        yield path, "object for list", {}
        yield path, "null for list", None
        for index, item in enumerate(value):
            yield from shape_cases(item, path + (index,))
    elif isinstance(value, str):
        yield path, "integer for string", 7
        yield path, "null for string", None
        yield path, "empty string", ""
    elif type(value) is int:
        yield path, "string for integer", str(value)
        yield path, "boolean for integer", False
        yield path, "float for integer", float(value)
        yield path, "null for integer", None


def replaced(body, path, value):
    result = copy.deepcopy(body)
    parent = result
    for part in path[:-1]:
        parent = parent[part]
    if value is MISSING:
        del parent[path[-1]]
    else:
        parent[path[-1]] = value
    return result


def fields(body, overrides):
    """Combine structural and explicitly selected semantic validation mutations."""
    for path, label, bad in shape_cases(body):
        if path[-1] == "criticality" and label == "missing" and "windows" in body:
            continue
        yield path, label, bad
    for path, cases in overrides:
        for label, bad in cases:
            yield path, label, bad


BAD_ID = (
    ("overlong ID", "A" * 65),
    ("invalid ID character", "A!"),
    ("terminal newline", "A\n"),
)
BAD_PACKAGE = (
    ("overlong package", "a" * 65),
    ("invalid initial character", "-a"),
    ("uppercase package", "A"),
    ("terminal newline", "a\n"),
)
BAD_VERSION = (
    ("four components", "1.2.3.4"),
    ("two components", "1.2"),
    ("overlong component", "1.1234567890.0"),
    ("leading zero", "01.0.0"),
    ("signed component", "1.-2.0"),
    ("non-ASCII digit", "1.٢.3"),
    ("terminal newline", "1.2.3\n"),
)
BAD_DAY = (("negative day", -1),)
BAD_CRITICALITY = (("below minimum", 0), ("above maximum", 6))
BAD_WINDOWS = (
    ("empty windows", []),
    ("repeated window", [0, 0]),
    ("negative window", [-1]),
    ("high window", [7]),
)


def validation(http):
    http.reset()
    good(http.post(ADVISORY, "feed", advisory()), 201, "setup")
    one_team = reset_body(deployments=1, teams=1)
    for path, who, body, overrides in (
        (RELEASE, "feed", release(version="1.0.1"), [
            (("day",), BAD_DAY), (("package",), BAD_PACKAGE), (("version",), BAD_VERSION),
        ]),
        (ADVISORY, "feed", advisory("A2"), [
            (("day",), BAD_DAY), (("package",), BAD_PACKAGE), (("advisory_id",), BAD_ID),
            (("ranges",), [
                ("empty ranges", []),
                ("too many ranges", [{"introduced": None, "fixed": None}] * 11),
            ]),
            (("ranges", 0, "introduced"), (*BAD_VERSION, ("reversed interval", "2.0.0"))),
            (("ranges", 0, "fixed"), (*BAD_VERSION, ("empty interval", "1.0.0"))),
            (("severity",), [("negative severity", -1), ("high severity", 101)]),
            (("likelihood",), [("negative likelihood", -1), ("high likelihood", 1001)]),
        ]),
        (FLAG, "feed", {"day": 0}, [(("day",), BAD_DAY)]),
        (SCAN, "scanner", {"day": 0, "packages": [installed()]}, [
            (("day",), BAD_DAY),
            (("packages",), [("duplicated package", [installed(), installed()])]),
            (("packages", 0, "package"), BAD_PACKAGE),
            (("packages", 0, "version"), BAD_VERSION),
        ]),
        (CHANGE, "ops", {"day": 0, "criticality": 3}, [
            (("day",), BAD_DAY), (("criticality",), BAD_CRITICALITY),
        ]),
        (CHANGE, "ops", {"day": 0, "windows": [0]}, [
            (("day",), BAD_DAY), (("windows",), BAD_WINDOWS),
        ]),
        (ROTATE, "ops", {"day": 0, "role": "feed", "token": caller("new-feed")}, [
            (("day",), BAD_DAY),
            (("role",), [("immutable ops role", "ops"), ("unsupported role", "other")]),
        ]),
        (ROTATE, "ops", {"day": 0, "team_id": "T1", "token": caller("new-team")}, [
            (("day",), BAD_DAY), (("team_id",), BAD_ID),
        ]),
        (PLAN, "ops", {"day": 0, "slots": 10}, [
            (("day",), BAD_DAY), (("slots",), [("negative slots", -1), ("high slots", 1001)]),
        ]),
        (RESET, None, one_team, [
            (("deployments", 0, "deployment_id"), BAD_ID),
            (("teams", 0, "team_id"), BAD_ID),
            (("deployments", 0, "team_id"), (*BAD_ID, ("unlisted team", "T80"))),
            (("deployments", 0, "criticality"), BAD_CRITICALITY),
            (("deployments", 0, "windows"), BAD_WINDOWS),
            (("teams",), [("duplicate team", one_team["teams"] * 2)]),
            (("deployments",), [("duplicate deployment", one_team["deployments"] * 2)]),
            (("teams", 0, "token"), [("duplicate facility value", caller("feed"))]),
        ]),
    ):
        send = (
            (lambda invalid: http.request("POST", RESET, body=invalid))
            if path == RESET
            else (lambda invalid: http.post(path, who, invalid))
        )
        for label, invalid in (
            ("unparseable JSON", b'{"broken"'),
            ("array for request", []),
            ("text for request", "x"),
            ("null for request", None),
            ("no body", MISSING),
        ):
            reject(send(invalid), f"{path} {label}")
        for field, label, bad in fields(body, overrides):
            if (
                path == ADVISORY
                and field[-1] in ("introduced", "fixed")
                and label == "null for string"
            ):
                continue
            reject(send(replaced(body, field, bad)), f"{path} {field} {label}")
    reject(
        http.post(ROTATE, "ops", {"day": 0, "role": "feed", "team_id": "T1", "token": caller("new")}),
        "rotation naming two callers",
    )
    for params in (
        {"limit": "0"},
        {"limit": "501"},
        {"limit": "true"},
        {"limit": "1.0"},
        {"after": "D1"},
        {"after": "D1/"},
        {"after": "/A1"},
        {"after": "D1/A1/extra"},
        {"after": "D1/A1\n"},
        {"after": "D1/" + "a" * 65},
    ):
        reject(http.get(query(EXPOSURES, **params), "ops"), f"paging validation {params}")
    read_summary(http, 0)
    good(http.get("/advisories/A1", "ops"), 200, "invalid reset preserves advisory")
    good(http.get(DEPLOYMENT, "team1"), 200, "invalid reset preserves deployment")


def route_errors(http):
    http.reset()
    known = {
        "/health": ("GET", None),
        RESET: ("POST", None),
        IMPORT: ("POST", None),
        EXPORT: ("GET", None),
        RELEASE: ("POST", "feed"),
        ADVISORY: ("POST", "feed"),
        FLAG: ("POST", "feed"),
        "/advisories/A1": ("GET", "ops"),
        SCAN: ("POST", "scanner"),
        DEPLOYMENT: ("GET", "ops"),
        CHANGE: ("POST", "ops"),
        EXPOSURES: ("GET", "ops"),
        ROTATE: ("POST", "ops"),
        PLAN: ("POST", "ops"),
        SUMMARY: ("GET", "ops"),
    }
    for path, (allowed, who) in {
        **known,
        "/missing-endpoint": (None, "ops"),
        "/_test/missing-endpoint": (None, None),
        "/deployments/D1/not-a-route": (None, "ops"),
    }.items():
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE"):
            if method == allowed:
                continue
            result = http.request(method, path, who)
            where = f"unserved {method} {path}"
            require(400 <= result.status < 500, f"{where}: expected 4xx, observed {result.status}")
            if method == "HEAD":
                require("json" in result.content_type, f"{where}: expected JSON content type")
            else:
                require(isinstance(result.body, dict), f"{where}: expected JSON error object")
                item = result.body.get("error")
                require(isinstance(item, dict), f"{where}: missing error object")
                require(set(result.body) == {"error"}, f"{where}: wrong envelope keys")
                require(set(item) == {"code", "message"}, f"{where}: wrong error keys")
                require(all(isinstance(value, str) for value in item.values()), f"{where}: wrong error types")


def precedence(http):
    http.reset()
    reserved = "already-used"
    good(http.post(RELEASE, "feed", release(), key=reserved), 201, "seed key")
    good(http.post(ADVISORY, "feed", advisory(), key="adv"), 201, "seed advisory")
    good(http.post(FLAG, "feed", {"day": 10}), 200, "advance global day")
    unknown = "/advisories/unknown/exploited"
    invalid = {"day": "bad"}
    old = {"day": 1}
    for who, endpoint, body, key, expected in (
        (None, FLAG, {"day": 10}, None, (401, "unauthenticated")),
        ("unknown", FLAG, {"day": 10}, None, (401, "unauthenticated")),
        ("ops", FLAG, {"day": 10}, None, (403, "forbidden")),
        ("feed", unknown, {"day": 10}, None, (404, "not_found")),
        ("feed", FLAG, invalid, None, (422, "validation_failed")),
        ("feed", FLAG, {"day": 10}, reserved, (409, "idempotency_key_reuse")),
        ("feed", RELEASE, release(day=0), None, (409, "stale_time")),
        ("feed", FLAG, {"day": 10}, None, (409, "already_exploited")),
        (None, unknown, invalid, reserved, (401, "unauthenticated")),
        ("unknown", unknown, old, reserved, (401, "unauthenticated")),
        ("ops", unknown, invalid, reserved, (403, "forbidden")),
        ("ops", unknown, old, reserved, (403, "forbidden")),
        ("feed", unknown, invalid, reserved, (404, "not_found")),
        ("feed", unknown, old, reserved, (404, "not_found")),
        ("feed", FLAG, invalid, reserved, (422, "validation_failed")),
        ("feed", FLAG, {"day": 1, "unexpected": 0}, None, (422, "validation_failed")),
        ("feed", FLAG, old, reserved, (409, "idempotency_key_reuse")),
        ("feed", FLAG, old, None, (409, "stale_time")),
    ):
        status, code = expected
        error(http.post(endpoint, who, body, key=key), status, code, f"precedence {code} {endpoint}")
    error(
        http.get(query(EXPOSURES, deployment_id="D1", limit=0), "team2"),
        404,
        "not_found",
        "other-team filter before pagination validation",
    )
    good(http.post(RELEASE, "feed", release(), key=reserved), 201, "same key precedes stale time")
    read_summary(http, 10)


def write_examples(key_length):
    return (
        (RELEASE, "feed", release(), 201),
        (ADVISORY, "feed", advisory(), 201),
        (FLAG, "feed", {"day": 1}, 200),
        (SCAN, "scanner", {"day": 1, "packages": [installed()]}, 200),
        (CHANGE, "ops", {"day": 1, "windows": [1]}, 200),
        (ROTATE, "ops", {"day": 1, "team_id": "T1", "token": caller(f"t{key_length}")}, 200),
        (PLAN, "ops", {"day": 1, "slots": 1}, 201),
    )


def header_bounds(http):
    for length in (1, 200):
        http.reset()
        for index, (path, who, body, status) in enumerate(write_examples(length)):
            for label, invalid in (("missing", MISSING), ("empty", ""), ("overlong", "z" * 201)):
                reject(http.request("POST", path, who, body, key=invalid), f"{path} {label} key")
            key = str(index) * length
            first = http.request("POST", path, who, body, key=key)
            good(first, status, f"{path} key length {length}")
            retry = http.request("POST", path, who, body, key=key)
            equal(retry.answer(), first.answer(), f"{path} success replay")


def rotations(http):
    http.reset()
    original = http.post(RELEASE, "feed", release(), key="shared")
    good(original, 201, "publish before rotating")
    early = {"day": 0, "packages": [installed()]}
    scanner_original = http.post(SCAN, "scanner", early, key="shared")
    good(scanner_original, 200, "second caller reuses first caller's key")
    for target, who, new_who, access_path, method, repeat_body in (
        ({"role": "feed"}, "feed", "feed2", RELEASE, "POST", release()),
        ({"role": "scanner"}, "scanner", "scanner2", SCAN, "POST", early),
        ({"team_id": "T1"}, "team1", "team-new", DEPLOYMENT, "GET", MISSING),
    ):
        body = {"day": 3, **target, "token": caller(new_who)}
        rotation = http.post(ROTATE, "ops", body)
        response = good(rotation, 200, ROTATE)
        require(response == {"token": {**target, "day": 3}}, "rotation response fields")
        old = http.request(method, access_path, who, repeat_body, key="shared")
        error(old, 401, "unauthenticated", "retired caller")
        new = http.request(method, access_path, new_who, repeat_body, key="shared")
        good(new, 201 if who == "feed" else 200, "rotated caller")
        if who in ("feed", "scanner"):
            before = original if who == "feed" else scanner_original
            equal(new.answer(), before.answer(), f"{who} key survives rotation")
    for value in ("feed", "feed2", "team1", "ops", "scanner2"):
        error(
            http.post(ROTATE, "ops", {"day": 4, "role": "feed", "token": caller(value)}),
            409,
            "token_taken",
            "value previously or currently held",
        )
    error(
        http.post(ROTATE, "ops", {"day": 4, "team_id": "unknown", "token": caller("unused")}),
        404,
        "not_found",
        "unknown rotation recipient",
    )
    read_summary(http, 3)


def make_history(http):
    http.reset()
    for index, (path, who, body, expected) in enumerate(write_examples(1)):
        good(http.post(path, who, body, key=f"history-{index}"), expected, "create history")
    failures = (
        (RELEASE, "feed", release(day=1), "already_released"),
        (ADVISORY, "feed", advisory(day=1), "already_exists"),
        (FLAG, "feed", {"day": 1}, "already_exploited"),
        (SCAN, "scanner", {"day": 1, "packages": [installed("future", "0.0.0")]}, "unknown_release"),
        (CHANGE, "ops", {"day": 0, "criticality": 2}, "stale_time"),
        (ROTATE, "ops", {"day": 1, "role": "feed", "token": caller("feed")}, "token_taken"),
        (PLAN, "ops", {"day": 1, "slots": 2}, "already_planned"),
    )
    refuses = []
    for index, (path, who, body, code) in enumerate(failures):
        key = f"refusal-{index}"
        first = http.post(path, who, body, key=key)
        error(first, 409, code, f"{path} first refusal")
        refuses.append((path, who, body, key, first.answer()))
    good(http.post(RELEASE, "feed", release("future", "0.0.0", 2)), 201, "fix missing release")
    good(
        http.post(ROTATE, "ops", {"day": 5, "role": "feed", "token": caller("renewed")}),
        200,
        "rotate after using keys",
    )
    return refuses


def follow_history(http, refuses):
    read_summary(http, 5, 1, 0, 1, 2700)
    for path, who in (
        (DEPLOYMENT, "t1"),
        ("/advisories/A1", "ops"),
        (EXPOSURES, "ops"),
    ):
        good(http.get(path, who), 200, f"historical read {path}")
    error(http.get(DEPLOYMENT, "team1"), 401, "unauthenticated", "old team identity")
    for index, (path, original, body, expected) in enumerate(write_examples(1)):
        who = "renewed" if original == "feed" else original
        good(http.post(path, who, body, key=f"history-{index}"), expected, f"historical {path} success")
    for path, original, body, key, expected in refuses:
        who = "renewed" if original == "feed" else original
        result = http.post(path, who, body, key=key)
        equal(result.answer(), expected, f"historical {path} refusal replay")
    error(
        http.post(SCAN, "scanner", {"day": 1, "packages": [installed("future", "0.0.0")]}),
        409,
        "stale_time",
        "new key for historical request",
    )
    read_summary(http, 5, 1, 0, 1, 2700)


def state_transfer(http, receiver=None):
    refuses = make_history(http)
    follow_history(http, refuses)
    exported = good(http.get(EXPORT, None), 200, "state export")
    require(isinstance(exported, (dict, list)), "expected JSON export document")
    if receiver is None:
        receiver = http
    receiver.reset()
    read_summary(receiver, 0)
    good(receiver.request("POST", IMPORT, body=exported), 204, "restore exported state")
    for invalid in (None, 1, {"foreign": "format"}, b'{"invalid":'):
        reject(receiver.request("POST", IMPORT, body=invalid), "invalid import")
        read_summary(receiver, 5, 1, 0, 1, 2700)
    follow_history(receiver, refuses)
    if http is not receiver:
        for path in (DEPLOYMENT, "/advisories/A1", EXPOSURES, SUMMARY):
            equal(
                receiver.get(path, "ops").answer(),
                http.get(path, "ops").answer(),
                f"source and receiver {path}",
            )


def version_parts(text):
    return tuple(int(part) for part in text.split("."))


def affected(version, ranges):
    current = version_parts(version)
    return any(
        (item["introduced"] is None or version_parts(item["introduced"]) <= current)
        and (item["fixed"] is None or current < version_parts(item["fixed"]))
        for item in ranges
    )


def plan_oracle(answer, day, slots, deployments, versions, exposures, advisories):
    named(answer, {"day": day, "slots": slots}, "plan day and slots")
    upgrades = answer["upgrades"]
    require(isinstance(upgrades, list), "plan upgrades must be a list")
    require(len(upgrades) <= slots, "plan exceeds slots")
    legal = {}
    for deployment in deployments:
        if day % 7 not in deployment["windows"]:
            continue
        for package in deployment["packages"]:
            legal[(deployment["deployment_id"], package["package"])] = {
                version
                for version in versions[package["package"]]
                if version_parts(version) > version_parts(package["version"])
            }
    used = set()
    for upgrade in upgrades:
        pair = (upgrade["deployment_id"], upgrade["package"])
        require(pair not in used, "duplicate deployment and package in plan")
        require(upgrade["version"] in legal.get(pair, set()), "plan contains illegal upgrade")
        used.add(pair)
    if len(upgrades) < slots:
        for exposure in exposures:
            pair = (exposure["deployment_id"], exposure["package"])
            if pair not in used:
                ranges = advisories[exposure["advisory_id"]]["ranges"]
                require(
                    all(affected(version, ranges) for version in legal.get(pair, set())),
                    f"plan left a slot and a legal closure for {pair}",
                )


def plan_fixture(http, *, baseline=False):
    fleet = reset_body()
    for row in fleet["deployments"]:
        row["windows"] = [0]
    http.reset(fleet)
    versions = {
        "lib-test": ["1.9.0", "1.10.0", "2.0.0", "3.0.0"],
        "q": ["0.0.0", "999999999.999999999.999999999"],
        "z": ["1.0.0", "2.0.0"],
    }
    for package, available in versions.items():
        for version in reversed(available):
            good(http.post(RELEASE, "feed", release(package, version)), 201, "plan fixture release")
    advisories = {
        "A1": {
            **advisory(),
            "severity": 89,
            "ranges": [
                {"introduced": None, "fixed": "1.10.0"},
                {"introduced": "2.0.0", "fixed": "3.0.0"},
            ],
        },
        "A2": {
            **advisory("A2"),
            "severity": 89,
            "ranges": [{"introduced": "1.9.0", "fixed": "2.0.0"}],
        },
        "A3": {
            **advisory("A3", package="q", severity=89),
            "likelihood": 1000,
            "ranges": [{"introduced": None, "fixed": "0.0.1"}],
        },
        "A4": {
            **advisory("A4", package="z", severity=100),
            "likelihood": 0,
            "ranges": [{"introduced": None, "fixed": None}] * 10,
        },
    }
    for body in advisories.values():
        good(http.post(ADVISORY, "feed", body), 201, "plan fixture advisory")
    for deployment in fleet["deployments"]:
        identity = deployment["deployment_id"]
        packages = [installed()]
        if identity == "D1":
            packages.extend((installed("q", "0.0.0"), installed("z", "1.0.0")))
        path = f"/deployments/{identity}/scans"
        good(http.post(path, "scanner", {"day": 0, "packages": packages}), 200, path)
    deployment_before = good(http.get(DEPLOYMENT, "ops"), 200, "before plan")["deployment"]
    other = good(http.get("/deployments/D2", "ops"), 200, "other deployment")["deployment"]
    exposure_before = good(http.get(EXPOSURES, "ops"), 200, "scan opened exposures")["exposures"]
    equal(len(exposure_before), 6, "fixture exposure count")
    exact = [
        {"deployment_id": "D1", **installed(version="1.10.0")},
        {"deployment_id": "D1", **installed("q", versions["q"][-1])},
        {"deployment_id": "D2", **installed(version="1.10.0")},
    ]
    for day, slots, length in ((6, 1000, 0), (7, 2, 2), (14, 1000, None)):
        body = {"day": day, "slots": slots}
        response = good(http.post(PLAN, "ops", body), 201, "plan fixture")
        plan = response["plan"]
        plan_oracle(plan, day, slots, (deployment_before, other), versions, exposure_before, advisories)
        if length is not None:
            equal(len(plan["upgrades"]), length, "plan at known slot and window")
        if baseline:
            expected = [] if day == 6 else exact[:slots]
            named(plan["upgrades"], expected, "section 14 baseline choices")
        error(http.post(PLAN, "ops", body), 409, "already_planned", "new key for same plan day")
        current = good(http.get(DEPLOYMENT, "ops"), 200, "read after plan")
        named(current["deployment"], deployment_before, "plan cannot alter deployment")
    unaffected = good(http.get(EXPOSURES, "ops"), 200, "read exposures after planning")
    named(
        unaffected["exposures"],
        [{**row, "overdue": 14 > row["fix_by"]} for row in exposure_before],
        "plan cannot change exposure membership or due dates",
    )
    scan = {"day": 15, "packages": [installed(version="2.0.0"), installed("z", "1.0.0")]}
    good(http.post(SCAN, "scanner", scan), 200, "new version remains in a second range")
    filtered = good(http.get(query(EXPOSURES, deployment_id="D1"), "ops"), 200, "bounded ranges")
    named(
        filtered["exposures"],
        [
            {**row, "version": "2.0.0"} if row["advisory_id"] == "A1" else {**row, "overdue": True}
            for row in exposure_before
            if row["deployment_id"] == "D1" and row["advisory_id"] in ("A1", "A4")
        ],
        "new scan updates version without reopening persistent exposure",
    )


def integer_days_and_names(http):
    day = (10**30 // 7) * 7
    long_name = "n" + "-" * 63
    deployment_id = "D:_." + "x" * 60
    fixture = reset_body(deployments=1, teams=1)
    fixture["deployments"][0].update(deployment_id=deployment_id, windows=[0])
    http.reset(fixture)
    issued_old = release(long_name, "0.0.0", day)
    issued_new = release(long_name, "1.0.0", day)
    good(http.post(RELEASE, "feed", issued_old), 201, "very large exact release day")
    good(http.post(RELEASE, "feed", issued_new), 201, "same very large day")
    body = {**advisory("A" * 64, long_name, day=day), "ranges": [{"introduced": None, "fixed": "1.0.0"}]}
    good(http.post(ADVISORY, "feed", body), 201, "64 character id")
    path = f"/deployments/{deployment_id}/scans"
    good(
        http.post(path, "scanner", {"day": day, "packages": [installed(long_name, "0.0.0")]}),
        200,
        "large exact scan day",
    )
    named(
        good(http.get(EXPOSURES, "team1"), 200, "large exact due day"),
        {"exposures": [{"opened_day": day, "fix_by": day + 7, "overdue": False}]},
        "large due day",
    )
    expected = {"plan": {"day": day, "slots": 1, "upgrades": [{"deployment_id": deployment_id, **installed(long_name, "1.0.0")}]}}
    good(http.post(PLAN, "ops", {"day": day, "slots": 1}), 201, "large modulo-7 day", expected)
    error(http.post(RELEASE, "feed", release("older", "0.0.0", day - 1)), 409, "stale_time", "large day minus one")
    read_summary(http, day, 1, 0, 0, 270)


def check_page(http, expected, *, who="ops", **params):
    path = query(EXPOSURES, **params) if params else EXPOSURES
    limit = params.get("limit", 100)
    result = good(http.get(path, who), 200, "paged exposures")
    equal(result["has_more"], len(expected) > limit, f"{path} has_more")
    actual = [(row["deployment_id"], row["advisory_id"]) for row in result["exposures"]]
    equal(actual, expected[:limit], f"{path} exposure ordering")


def paging(http):
    fleet = reset_body()
    fleet["deployments"][0]["deployment_id"] = "D:1"
    fleet["deployments"][1]["deployment_id"] = "D.2"
    http.reset(fleet)
    check_page(http, [], limit=1)
    good(http.post(RELEASE, "feed", release()), 201, "paging fixture release")
    for row in fleet["deployments"]:
        path = f"/deployments/{row['deployment_id']}/scans"
        good(http.post(path, "scanner", {"day": 0, "packages": [installed()]}), 200, path)
    identifiers = ("Z", "A", "A.2", "A-2", "A:2", "A_2", "a", "a2", "a10")
    for identity in identifiers:
        good(http.post(ADVISORY, "feed", advisory(identity)), 201, "paging fixture advisory")
    expected = sorted(
        (row["deployment_id"], identity)
        for row in fleet["deployments"]
        for identity in identifiers
    )
    check_page(http, expected)
    check_page(http, expected, limit=1)
    for after in (expected[0], expected[5], expected[-2], expected[-1], ("D.2", "A!")):
        if after[1] == "A!":
            reject(http.get(query(EXPOSURES, after="/".join(after)), "ops"), "invalid cursor ID")
            continue
        check_page(http, [row for row in expected if row > after], after="/".join(after), limit=2)
    for deployment, who in (("D:1", "team1"), ("D.2", "team2")):
        own = [row for row in expected if row[0] == deployment]
        check_page(http, own, who=who, deployment_id=deployment)
        check_page(http, own, who=who, limit=len(own))
    boundary = ("D.2", "A0")
    check_page(http, [row for row in expected if row > boundary], after="/".join(boundary))


def race(http, requests):
    start = Barrier(len(requests))

    def send(parameters):
        body, key = parameters
        start.wait(timeout=5)
        return http.post(PLAN, "ops", body, key=key)

    with ThreadPoolExecutor(max_workers=len(requests)) as threads:
        return list(threads.map(send, requests))


def capacity(http):
    http.reset(reset_body(deployments=300, teams=20))
    packages = [f"p{i:03d}" for i in range(100)]
    for package in packages:
        for patch in range(30):
            body = release(package, f"1.0.{patch}")
            good(http.post(RELEASE, "feed", body), 201, "maximum release setup")
    for index in range(1, 601):
        body = advisory(f"A{index}", packages[(index - 1) % 30], severity=90)
        body["ranges"] = [{"introduced": "1.0.0", "fixed": "1.0.29"}]
        good(http.post(ADVISORY, "feed", body), 201, "maximum advisory setup")
    selected = [installed(package, "1.0.0") for package in packages[:30]]
    for index in range(1, 301):
        path = f"/deployments/D{index}/scans"
        good(http.post(path, "scanner", {"day": 0, "packages": selected}), 200, "maximum scan setup")
    total = 600 * 300
    read_summary(http, 0, total, risk=total * 270)
    expected = sorted((f"D{d}", f"A{a}") for d in range(1, 301) for a in range(1, 601))
    check_page(http, expected)
    check_page(http, expected, limit=500)
    for index in (499, len(expected) - 501, len(expected) - 2, len(expected) - 1):
        check_page(http, expected[index + 1 :], after="/".join(expected[index]), limit=500)

    for day in range(1, 177):
        good(http.post(PLAN, "ops", {"day": day, "slots": 0}), 201, "zero-slot capacity calendar")
    good(
        http.post(FLAG, "feed", {"day": 176}),
        200,
        "maximum-state exploited flag",
    )
    good(
        http.post(CHANGE, "ops", {"day": 176, "criticality": 5}),
        200,
        "maximum-state deployment change",
    )
    good(
        http.post(ROTATE, "ops", {"day": 176, "team_id": "T20", "token": caller("new-t20")}),
        200,
        "maximum-state rotation",
    )
    risk = total * 270 * 5 + 600 * (5 - 3) * 90 * 5
    risk += (299 * 3 + 5) * 90 * 5 * (10 - 1)
    read_summary(http, 176, total, total, 300, risk)

    duplicate = {"day": 177, "slots": 1000}
    replies = race(http, [(duplicate, "same-plan") for _ in range(50)])
    first = good(replies[0], 201, "50-way identical plan")
    for reply in replies:
        equal(reply.answer(), replies[0].answer(), "identical full-capacity replay")
    equal(len(first["plan"]["upgrades"]), 1000, "full legal upgrade count")
    duplicate_check = http.post(PLAN, "ops", duplicate)
    error(duplicate_check, 409, "already_planned", "race commits only one plan")

    variants = [{"day": 178, "slots": i % 2} for i in range(50)]
    results = race(http, [(case, "contested-plan") for case in variants])
    accepted = [(case["slots"], result.answer()) for case, result in zip(variants, results) if result.status == 201]
    require(len(accepted) == 25, f"mixed same-key writers: expected 25 accepted, observed {len(accepted)}")
    for case, result in zip(variants, results):
        if case["slots"] == accepted[0][0]:
            equal(result.answer(), accepted[0][1], "mixed race matching requests")
        else:
            error(result, 409, "idempotency_key_reuse", "mixed race conflicts")

    simultaneous = {"day": 179, "slots": 1}
    results = race(http, [(simultaneous, f"race-{i}") for i in range(50)])
    accepted_count = sum(result.status == 201 for result in results)
    equal(accepted_count, 1, "different keys same plan day")
    for result in results:
        if result.status != 201:
            error(result, 409, "already_planned", "different-key race conflicts")
    read_summary(http, 179, total, total, 300, risk)
    exported = good(http.get(EXPORT, None), 200, "maximum-state export")
    good(http.request("POST", IMPORT, body=exported), 204, "maximum-state import")
    read_summary(http, 179, total, total, 300, risk)


SMOKE = (
    startup_and_auth,
    lifecycle,
    precedence,
    header_bounds,
    rotations,
    plan_fixture,
    state_transfer,
)
FULL = (
    *SMOKE,
    validation,
    route_errors,
    integer_days_and_names,
    paging,
    capacity,
)


def run_groups(http, groups):
    failures = []
    for check in groups:
        started = monotonic()
        try:
            check(http)
        except (AssertionError, TypeError, KeyError, ValueError, IndexError) as error:
            failures.append(check.__name__)
            print(redacted(f"FAIL {check.__name__}: {error}"), flush=True)
        else:
            print(f"PASS {check.__name__} ({monotonic() - started:.3f}s)", flush=True)
    print(
        f"{len(groups) - len(failures)}/{len(groups)} groups passed. "
        f"Slowest ordinary request {http.slowest:.3f}s; reset/import {http.slowest_transfer:.3f}s.",
        flush=True,
    )
    return len(failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--group", choices=("smoke", "all", "baseline", *(group.__name__ for group in FULL)), default="all")
    args = parser.parse_args()
    http = Http(args.url)
    if args.group == "baseline":
        plan_fixture(http, baseline=True)
        print(f"PASS section 14 baseline ({http.slowest:.3f}s slowest request)")
        return 0
    groups = {
        "smoke": SMOKE,
        "all": FULL,
        **{group.__name__: (group,) for group in FULL},
    }[args.group]
    return bool(run_groups(http, groups))


if __name__ == "__main__":
    sys.exit(main())
