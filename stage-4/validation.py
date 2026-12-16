import json
import re
from typing import NoReturn

from versions import ECOSYSTEMS, parse_version


class RequestError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.body = {"error": {"code": code, "message": message}}


def invalid(message) -> NoReturn:
    raise RequestError(422, "validation_failed", message)


def not_found():
    return RequestError(404, "not_found", "The requested record does not exist.")


def conflict(code, message) -> NoReturn:
    raise RequestError(409, code, message)


ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def require_object(value, required, optional=()):
    if not isinstance(value, dict):
        invalid("Expected an object.")
    keys = value.keys()
    if not keys >= set(required) or keys - set(required) - set(optional):
        invalid("An object has missing or unexpected fields.")


def require_array(value):
    if not isinstance(value, list):
        invalid("Expected an array.")


def require_integer(value, minimum, maximum=None):
    if (
        type(value) is not int
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        invalid("An integer is missing or outside its allowed range.")


def require_string(value, pattern):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        invalid("A name, ID or version is invalid.")


def require_token(value):
    if not isinstance(value, str) or not value:
        invalid("Expected a nonempty token.")


def require_windows(value):
    require_array(value)
    if not 1 <= len(value) <= 7:
        invalid("A deployment needs at least one window.")
    for window in value:
        require_integer(window, 0, 6)
    if len(set(value)) != len(value):
        invalid("Deployment windows must be distinct.")


def require_ecosystem(value):
    if not isinstance(value, str) or value not in ECOSYSTEMS:
        invalid("The package ecosystem is invalid.")


def package_key(record):
    return record.get("ecosystem", "plain"), record["package"]


def require_package(record):
    ecosystem, package = package_key(record)
    require_ecosystem(ecosystem)
    require_string(package, PACKAGE)
    return ecosystem, package


def require_version(ecosystem, value):
    try:
        return parse_version(ecosystem, value)
    except ValueError:
        invalid("The version does not match its ecosystem.")


def unique(value, values, message):
    if value in values:
        invalid(message)
    values.add(value)


def validate_reset(body):
    require_object(
        body, ("teams", "deployments", "feed_token", "scanner_token", "ops_token")
    )
    tokens: set[str] = set()
    for field in ("feed_token", "scanner_token", "ops_token"):
        require_token(body[field])
        unique(body[field], tokens, "Tokens must be distinct.")
    teams: set[str] = set()
    require_array(body["teams"])
    for team in body["teams"]:
        require_object(team, ("team_id", "token"))
        require_string(team["team_id"], ID)
        require_token(team["token"])
        unique(team["team_id"], teams, "Team IDs must be distinct.")
        unique(team["token"], tokens, "Tokens must be distinct.")
    deployments: set[str] = set()
    require_array(body["deployments"])
    for deployment in body["deployments"]:
        require_object(
            deployment, ("deployment_id", "team_id", "criticality", "windows")
        )
        require_string(deployment["deployment_id"], ID)
        require_string(deployment["team_id"], ID)
        require_integer(deployment["criticality"], 1, 5)
        require_windows(deployment["windows"])
        unique(
            deployment["deployment_id"], deployments, "Deployment IDs must be distinct."
        )
        if deployment["team_id"] not in teams:
            invalid("Every deployment needs a listed team.")


def validate_yank(body):
    require_object(body, ("day", "package", "version"), ("ecosystem",))
    ecosystem, _ = require_package(body)
    require_version(ecosystem, body["version"])


def validate_release(body):
    require_object(body, ("day", "package", "version"), ("ecosystem", "requires"))
    ecosystem, package = require_package(body)
    require_version(ecosystem, body["version"])
    requires = body.get("requires", [])
    require_array(requires)
    if len(requires) > 10:
        invalid("A release can list at most ten requirements.")
    seen = {package}
    for requirement in requires:
        require_object(requirement, ("package", "range"))
        require_string(requirement["package"], PACKAGE)
        unique(
            requirement["package"],
            seen,
            "Requirements must name distinct other packages.",
        )
        validate_range(ecosystem, requirement["range"])


def validate_range(ecosystem, interval):
    require_object(interval, ("introduced", "fixed"))
    introduced, fixed = (
        None if interval[field] is None else require_version(ecosystem, interval[field])
        for field in ("introduced", "fixed")
    )
    if introduced is not None and fixed is not None and introduced >= fixed:
        invalid("A range's introduced version must precede its fixed version.")


def validate_advisory(body):
    require_object(
        body,
        ("day", "advisory_id", "package", "ranges", "severity", "likelihood"),
        ("ecosystem",),
    )
    require_string(body["advisory_id"], ID)
    ecosystem, _ = require_package(body)
    require_integer(body["severity"], 0, 100)
    require_integer(body["likelihood"], 0, 1000)
    validate_ranges(ecosystem, body["ranges"])


def validate_ranges(ecosystem, ranges):
    require_array(ranges)
    if not 1 <= len(ranges) <= 10:
        invalid("An advisory must have from one to ten ranges.")
    for interval in ranges:
        if ecosystem is None:
            require_object(interval, ("introduced", "fixed"))
        else:
            validate_range(ecosystem, interval)


def validate_exploited(body):
    require_object(body, ("day",), ("since",))
    if "since" in body:
        require_integer(body["day"], 0)
        require_integer(body["since"], 0, body["day"])


def validate_amendment(body, ecosystem):
    require_object(body, ("day",), ("ranges", "severity"))
    if len(body) == 1:
        invalid("An amendment requires ranges or severity.")
    if "ranges" in body:
        validate_ranges(ecosystem, body["ranges"])
    if "severity" in body:
        require_integer(body["severity"], 0, 100)


def validate_withdrawal(body):
    require_object(body, ("day",))


def validate_acceptance(body):
    require_object(body, ("deployment_id", "advisory_id", "until", "day"))
    require_string(body["deployment_id"], ID)
    require_string(body["advisory_id"], ID)
    require_integer(body["day"], 0)
    require_integer(body["until"], body["day"])


def validate_scan(body):
    require_object(body, ("day", "packages"))
    require_array(body["packages"])
    packages: set[tuple[str, str]] = set()
    for entry in body["packages"]:
        require_object(entry, ("package", "version"), ("ecosystem",))
        package = require_package(entry)
        require_version(package[0], entry["version"])
        unique(package, packages, "A scan cannot list a package twice.")


def validate_freeze(body):
    require_object(body, ("day", "deployment_id", "from", "until"))
    require_string(body["deployment_id"], ID)
    require_integer(body["day"], 0)
    require_integer(body["from"], body["day"])
    require_integer(body["until"], body["from"])


def validate_change(body):
    require_object(body, ("day",), ("criticality", "windows"))
    if len(body) == 1:
        invalid("A change requires criticality or windows.")
    if "criticality" in body:
        require_integer(body["criticality"], 1, 5)
    if "windows" in body:
        require_windows(body["windows"])


def validate_token(body):
    require_object(body, ("day", "token"), ("role", "team_id"))
    if ("role" in body) == ("team_id" in body):
        invalid("Specify one role or one team ID.")
    if "role" in body and body["role"] not in ("feed", "scanner"):
        invalid("The role must be feed or scanner.")
    if "team_id" in body:
        require_string(body["team_id"], ID)
    require_token(body["token"])


def validate_plan(body):
    require_object(body, ("day", "slots"))
    require_integer(body["slots"], 0, 1000)


def object_from_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            invalid("JSON object fields must appear once.")
        result[key] = value
    return result


def reject_constant(_):
    invalid("Expected valid JSON.")


def decode_body(data):
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=object_from_pairs,
            parse_constant=reject_constant,
        )
    except (ValueError, RecursionError):
        invalid("Expected valid JSON.")
