"""Load local sample data through the running Stage 1 HTTP service."""

import json
import os
import secrets
from pathlib import Path
from urllib.request import Request, urlopen


def post(path, body, bearer=None):
    headers = {"Content-Type": "application/json"}
    if bearer is not None:
        headers["Authorization"] = f"Bearer {bearer}"
        headers["Idempotency-Key"] = secrets.token_hex(16)
    port = int(os.environ.get("PORT", "8080"))
    request = Request(
        f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), headers
    )
    with urlopen(request, timeout=5) as response:
        return response.status


def main():
    creds = {
        role: secrets.token_urlsafe(24) for role in ("feed", "scanner", "ops", "team")
    }
    post(
        "/_test/reset",
        {
            "teams": [{"team_id": "demo", "token": creds["team"]}],
            "deployments": [
                {
                    "deployment_id": "demo-app",
                    "team_id": "demo",
                    "criticality": 3,
                    "windows": [0, 1],
                }
            ],
            **{f"{role}_token": creds[role] for role in ("feed", "scanner", "ops")},
        },
    )
    for version in ("1.0.0", "1.1.0"):
        post(
            "/releases",
            {"day": 0, "package": "demo-lib", "version": version},
            creds["feed"],
        )
    post(
        "/advisories",
        {
            "day": 0,
            "advisory_id": "DEMO-1",
            "package": "demo-lib",
            "severity": 75,
            "likelihood": 150,
            "ranges": [{"introduced": None, "fixed": "1.1.0"}],
        },
        creds["feed"],
    )
    post(
        "/deployments/demo-app/scans",
        {
            "day": 0,
            "packages": [{"package": "demo-lib", "version": "1.0.0"}],
        },
        creds["scanner"],
    )
    path = Path(os.environ.get("EXPOSURE_DB", "/data/exposure.sqlite3")).with_name(
        "sample-access.json"
    )
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        os.fchmod(output.fileno(), 0o600)
        json.dump(creds, output)
    print(f"Loaded demo-app. Local sample access is stored at {path}.")


if __name__ == "__main__":
    main()
