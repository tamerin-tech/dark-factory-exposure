"""HTTP entry point for the Stage 4 exposure API and dashboard."""

import os
import re
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote

import store
import timeline
from historical import archive_risk, check_day, deployment_at_day
import validation
from validation import ApiError, conflict, invalid, json_text, not_found


class Route:
    def __init__(self, method, path, roles, action, validator=None, lookup=None):
        self.method = method
        self.path = re.compile(path)
        self.roles = roles
        self.action = action
        self.validator = validator
        self.lookup = lookup


def get_advisory(_db, _params, advisory, _caller):
    return {"advisory": store.advisory_response(advisory)}


def get_deployment(db, query, deployment, _caller):
    day = as_of_day(db, query)
    if day is not None and day < store.current_day(db):
        deployment, packages = deployment_at_day(db, deployment, str(day))
    else:
        packages = store.deployment_packages(db, deployment["deployment_id"])
    return {"deployment": store.deployment_response(deployment, packages)}


def get_summary(db, query, _resource, _caller, state):
    day, knowledge = exposure_days(db, query)
    return state.read_summary(db, day, knowledge)


def get_exposures(db, query, _resource, caller):
    deployment_ids = query.get("deployment_id", [])
    for deployment_id in deployment_ids:
        store.deployment_by_id(db, deployment_id, caller)
    deployment_id = query_value(query, "deployment_id")
    limit_value = query_value(query, "limit", "100")
    if not re.fullmatch(r"[0-9]+", limit_value):
        invalid("limit must be an integer from 1 to 500.")
    limit = int(limit_value)
    validation.integer(limit, "limit", 1, 500)
    cursor = query_value(query, "after")
    after = None
    if cursor is not None:
        after = cursor.split("/")
        if len(after) != 2:
            invalid("after must contain two ids joined by a slash.")
        for part in after:
            validation.identifier(part, "after")
    team_id = caller["subject"] if caller["role"] == "team" else None
    ecosystem = query_value(query, "ecosystem")
    if ecosystem is not None:
        validation.ecosystem_name(ecosystem)
    day, knowledge = exposure_days(db, query)
    return store.exposure_page(
        db, deployment_id, team_id, limit, after, ecosystem, day, knowledge
    )


def exposure_days(db, query):
    day = as_of_day(db, query)
    known = query_value(query, "known")
    if known is None:
        return day, None
    if not re.fullmatch(r"[0-9]+", known):
        invalid("known must be a nonnegative integer day.")
    return day, timeline.cutoff(db, int(known), day, store.current_day(db))


def as_of_day(db, query):
    value = query_value(query, "as_of")
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]+", value):
        invalid("as_of must be a nonnegative integer day.")
    requested = int(value)
    check_day(db, requested, store.current_day(db))
    return requested


def query_value(query, parameter, default=None):
    values = query.get(parameter)
    if values is None:
        return default
    if len(values) != 1:
        invalid(f"{parameter} must appear only once.")
    return values[0]


ROUTES = (
    Route("POST", r"/releases", ("feed",), store.publish_release, validation.release),
    Route("POST", r"/yanks", ("feed",), store.yank, validation.yank),
    Route("POST", r"/freezes", ("ops", "team"), store.freeze, validation.freeze),
    Route(
        "POST", r"/acceptances", ("ops", "team"), store.accept, validation.acceptance
    ),
    Route(
        "POST", r"/advisories", ("feed",), store.publish_advisory, validation.advisory
    ),
    Route(
        "POST",
        r"/advisories/([^/]+)/amendments",
        ("feed",),
        store.amend_advisory,
        validation.amendment,
        lookup=store.advisory_by_id,
    ),
    Route(
        "POST",
        r"/advisories/([^/]+)/withdrawal",
        ("feed",),
        store.withdraw_advisory,
        validation.withdrawal,
        lookup=store.advisory_by_id,
    ),
    Route(
        "POST",
        r"/advisories/([^/]+)/exploited",
        ("feed",),
        store.mark_exploited,
        validation.exploited,
        lookup=store.advisory_by_id,
    ),
    Route(
        "GET",
        r"/advisories/([^/]+)",
        ("ops",),
        get_advisory,
        lookup=store.advisory_by_id,
    ),
    Route(
        "POST",
        r"/deployments/([^/]+)/scans",
        ("scanner",),
        store.scan,
        validation.scan,
        lookup=store.deployment_by_id,
    ),
    Route(
        "POST",
        r"/deployments/([^/]+)/changes",
        ("ops",),
        store.change,
        validation.change,
        lookup=store.deployment_by_id,
    ),
    Route(
        "GET",
        r"/deployments/([^/]+)",
        ("ops", "team"),
        get_deployment,
        lookup=store.deployment_by_id,
    ),
    Route("GET", r"/exposures", ("ops", "team"), get_exposures),
    Route("GET", r"/summary", ("ops",), get_summary),
    Route("POST", r"/tokens", ("ops",), store.rotate, validation.rotation),
    Route("POST", r"/plans", ("ops",), store.plan, validation.plan),
)

