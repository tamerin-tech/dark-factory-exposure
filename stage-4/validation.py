"""Request validation and exact version comparisons."""

import json
import re
from functools import lru_cache

ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ECOSYSTEMS = ("plain", "wren", "heron", "crane")


class ApiError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.body = {"error": {"code": code, "message": message}}


def invalid(message):
    raise ApiError(422, "validation_failed", message)


def not_found():
    raise ApiError(404, "not_found", "The requested resource was not found.")


def conflict(code, message):
    raise ApiError(409, code, message)


def json_text(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def distinct_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        invalid("JSON objects must have distinct fields.")
    return fields


def reject_constant(_value):
    invalid("The request body must be valid JSON.")


def parse_json(body):
    try:
        return json.loads(
            body.decode("utf-8"),
            object_pairs_hook=distinct_fields,
            parse_constant=reject_constant,
        )
    except (UnicodeError, ValueError, RecursionError):
        invalid("The request body must be valid JSON.")


def fields(value, required, optional=()):
    expected = set(required)
    if type(value) is not dict or not expected <= value.keys() <= expected.union(
        optional
    ):
        invalid("The request has missing or unexpected fields.")


def integer(value, label, minimum, maximum=None):
    if (
        type(value) is not int
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        invalid(f"{label} is out of range or is not an integer.")


def identifier(value, label):
    matching_string(value, label, ID)


def matching_string(value, label, pattern):
    if type(value) is not str or not pattern.fullmatch(value):
        invalid(f"{label} has an invalid format.")


def token(value):
    if type(value) is not str or not value:
        invalid("A token must be a non-empty string.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        invalid("A token must contain valid Unicode characters.")


def array(value, label, minimum=0, maximum=None):
    if (
        type(value) is not list
        or len(value) < minimum
        or (maximum is not None and len(value) > maximum)
    ):
        invalid(f"{label} has an invalid list length or type.")


def distinct(values, label):
    if len(set(values)) != len(values):
        invalid(f"{label} must be unique.")


def windows(values):
    array(values, "windows", 1, 7)
    for value in values:
        integer(value, "window", 0, 6)
    distinct(values, "windows")


def reset(body):
    fields(body, ("teams", "deployments", "feed_token", "scanner_token", "ops_token"))
    array(body["teams"], "teams")
    array(body["deployments"], "deployments")
    tokens = [body["feed_token"], body["scanner_token"], body["ops_token"]]
    for team in body["teams"]:
        fields(team, ("team_id", "token"))
        identifier(team["team_id"], "team_id")
        tokens.append(team["token"])
    for value in tokens:
        token(value)
    distinct(tokens, "tokens")
    team_ids = [team["team_id"] for team in body["teams"]]
    distinct(team_ids, "team ids")
    teams = set(team_ids)
    deployments = []
    for deployment in body["deployments"]:
        fields(deployment, ("deployment_id", "team_id", "criticality", "windows"))
        identifier(deployment["deployment_id"], "deployment_id")
        identifier(deployment["team_id"], "team_id")
        if deployment["team_id"] not in teams:
            invalid("A deployment refers to an unknown team.")
        integer(deployment["criticality"], "criticality", 1, 5)
        windows(deployment["windows"])
        deployments.append(deployment["deployment_id"])
    distinct(deployments, "deployment ids")


def release_identity(body):
    matching_string(body["package"], "package", PACKAGE)
    checked_version(package_ecosystem(body), body["version"])


def yank(body):
    fields(body, ("day", "package", "version"), ("ecosystem",))
    release_identity(body)


def release(body):
    fields(body, ("day", "package", "version"), ("ecosystem", "requires"))
    release_identity(body)
    ecosystem = package_ecosystem(body)
    requirements = body.get("requires", [])
    array(requirements, "requires", 0, 10)
    packages = []
    for requirement in requirements:
        fields(requirement, ("package", "range"))
        package = requirement["package"]
        matching_string(package, "package", PACKAGE)
        if package == body["package"]:
            invalid("A release cannot require its own package.")
        version_range(ecosystem, requirement["range"])
        packages.append(package)
    distinct(packages, "required packages")


def version_range(ecosystem, bounds):
    fields(bounds, ("introduced", "fixed"))
    introduced, fixed = (
        checked_version(ecosystem, bounds[name]) if bounds[name] is not None else None
        for name in ("introduced", "fixed")
    )
    if introduced is not None and fixed is not None and introduced >= fixed:
        invalid("An introduced version must precede its fixed version.")


def advisory(body):
    fields(
        body,
        ("day", "advisory_id", "package", "severity", "likelihood", "ranges"),
        ("ecosystem",),
    )
    ecosystem = package_ecosystem(body)
    identifier(body["advisory_id"], "advisory_id")
    matching_string(body["package"], "package", PACKAGE)
    integer(body["severity"], "severity", 0, 100)
    integer(body["likelihood"], "likelihood", 0, 1_000)
    advisory_ranges(ecosystem, body["ranges"])


def advisory_ranges(ecosystem, ranges):
    array(ranges, "ranges", 1, 10)
    for bounds in ranges:
        version_range(ecosystem, bounds)


def amendment(body, ecosystem):
    fields(body, ("day",), ("ranges", "severity"))
    if len(body) == 1:
        invalid("An amendment must include ranges or severity.")
    if "ranges" in body:
        advisory_ranges(ecosystem, body["ranges"])
    if "severity" in body:
        integer(body["severity"], "severity", 0, 100)


def withdrawal(body):
    fields(body, ("day",))


def exploited(body):
    fields(body, ("day",), ("since",))
    if "since" in body:
        integer(body["day"], "day", 0)
        integer(body["since"], "since", 0, body["day"])


def acceptance(body):
    fields(body, ("deployment_id", "advisory_id", "until", "day"))
    identifier(body["deployment_id"], "deployment_id")
    identifier(body["advisory_id"], "advisory_id")
    integer(body["day"], "day", 0)
    integer(body["until"], "until", body["day"])


def scan(body):
    fields(body, ("day", "packages"))
    array(body["packages"], "packages")
    packages = []
    for entry in body["packages"]:
        fields(entry, ("package", "version"), ("ecosystem",))
        ecosystem = package_ecosystem(entry)
        matching_string(entry["package"], "package", PACKAGE)
        checked_version(ecosystem, entry["version"])
        packages.append((ecosystem, entry["package"]))
    distinct(packages, "packages")


def change(body):
    fields(body, ("day",), ("criticality", "windows"))
    if len(body) == 1:
        invalid("A change must include criticality or windows.")
    if "criticality" in body:
        integer(body["criticality"], "criticality", 1, 5)
    if "windows" in body:
        windows(body["windows"])


def rotation(body):
    fields(body, ("day", "token"), ("team_id", "role"))
    if len(body) != 3:
        invalid("A token rotation must name exactly one caller.")
    if "team_id" in body:
        identifier(body["team_id"], "team_id")
    elif body["role"] not in ("feed", "scanner"):
        invalid("A token rotation role must be feed or scanner.")
    token(body["token"])


def plan(body):
    fields(body, ("day", "slots"))
    integer(body["slots"], "slots", 0, 1_000)


def freeze(body):
    fields(body, ("deployment_id", "from", "until", "day"))
    identifier(body["deployment_id"], "deployment_id")
    integer(body["day"], "day", 0)
    integer(body["from"], "from", body["day"])
    integer(body["until"], "until", body["from"])


def ecosystem_name(value):
    if type(value) is not str or value not in ECOSYSTEMS:
        invalid("ecosystem must be plain, wren, heron or crane.")
    return value


def package_ecosystem(row):
    return ecosystem_name(row.get("ecosystem", "plain"))


def checked_version(ecosystem, version):
    if type(version) is not str or len(version) > 64:
        invalid("version must be valid for its ecosystem and at most 64 characters.")
    try:
        return parsed_version(ecosystem, version)
    except ValueError:
        invalid("version must be valid for its ecosystem and at most 64 characters.")


@lru_cache(maxsize=16_384)
def parsed_version(ecosystem, version):
    from versioning import version_key

    return version_key(ecosystem, version)


@lru_cache(maxsize=16_384)
def canonical_version(ecosystem, version):
    return json_text(parsed_version(ecosystem, version))


@lru_cache(maxsize=8_192)
def range_keys(ecosystem, encoded):
    return tuple(
        tuple(
            parsed_version(ecosystem, bounds[name])
            if bounds[name] is not None
            else None
            for name in ("introduced", "fixed")
        )
        for bounds in json.loads(encoded)
    )


@lru_cache(maxsize=32_768)
def affected(ecosystem, version, encoded_ranges):
    current = parsed_version(ecosystem, version)
    return any(
        (introduced is None or introduced <= current)
        and (fixed is None or current < fixed)
        for introduced, fixed in range_keys(ecosystem, encoded_ranges)
    )
