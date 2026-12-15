"""Validation and wire formats for the Exposure API."""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import parse_qs

from versions import version_key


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
ECOSYSTEMS = ("plain", "wren", "heron", "crane")
Package = tuple[str, str]


@lru_cache(maxsize=8192)
def version_order(ecosystem, version):
    return version_key(ecosystem, version)


def valid_ecosystem(value):
    if value not in ECOSYSTEMS:
        raise invalid("The ecosystem is unknown.")
    return value


def package_id(record) -> Package:
    return record.get("ecosystem", "plain"), record["package"]


def package_record(package: Package, version):
    return {"ecosystem": package[0], "package": package[1], "version": version}


def validate_package(record) -> Package:
    ecosystem, name = package_id(record)
    valid_ecosystem(ecosystem)
    matching(name, PACKAGE, "package")
    return ecosystem, name


def validate_version(ecosystem, value, name="version"):
    if not isinstance(value, str):
        raise invalid(f"{name} has an invalid format.")
    try:
        return version_order(ecosystem, value)
    except ValueError as exc:
        raise invalid(f"{name} has an invalid format.") from exc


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


def validate_scan_packages(packages, *, legacy=False):
    seen: set[Package] = set()
    for entry in array(packages, "packages"):
        fields(entry, ("package", "version"), () if legacy else ("ecosystem",))
        package = validate_package(entry)
        unique(package, seen, "package")
        validate_version(package[0], entry["version"])


def validate_range(interval, ecosystem):
    fields(interval, ("introduced", "fixed"))
    introduced, fixed = interval["introduced"], interval["fixed"]
    lower = (
        validate_version(ecosystem, introduced, "range boundary")
        if introduced is not None
        else None
    )
    upper = (
        validate_version(ecosystem, fixed, "range boundary")
        if fixed is not None
        else None
    )
    if lower is not None and upper is not None and lower >= upper:
        raise invalid("A range must end after it starts.")


def validate_requirements(requirements, ecosystem, own_package):
    seen = {own_package}
    for entry in array(requirements, "requires", maximum=10):
        fields(entry, ("package", "range"))
        name = matching(entry["package"], PACKAGE, "package")
        if name in seen:
            raise invalid("A requirement must name another package once.")
        seen.add(name)
        validate_range(entry["range"], ecosystem)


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
    "release": (("day", "package", "version"), ("ecosystem", "requires")),
    "yank": (("day", "package", "version"), ("ecosystem",)),
    "publish": (
        ("day", "advisory_id", "package", "ranges", "severity", "likelihood"),
        ("ecosystem",),
    ),
    "exploit": (("day",), ("since",)),
    "amend": (("day",), ("ranges", "severity")),
    "withdraw": (("day",), ()),
    "scan": (("day", "packages"), ()),
    "change": (("day",), ("criticality", "windows")),
    "rotate": (("day", "token"), ("role", "team_id")),
    "plan": (("day", "slots"), ()),
    "freeze": (("day", "deployment_id", "from", "until"), ()),
    "accept": (("day", "deployment_id", "advisory_id", "until"), ()),
}


def validate_request(operation, body, *, wire_version=4, advisory_ecosystem=None):
    required, optional = POST_FIELDS[operation]
    fields(
        body,
        required,
        tuple(
            name
            for name in optional
            if (name != "ecosystem" or wire_version >= 2)
            and (name != "requires" or wire_version >= 3)
            and (name != "since" or wire_version >= 4)
        ),
    )
    integer(body["day"], "day")
    if operation in ("release", "yank", "publish"):
        ecosystem, name = validate_package(body)
    if operation in ("release", "yank"):
        validate_version(ecosystem, body["version"])
        if "requires" in body:
            validate_requirements(body["requires"], ecosystem, name)
    elif operation in ("publish", "amend"):
        if operation == "publish":
            matching(body["advisory_id"], ID, "advisory_id")
            integer(body["likelihood"], "likelihood", 0, 1000)
        else:
            ecosystem = advisory_ecosystem
            if len(body) == 1:
                raise invalid("An amendment must include ranges or severity.")
        if "severity" in body:
            integer(body["severity"], "severity", 0, 100)
        if "ranges" in body:
            for interval in array(body["ranges"], "ranges", 1, 10):
                validate_range(interval, ecosystem)
    elif operation == "exploit" and "since" in body:
        integer(body["since"], "since", maximum=body["day"])
    elif operation == "scan":
        validate_scan_packages(body["packages"], legacy=wire_version == 1)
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
    elif operation == "freeze":
        matching(body["deployment_id"], ID, "deployment_id")
        integer(body["from"], "from", body["day"])
        integer(body["until"], "until", body["from"])
    elif operation == "accept":
        matching(body["deployment_id"], ID, "deployment_id")
        matching(body["advisory_id"], ID, "advisory_id")
        integer(body["until"], "until", body["day"])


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
    ("POST", "/yanks"): Route("yank", ("feed",)),
    ("POST", "/freezes"): Route("freeze", ("ops", "team")),
    ("POST", "/acceptances"): Route("accept", ("ops", "team")),
    ("POST", "/advisories"): Route("publish", ("feed",)),
    ("POST", "/tokens"): Route("rotate", ("ops",)),
    ("POST", "/plans"): Route("plan", ("ops",)),
    ("GET", "/exposures"): Route("exposures", ("ops", "team")),
    ("GET", "/summary"): Route("summary", ("ops",)),
}

RESOURCE_ROUTES = {
    ("GET", "advisories", None): Route("advisory", ("ops",), "advisory"),
    ("POST", "advisories", "exploited"): Route("exploit", ("feed",), "advisory"),
    ("POST", "advisories", "amendments"): Route("amend", ("feed",), "advisory"),
    ("POST", "advisories", "withdrawal"): Route("withdraw", ("feed",), "advisory"),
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


def parse_query(query):
    try:
        return parse_qs(
            query, keep_blank_values=True, encoding="utf-8", errors="strict"
        )
    except UnicodeError as exc:
        raise invalid("The query has invalid encoding.") from exc


def parse_as_of(query, minimum, maximum):
    return query_day(query, "as_of", minimum, maximum)


def parse_known(query, day, floor, maximum):
    if "known" not in query:
        return maximum
    if "as_of" not in query:
        raise invalid("known requires as_of.")
    return query_day(query, "known", max(day, floor), maximum)


def query_day(query, name, minimum, maximum):
    if name not in query:
        return maximum
    values = query[name]
    if len(values) != 1 or not re.fullmatch(r"[0-9]+", values[0]):
        raise invalid(f"{name} must be an integer in range.")
    digits = values[0].lstrip("0") or "0"
    if len(digits) > len(str(maximum)):
        raise invalid(f"{name} must be an integer in range.")
    return integer(int(digits), name, minimum, maximum)


def exposure_filters(query, find_deployment):
    if any(
        len(query.get(name, ())) > 1
        for name in ("deployment_id", "limit", "after", "ecosystem")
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
    ecosystem = valid_ecosystem(query["ecosystem"][0]) if "ecosystem" in query else None
    return deployment, limit, after, ecosystem
