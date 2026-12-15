"""Black-box HTTP driver shared by the Stage 1 checks."""

from __future__ import annotations

import http.client
import itertools
import json
import time
from dataclasses import dataclass
from urllib.parse import urlsplit


UNSET = object()
ALL_DAYS = list(range(7))


@dataclass(frozen=True)
class Reply:
    status: int
    body: object
    seconds: float


class Http:
    def __init__(self, url):
        parts = urlsplit(url)
        if parts.scheme != "http" or not parts.hostname or parts.path not in ("", "/"):
            raise ValueError("Supply an HTTP origin such as http://127.0.0.1:8080")
        self.host = parts.hostname
        self.port = parts.port or 80
        self.keys = itertools.count()

    def request(self, method, path, *, actor=None, body=UNSET, key=None, raw=None, timeout=None):
        headers = {}
        if actor is not None:
            headers["Authorization"] = f"Bearer {actor}"
        if key is not None:
            headers["Idempotency-Key"] = key
        if body is not UNSET:
            raw = json.dumps(body, allow_nan=False, separators=(",", ":")).encode()
        if raw is not None:
            headers["Content-Type"] = "application/json"

        limit = timeout or (10.0 if method == "POST" and path.startswith("/_test/") else 1.0)
        started = time.monotonic()
        connection = http.client.HTTPConnection(self.host, self.port, timeout=limit)
        try:
            connection.request(method, path, body=raw, headers=headers)
            response = connection.getresponse()
            payload = response.read()
        finally:
            connection.close()

        elapsed = time.monotonic() - started
        if elapsed > limit:
            raise AssertionError(f"{method} {path} took {elapsed:.3f}s with a {limit:g}s limit")
        if not payload:
            decoded = None
        else:
            try:
                decoded = json.loads(payload)
            except ValueError:
                if path != "/health":
                    raise AssertionError(f"{method} {path} returned a non-JSON body") from None
                decoded = None
        return Reply(response.status, decoded, elapsed)

    def get(self, path, actor=None):
        return self.request("GET", path, actor=actor)

    def post(self, path, actor=None, body=UNSET, *, key=UNSET, raw=None):
        if key is UNSET and not path.startswith("/_test/"):
            key = f"r{next(self.keys)}"
        return self.request("POST", path, actor=actor, body=body,
                            key=None if key is UNSET else key, raw=raw)


def deployment(name, team="T.0", *, criticality=2, windows=ALL_DAYS):
    return {"deployment_id": name, "team_id": team, "criticality": criticality,
            "windows": list(windows)}


def fleet(rows=None, team_count=3):
    return {"teams": [{"team_id": f"T.{i}", "token": f"u{i}"} for i in range(team_count)],
            "deployments": [deployment("D:a"), deployment("D.b", "T.1"),
                            deployment("D_z", windows=[0])] if rows is None else rows,
            "feed_token": "f0", "scanner_token": "s0", "ops_token": "o0"}


def release(package="lib-a", version="1.9.0", day=0):
    return {"package": package, "version": version, "day": day}


def advisory(name="A:0", package="lib-a", *, severity=90, likelihood=0, day=0, ranges=None):
    return {"advisory_id": name, "package": package, "day": day, "severity": severity,
            "likelihood": likelihood, "ranges": [{"introduced": None, "fixed": "1.10.0"}]
            if ranges is None else ranges}


def scan(day=0, packages=None):
    if packages is None:
        packages = [("lib-a", "1.9.0")]
    return {"day": day, "packages": [{"package": name, "version": version}
                                    for name, version in packages]}
