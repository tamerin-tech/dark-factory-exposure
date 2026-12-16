import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core import Service
from storage import encode


DASHBOARD_FILES = {
    "/dashboard": ("dashboard.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


class ExposureServer(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, service):
        self.service = service
        folder = Path(__file__).resolve().parent
        self.assets = {
            path: (content_type, (folder / filename).read_bytes())
            for path, (filename, content_type) in DASHBOARD_FILES.items()
            if (folder / filename).is_file()
        }
        super().__init__(address, RequestHandler)

    def handle_error(self, request, client_address):
        print("An HTTP connection failed.", file=sys.stderr)


class RequestHandler(BaseHTTPRequestHandler):
    server: ExposureServer
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 10

    def log_message(self, _format, *args):
        pass

    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def read_body(self):
        length = self.headers.get_all("Content-Length", [])
        transfer = self.headers.get_all("Transfer-Encoding", [])
        if transfer == ["chunked"] and not length:
            return self.read_chunks()
        if not transfer and not length:
            return b""
        if transfer or len(length) != 1 or not re.fullmatch(r"[0-9]{1,18}", length[0]):
            raise ValueError("Invalid HTTP body framing.")
        size = int(length[0])
        body = self.rfile.read(size)
        if len(body) != size:
            raise ValueError("Incomplete HTTP body.")
        return body

    def read_chunks(self):
        chunks: list[bytes] = []
        while True:
            line = self.rfile.readline(8192)
            size_code = line.split(b";", 1)[0].strip()
            if not line.endswith(b"\r\n") or not re.fullmatch(
                rb"[0-9a-fA-F]{1,15}", size_code
            ):
                raise ValueError("Invalid HTTP chunk framing.")
            size = int(size_code, 16)
            if size == 0:
                while (trailer := self.rfile.readline(8192)) != b"\r\n":
                    if not trailer.endswith(b"\r\n"):
                        raise ValueError("Invalid HTTP chunk trailers.")
                return b"".join(chunks)
            chunk = self.rfile.read(size)
            if len(chunk) != size or self.rfile.read(2) != b"\r\n":
                raise ValueError("Incomplete HTTP chunk.")
            chunks.append(chunk)

    def respond(self):
        try:
            body = self.read_body()
        except (ValueError, OSError, OverflowError):
            self.close_connection = True
            body = b""
        content_type = "application/json; charset=utf-8"
        path = self.path.partition("?")[0]
        if self.command == "GET" and path in self.server.assets:
            content_type, response = self.server.assets[path]
            status = 200
        else:
            try:
                status, response = self.server.service.handle(
                    self.command, self.path, self.headers, body
                )
            except Exception as error:
                print(
                    f"Service operation failed ({type(error).__name__}).",
                    file=sys.stderr,
                )
                status = 500
                response = encode(
                    {
                        "error": {
                            "code": "internal_error",
                            "message": "The request failed.",
                        }
                    }
                )

        self.send_response(status)
        if self.close_connection:
            self.send_header("Connection", "close")
        if status != 204:
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        if response:
            self.wfile.write(response)


def main():
    sys.set_int_max_str_digits(0)
    policy_mode = os.environ.get("EXPOSURE_POLICY", "candidate")
    if policy_mode not in ("baseline", "candidate"):
        raise SystemExit("EXPOSURE_POLICY must be baseline or candidate.")
    filename = os.environ.get("EXPOSURE_DB", "/data/exposure.sqlite3")
    port = int(os.environ.get("PORT", "8080"))
    with ExposureServer(("0.0.0.0", port), Service(filename, policy_mode)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
