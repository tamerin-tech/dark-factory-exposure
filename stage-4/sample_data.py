"""Load a disposable fleet with late observations and accepted risk."""

import argparse
import json
import os
import secrets
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


# Each row supplies the released spelling, scanner spelling, and fixed release.
PACKAGES = (
    ("plain", "image-codec", "1.4.2", "1.4.2", "1.5.0", 96),
    ("wren", "request-client", "1.8.0-rc.2", "1.8.0-rc.2+build.04", "1.8.0", 83),
    ("heron", "report-engine", "2.0.dev2", "2.dev2", "2.0", 63),
    ("crane", "image-codec", "2:0.9~rc1-1", "2:00.09~rc1-01", "2:0.9-1", 72),
)


def load(port: int) -> str:
    base = f"http://127.0.0.1:{port}"
    roles = {role: secrets.token_urlsafe(24) for role in ("feed", "scanner", "ops")}
    teams = [
        {"team_id": name, "token": secrets.token_urlsafe(24)}
        for name in ("compute", "reports")
    ]
    deployments = [
        {
            "deployment_id": f"{region}-{index:02}",
            "team_id": teams[index % len(teams)]["team_id"],
            "criticality": 1 + index % 5,
            "windows": [index % 7, (index + 3) % 7],
        }
        for region in ("east", "central", "west")
        for index in range(1, 21)
    ]
    sequence = 0

    def post(path, body, expected, role=None):
        nonlocal sequence
        sequence += 1
        headers = {"Content-Type": "application/json"}
        if role is not None:
            headers["Authorization"] = f"Bearer {roles[role]}"
            headers["Idempotency-Key"] = f"sample-{sequence}"
        request = Request(
            base + path, json.dumps(body).encode(), headers, method="POST"
        )
        try:
            with urlopen(request, timeout=10) as response:
                if response.status != expected:
                    raise SystemExit(f"POST {path} returned HTTP {response.status}")
        except HTTPError as error:
            raise SystemExit(f"POST {path} returned HTTP {error.code}") from None
        except URLError:
            raise SystemExit(f"Could not reach the service at {base}") from None

    post(
        "/_test/reset",
        {
            "teams": teams,
            "deployments": deployments,
            **{f"{role}_token": value for role, value in roles.items()},
        },
        204,
    )
    installed = []
    for ecosystem, package, released, scanned, fixed, severity in PACKAGES:
        named = {"ecosystem": ecosystem, "package": package}
        for version in (released, fixed):
            post("/releases", {**named, "version": version, "day": 0}, 201, "feed")
        post(
            "/advisories",
            {
                **named,
                "advisory_id": f"EX-{ecosystem}",
                "ranges": [{"introduced": None, "fixed": fixed}],
                "severity": severity,
                "likelihood": 150,
                "day": 0,
            },
            201,
            "feed",
        )
        installed.append({**named, "version": scanned})
    web = {"ecosystem": "wren", "package": "web-frontend", "version": "1.0.0"}
    worker = {"ecosystem": "wren", "package": "report-worker", "version": "1.0.0"}
    for client in (web, worker):
        post(
            "/releases",
            {
                **client,
                "day": 0,
                "requires": [
                    {
                        "package": "request-client",
                        "range": {"introduced": "1.8.0-rc.2", "fixed": "1.8.0"},
                    }
                ],
            },
            201,
            "feed",
        )
    post(
        "/releases",
        {
            **web,
            "version": "2.0.0",
            "day": 0,
            "requires": [
                {
                    "package": "request-client",
                    "range": {"introduced": "1.8.0", "fixed": None},
                }
            ],
        },
        201,
        "feed",
    )
    for deployment in deployments:
        deployment_id = deployment["deployment_id"]
        post(
            f"/deployments/{deployment_id}/scans",
            {"packages": [*installed, web], "day": 0},
            200,
            "scanner",
        )
    post("/advisories/EX-wren/exploited", {"day": 3, "since": 1}, 200, "feed")
    post(
        f"/deployments/{deployments[0]['deployment_id']}/changes",
        {"criticality": 5, "day": 14},
        200,
        "ops",
    )
    post(
        "/deployments/central-01/scans",
        {"packages": [*installed, worker], "day": 2},
        200,
        "scanner",
    )
    post(
        "/acceptances",
        {
            "deployment_id": "central-01",
            "advisory_id": "EX-wren",
            "day": 14,
            "until": 20,
        },
        201,
        "ops",
    )
    return roles["ops"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dashboard-port", type=int, help="host port when Docker maps a different port"
    )
    args = parser.parse_args()
    port = int(os.environ.get("PORT", "8080"))
    credential = load(port)
    print(f"Dashboard  http://127.0.0.1:{args.dashboard_port or port}/dashboard")
    print(f"Ops token  {credential}")
    print("Current    Select Wren. Central-01 has risk accepted through day 20.")
    print("History    View day 2 with Known on day set to 2, then leave it blank.")
    print(
        "           Compare central-01 before and after the late scan and exploitation flag."
    )


if __name__ == "__main__":
    main()
