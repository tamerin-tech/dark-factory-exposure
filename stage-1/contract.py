"""Validation and wire formats for the Exposure API."""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import parse_qs


class APIError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.body = {"error": {"code": code, "message": message}}


def invalid(message="The request is invalid."):
    return APIError(422, "validation_failed", message)


def missing():
    return APIError(404, "not_found", "The requested resource was not found.")


def conflict(code, message):
    return APIError(409, code, message)


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise invalid("An object has a duplicate field.")
        result[key] = value
    return result


def _json_constant(_):
    raise invalid("The body must contain valid JSON.")


def decode(data):
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_json_object,
            parse_constant=_json_constant,
        )
    except (ValueError, RecursionError) as exc:
        raise invalid("The body must contain valid JSON.") from exc


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


@lru_cache(maxsize=8192)
def version_order(version):
    return tuple(map(int, version.split(".")))


def text(value, name):
    if not isinstance(value, str) or not value:
        raise invalid(f"{name} must be a non-empty string.")
    return value


def matching(value, pattern, name):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise invalid(f"{name} has an invalid format.")
    return value


def integer(value, name, minimum=0, maximum=None):
    if (
        type(value) is not int
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        raise invalid(f"{name} must be an integer in range.")
    return value


def fields(value, required, optional=()):
    if not isinstance(value, dict) or not all(name in value for name in required):
        raise invalid("An object has missing or invalid fields.")
    if any(name not in required and name not in optional for name in value):
        raise invalid("An object has an unrecognized field.")
    return value


def array(value, name, minimum=0, maximum=None):
    if (
        not isinstance(value, list)
        or len(value) < minimum
        or (maximum is not None and len(value) > maximum)
    ):
        raise invalid(f"{name} must be a list of the allowed length.")
    return value


def unique(value, seen, name):
    if value in seen:
        raise invalid(f"{name} must be unique.")
    seen.add(value)


def validate_windows(windows):
    seen: set[int] = set()
    for day in array(windows, "windows", 1, 7):
        unique(integer(day, "weekday", 0, 6), seen, "weekday")


def validate_scan_packages(packages):
    seen: set[str] = set()
    for entry in array(packages, "packages"):
        fields(entry, ("package", "version"))
        unique(matching(entry["package"], PACKAGE, "package"), seen, "package")
        matching(entry["version"], VERSION, "version")


def validate_reset(body):
    fields(body, ("teams", "deployments", "feed_token", "scanner_token", "ops_token"))
    tokens: set[str] = set()
    teams: set[str] = set()
    deployments: set[str] = set()
    for name in ("feed_token", "scanner_token", "ops_token"):
        unique(text(body[name], name), tokens, "token")
    for team in array(body["teams"], "teams"):
        fields(team, ("team_id", "token"))
        unique(matching(team["team_id"], ID, "team_id"), teams, "team_id")
        unique(text(team["token"], "token"), tokens, "token")
    for deployment in array(body["deployments"], "deployments"):
        fields(deployment, ("deployment_id", "team_id", "criticality", "windows"))
        unique(
            matching(deployment["deployment_id"], ID, "deployment_id"),
            deployments,
            "deployment_id",
        )
        if matching(deployment["team_id"], ID, "team_id") not in teams:
            raise invalid("A deployment refers to an unknown team.")
        integer(deployment["criticality"], "criticality", 1, 5)
        validate_windows(deployment["windows"])


POST_FIELDS = {
    "release": (("day", "package", "version"), ()),
    "publish": (
        ("day", "advisory_id", "package", "ranges", "severity", "likelihood"),
        (),
    ),
    "exploit": (("day",), ()),
    "scan": (("day", "packages"), ()),
    "change": (("day",), ("criticality", "windows")),
    "rotate": (("day", "token"), ("role", "team_id")),
    "plan": (("day", "slots"), ()),
}


def validate_request(operation, body):
    required, optional = POST_FIELDS[operation]
    fields(body, required, optional)
    integer(body["day"], "day")
    if operation in ("release", "publish"):
        matching(body["package"], PACKAGE, "package")
    if operation == "release":
        matching(body["version"], VERSION, "version")
    elif operation == "publish":
        matching(body["advisory_id"], ID, "advisory_id")
        integer(body["severity"], "severity", 0, 100)
        integer(body["likelihood"], "likelihood", 0, 1000)
        for interval in array(body["ranges"], "ranges", 1, 10):
            fields(interval, ("introduced", "fixed"))
            introduced, fixed = interval["introduced"], interval["fixed"]
            for value in (introduced, fixed):
                if value is not None:
                    matching(value, VERSION, "range boundary")
            if introduced is not None and fixed is not None:
                if version_order(introduced) >= version_order(fixed):
                    raise invalid("A range must end after it starts.")
    elif operation == "scan":
        validate_scan_packages(body["packages"])
    elif operation == "change":
        if "criticality" in body:
            integer(body["criticality"], "criticality", 1, 5)
        if "windows" in body:
            validate_windows(body["windows"])
        if len(body) == 1:
            raise invalid("A deployment change must include criticality or windows.")
    elif operation == "rotate":
        text(body["token"], "token")
        if ("role" in body) == ("team_id" in body):
            raise invalid("A token change must name one role or team.")
        if "role" in body and body["role"] not in ("feed", "scanner"):
            raise invalid("Only the feed and scanner roles can be named.")
        if "team_id" in body:
            matching(body["team_id"], ID, "team_id")
    elif operation == "plan":
        integer(body["slots"], "slots", 0, 1000)


@dataclass(frozen=True)
class Route:
    operation: str
    roles: tuple[str, ...]
    resource: str | None = None


ROUTES = {
    ("GET", "/health"): Route("health", ()),
    ("POST", "/_test/reset"): Route("reset", ()),
    ("GET", "/_test/export"): Route("export", ()),
    ("POST", "/_test/import"): Route("import", ()),
    ("POST", "/releases"): Route("release", ("feed",)),
    ("POST", "/advisories"): Route("publish", ("feed",)),
    ("POST", "/tokens"): Route("rotate", ("ops",)),
    ("POST", "/plans"): Route("plan", ("ops",)),
    ("GET", "/exposures"): Route("exposures", ("ops", "team")),
    ("GET", "/summary"): Route("summary", ("ops",)),
}

RESOURCE_ROUTES = {
    ("GET", "advisories", None): Route("advisory", ("ops",), "advisory"),
    ("POST", "advisories", "exploited"): Route("exploit", ("feed",), "advisory"),
    ("GET", "deployments", None): Route("deployment", ("ops", "team"), "deployment"),
    ("POST", "deployments", "scans"): Route("scan", ("scanner",), "deployment"),
    ("POST", "deployments", "changes"): Route("change", ("ops",), "deployment"),
}


def find_route(method, path):
    route = ROUTES.get((method, path))
    if route is not None:
        return route, None
    parts = path.split("/")
    if len(parts) in (3, 4) and not parts[0] and parts[2]:
        action = parts[3] if len(parts) == 4 else None
        return RESOURCE_ROUTES.get((method, parts[1], action)), parts[2]
    return None, None


def exposure_filters(query, find_deployment):
    try:
        query = parse_qs(
            query, keep_blank_values=True, encoding="utf-8", errors="strict"
        )
    except UnicodeError as exc:
        raise invalid("The query has invalid encoding.") from exc
    if any(
        len(query.get(name, ())) > 1 for name in ("deployment_id", "limit", "after")
    ):
        raise invalid("Each filter can be supplied once.")
    deployment = query.get("deployment_id", [None])[0]
    if deployment is not None:
        find_deployment(deployment)
    limit = query.get("limit", ["100"])[0]
    significant_digits = limit.lstrip("0")
    if len(significant_digits) > 3 or not re.fullmatch(r"[0-9]+", limit):
        raise invalid("limit must be an integer in range.")
    limit = integer(int(significant_digits or "0"), "limit", 1, 500)
    after = None
    if "after" in query:
        parts = query["after"][0].split("/")
        if len(parts) != 2 or not all(ID.fullmatch(part) for part in parts):
            raise invalid("after must contain a deployment and advisory id.")
        after = tuple(parts)
    return deployment, limit, after
