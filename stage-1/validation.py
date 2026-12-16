import json
import re
from functools import lru_cache
from typing import NoReturn


class RequestError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.body = {"error": {"code": code, "message": message}}


def invalid(message) -> NoReturn:
    raise RequestError(422, "validation_failed", message)


def unknown() -> NoReturn:
    raise RequestError(404, "not_found", "The requested record does not exist.")


def conflict(code, message) -> NoReturn:
    raise RequestError(409, code, message)


ID = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
COMPONENT = r"(?:0|[1-9][0-9]{0,8})"
VERSION = re.compile(rf"{COMPONENT}\.{COMPONENT}\.{COMPONENT}")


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


@lru_cache(maxsize=16_384)
def version_parts(value):
    major, minor, patch = value.split(".")
    return int(major), int(minor), int(patch)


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


def validate_release(body):
    require_object(body, ("day", "package", "version"))
    require_string(body["package"], PACKAGE)
    require_string(body["version"], VERSION)


def validate_advisory(body):
    require_object(
        body, ("day", "advisory_id", "package", "ranges", "severity", "likelihood")
    )
    require_string(body["advisory_id"], ID)
    require_string(body["package"], PACKAGE)
    require_integer(body["severity"], 0, 100)
    require_integer(body["likelihood"], 0, 1000)
    require_array(body["ranges"])
    if not 1 <= len(body["ranges"]) <= 10:
        invalid("An advisory must have from one to ten ranges.")
    for interval in body["ranges"]:
        require_object(interval, ("introduced", "fixed"))
        introduced, fixed = interval["introduced"], interval["fixed"]
        for endpoint in (introduced, fixed):
            if endpoint is not None:
                require_string(endpoint, VERSION)
        if introduced is not None and fixed is not None:
            if version_parts(introduced) >= version_parts(fixed):
                invalid("A range's introduced version must precede its fixed version.")


def validate_exploited(body):
    require_object(body, ("day",))


def validate_scan(body):
    require_object(body, ("day", "packages"))
    require_array(body["packages"])
    packages: set[str] = set()
    for entry in body["packages"]:
        require_object(entry, ("package", "version"))
        require_string(entry["package"], PACKAGE)
        require_string(entry["version"], VERSION)
        unique(entry["package"], packages, "A scan cannot list a package twice.")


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