STATIC_ASSETS = {
    "/dashboard": ("dashboard.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}
ASSET_DIRECTORY = Path(__file__).resolve().parent


class ExposureServer(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, state, policy):
        self.state = state
        self.policy = policy
        super().__init__(address, ExposureHandler)

    def handle_error(self, _request, _address):
        print("Connection interrupted.", file=sys.stderr)

    def server_close(self):
        super().server_close()
        self.state.close()


class ExposureHandler(BaseHTTPRequestHandler):
    server: ExposureServer

    def do_GET(self):
        asset = STATIC_ASSETS.get(self.path.partition("?")[0])
        if asset is None:
            self.serve_request()
            return
        filename, content_type = asset
        try:
            payload = (ASSET_DIRECTORY / filename).read_bytes()
        except FileNotFoundError:
            self.send_json(
                404,
                {
                    "error": {
                        "code": "not_found",
                        "message": "The requested asset was not found.",
                    }
                },
            )
            return
        self.send_payload(200, payload, content_type)

    def do_POST(self):
        self.serve_request()

    def log_message(self, _format, *_arguments):
        pass

    def send_error(self, code, message=None, explain=None):
        if code == HTTPStatus.NOT_IMPLEMENTED:
            status, body = (
                404,
                {
                    "error": {
                        "code": "not_found",
                        "message": "The requested resource was not found.",
                    }
                },
            )
        else:
            status = code
            body = {
                "error": {
                    "code": "validation_failed",
                    "message": "The HTTP request is invalid.",
                }
            }
        self.send_json(status, body)

    def serve_request(self):
        try:
            status, body = self.dispatch()
        except ApiError as error:
            status, body = error.status, error.body
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except Exception as error:
            print(f"Request failed ({type(error).__name__}).", file=sys.stderr)
            status, body = (
                500,
                {
                    "error": {
                        "code": "internal_error",
                        "message": "The request could not be completed.",
                    }
                },
            )
        self.send_json(status, body)

    def send_json(self, status, body):
        if isinstance(body, bytes):
            payload = body
        else:
            payload = b"" if body is None else json_text(body).encode("utf-8")
        content_type = "application/json; charset=utf-8" if body is not None else None
        self.send_payload(status, payload, content_type)

    def send_payload(self, status, payload, content_type):
        self.send_response(status)
        self.send_header("Content-Length", str(len(payload)))
        if content_type is not None:
            self.send_header("Content-Type", content_type)
        self.end_headers()
        if payload and self.command != "HEAD":
            self.wfile.write(payload)

    def dispatch(self):
        path, _, query = self.path.partition("?")
        state = self.server.state
        if self.command == "GET" and path == "/health":
            return 200, {"status": "ok"}
        if self.command == "GET" and path == "/_test/export":
            return 200, state.export_state()
        if self.command == "POST" and path == "/_test/reset":
            body = self.read_json()
            validation.reset(body)
            state.reset(body)
            return 204, None
        if self.command == "POST" and path == "/_test/import":
            state.import_state(self.read_json())
            return 204, None
        for route in ROUTES:
            match = route.path.fullmatch(path)
            if match is not None and self.command == route.method:
                return self.authorized_dispatch(route, path, query, match.groups())
        not_found()

    def authorized_dispatch(self, route, path, query, identifiers):
        state = self.server.state
        if route.validator is not None:
            try:
                body = self.read_json()
            except ApiError as error:
                body = error
            return state.write_request(
                lambda db, responses: self.invoke(
                    db, route, path, query, identifiers, body, responses
                )
            )
        with state.transaction() as db:
            return self.invoke(db, route, path, query, identifiers)

    def invoke(self, db, route, path, query, identifiers, body=None, responses=None):
        caller = self.authenticate(db)
        if caller["role"] not in route.roles:
            raise ApiError(
                403, "forbidden", "This caller cannot perform the requested operation."
            )
        resource = None
        if route.lookup is not None:
            resource = route.lookup(db, unquote(identifiers[0]), caller)
        if route.validator is not None:
            return self.mutate(db, caller, route, path, resource, body, responses)
        params = parse_qs(query, keep_blank_values=True)
        if route.action is get_summary:
            return 200, route.action(db, params, resource, caller, self.server.state)
        return 200, route.action(db, params, resource, caller)

    def authenticate(self, db):
        headers = self.headers.get_all("Authorization") or []
        if len(headers) == 1:
            scheme, _, token = headers[0].partition(" ")
            if scheme.lower() == "bearer" and token:
                caller = store.active_caller(db, token)
                if caller is not None:
                    return caller
        raise ApiError(401, "unauthenticated", "A valid bearer token is required.")

    def read_json(self):
        lengths = self.headers.get_all("Content-Length") or []
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0]):
            invalid("A JSON request body is required.")
        length = int(lengths[0])
        try:
            payload = self.rfile.read(length)
        except (OverflowError, ValueError):
            invalid("The request body length is invalid.")
        if len(payload) != length:
            invalid("The request body ended before its declared length.")
        return validation.parse_json(payload)

    def mutate(self, db, caller, route, path, resource, body, responses):
        if isinstance(body, ApiError):
            raise body
        if route.validator is validation.amendment:
            route.validator(body, resource["ecosystem"])
        else:
            route.validator(body)
        validation.integer(body["day"], "day", 0)
        keys = self.headers.get_all("Idempotency-Key") or []
        if len(keys) != 1 or not 1 <= len(keys[0]) <= 200:
            invalid("Idempotency-Key must contain 1 to 200 characters.")

        identity = (caller["role"], caller["subject"], store.fingerprint(keys[0]))
        request_fingerprint = store.fingerprint(json_text(body))
        completed = responses.get(identity)
        if completed is None:
            row = db.execute(
                """
                SELECT path, request_fingerprint, status, body FROM responses
                WHERE role = ? AND subject = ? AND request_key = ?
            """,
                identity,
            ).fetchone()
            if row is not None:
                completed = (
                    row["path"],
                    row["request_fingerprint"],
                    row["status"],
                    row["body"].encode("utf-8"),
                )
                responses[identity] = completed
        if completed is not None:
            previous_path, previous_request, previous_status, previous_body = completed
            if previous_path != path or previous_request != request_fingerprint:
                conflict(
                    "idempotency_key_reuse",
                    "This key was already used with a different request.",
                )
            return previous_status, previous_body

        db.execute("SAVEPOINT operation")
        try:
            current = store.current_day(db)
            earliest = (
                max(current - 14, timeline.scan_floor(db))
                if route.action is store.scan
                else current
            )
            if body["day"] < earliest:
                conflict(
                    "stale_time", "The request day precedes the highest accepted day."
                )
            if body["day"] > current:
                archive_risk(db, current)
            timeline.record_accepted_order(db, body["day"], current)
            if route.action is store.plan:
                status, response = route.action(db, body, resource, self.server.policy)
            elif route.action in (store.freeze, store.accept):
                status, response = route.action(db, body, caller)
            else:
                status, response = route.action(db, body, resource)
            if body["day"] > current:
                db.execute(
                    "UPDATE clock SET day = ? WHERE singleton = 1", (str(body["day"]),)
                )
        except ApiError as error:
            db.execute("ROLLBACK TO operation")
            status, response = error.status, error.body
        db.execute("RELEASE operation")
        response_json = response if isinstance(response, str) else json_text(response)
        db.execute(
            "INSERT INTO responses VALUES (?, ?, ?, ?, ?, ?, ?)",
            (*identity, path, request_fingerprint, status, response_json),
        )
        payload = response_json.encode("utf-8")
        responses[identity] = (path, request_fingerprint, status, payload)
        return status, payload


def main():
    sys.set_int_max_str_digits(0)
    policy = os.environ.get("EXPOSURE_POLICY", "optimized")
    if policy not in {"baseline", "optimized"}:
        raise SystemExit("EXPOSURE_POLICY must be baseline or optimized.")
    db_path = os.environ.get("EXPOSURE_DB", "/data/exposure.sqlite3")
    http_port = int(os.environ.get("PORT", "8080"))
    with ExposureServer(("0.0.0.0", http_port), store.Store(db_path), policy) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
