"""HTTP entry point for Exposure."""

import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from contract import APIError, decode, encode, find_route, invalid, validate_request
from storage import DeferredResponse, Repository


MAX_BODY_BYTES = 128 * 1024 * 1024
DASHBOARD_FILES = {
    "/dashboard": ("dashboard.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, repository):
        self.repository = repository
        root = Path(__file__).resolve().parent
        self.dashboard = {
            path: ((root / filename).read_bytes(), content_type)
            for path, (filename, content_type) in DASHBOARD_FILES.items()
        }
        super().__init__(address, Handler)

    def handle_error(self, request, client_address):
        # The default traceback can include data from a request.
        print("HTTP connection failed.", file=sys.stderr)


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    timeout = 15
    disable_nagle_algorithm = True

    def version_string(self):
        return "Exposure"

    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        body = {
            "error": {"code": "invalid_http", "message": "The HTTP request is invalid."}
        }
        self.send_document(code, encode(body))

    def send_document(self, status, body=b"", content_type="application/json"):
        self.send_response(status)
        if body:
            self.send_header("Content-Type", content_type)
        if content_type.startswith("text/html"):
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            )
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def read_chunks(self):
        body = bytearray()
        while True:
            header = self.rfile.readline(8193)
            size = header.split(b";", 1)[0].strip()
            if not header.endswith(b"\r\n") or not re.fullmatch(
                rb"[0-9a-fA-F]{1,16}", size
            ):
                raise invalid("The body framing is invalid.")
            length = int(size, 16)
            if length == 0:
                while (trailer := self.rfile.readline(8193)) != b"\r\n":
                    if not trailer.endswith(b"\r\n") or b":" not in trailer:
                        raise invalid("The body framing is invalid.")
                return body
            if len(body) + length > MAX_BODY_BYTES:
                raise invalid("The request body is too large.")
            chunk = self.rfile.read(length)
            if len(chunk) != length or self.rfile.read(2) != b"\r\n":
                raise invalid("The body framing is invalid.")
            body.extend(chunk)

    def read_body(self):
        lengths = self.headers.get_all("Content-Length", [])
        transfer = self.headers.get_all("Transfer-Encoding", [])
        if transfer:
            if lengths or len(transfer) != 1 or transfer[0].lower() != "chunked":
                raise invalid("The body framing is invalid.")
            raw = self.read_chunks()
        else:
            if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0]):
                raise invalid("The body framing is invalid.")
            digits = lengths[0].lstrip("0")
            if len(digits) > len(str(MAX_BODY_BYTES)):
                raise invalid("The request body is too large.")
            length = int(digits or "0")
            if length > MAX_BODY_BYTES:
                raise invalid("The request body is too large.")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise invalid("The request body is incomplete.")
        self.body_read = True
        return raw

    def dispatch(self):
        repository = self.server.repository
        path, _, query = self.path.partition("?")
        path = unquote(path)
        route, resource_id = find_route(self.command, path)
        if route is not None and not route.roles:
            if route.operation == "health":
                return 200, encode({"status": "ok"})
            if route.operation == "export":
                return 200, repository.export()
            body = self.read_body()
            if route.operation == "reset":
                repository.reset(decode(body))
            else:
                repository.import_snapshot(body)
            return 204, b""

        headers = self.headers.get_all("Authorization", [])
        authorization = headers[0] if len(headers) == 1 else None
        with repository.lock:
            state = repository.state
            caller = state.authenticate(authorization)
            state.authorize(route, caller, resource_id)
            if self.command == "GET":
                result = state.read(caller, route.operation, resource_id, query)
        if self.command == "GET":
            return 200, encode(result)

        body = decode(self.read_body())
        keys = self.headers.get_all("Idempotency-Key", [])
        with repository.lock:
            # Reset or token rotation can occur while the request body is being read.
            state = repository.state
            caller = state.authenticate(authorization)
            state.authorize(route, caller, resource_id)
            validate_request(
                route.operation,
                body,
                advisory_ecosystem=state.advisories[resource_id].package[0]
                if route.operation == "amend"
                else None,
            )
            if len(keys) != 1 or not 1 <= len(keys[0]) <= 200:
                raise invalid("Idempotency-Key must have 1 to 200 characters.")
            result = repository.mutate(
                caller, keys[0], path, route.operation, resource_id, body
            )
        return result.resolve() if isinstance(result, DeferredResponse) else result

    def respond(self):
        self.body_read = False
        content_type = "application/json"
        path = unquote(self.path.partition("?")[0])
        dashboard = self.server.dashboard.get(path) if self.command == "GET" else None
        try:
            if dashboard is not None:
                body, content_type = dashboard
                status = 200
            else:
                status, body = self.dispatch()
        except APIError as error:
            status, body = error.status, encode(error.body)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
            return
        except Exception:
            print("An Exposure request failed internally.", file=sys.stderr)
            status = 500
            body = encode(
                {
                    "error": {
                        "code": "internal_error",
                        "message": "The request could not be processed.",
                    }
                }
            )
        if not self.body_read and (
            self.command == "POST"
            or self.headers.get("Content-Length")
            or self.headers.get("Transfer-Encoding")
        ):
            self.close_connection = True
        try:
            self.send_document(status, body, content_type)
        except (ConnectionError, TimeoutError):
            self.close_connection = True

    do_GET = respond
    do_POST = respond


def main():
    from planner import select_upgrades

    # Day values do not have a maximum in the API.
    sys.set_int_max_str_digits(0)
    os.umask(0o077)
    directory = os.environ.get(
        "EXPOSURE_STATE", Path(__file__).resolve().parent / "state"
    )
    port = int(os.environ.get("PORT", "8080"))
    repository = Repository(directory, select_upgrades)
    try:
        with Server(("0.0.0.0", port), repository) as server:
            server.serve_forever()
    finally:
        repository.close()


if __name__ == "__main__":
    main()
