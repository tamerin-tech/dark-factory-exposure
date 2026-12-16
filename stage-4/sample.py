"""Load a disposable Stage 2 review fleet through the service API."""

import argparse
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4


ACCESS_FILE = Path("/tmp/exposure-sample-access")
RELAY_VIA = ["edge-gateway", "traffic-worker"]


def _post(base_url, path, body, expected, *, credential=None):
    headers = {"Content-Type": "application/json"}
    if credential is not None:
        headers["Authorization"] = f"Bearer {credential}"
        headers["Idempotency-Key"] = uuid4().hex
    request = Request(
        f"{base_url}{path}",
        data=json.dumps(body).encode(),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if response.status != expected:
                raise RuntimeError(f"POST {path} returned HTTP {response.status}.")
    except HTTPError as error:
        raise RuntimeError(f"POST {path} returned HTTP {error.code}.") from None


def _package(ecosystem, package, version):
    return {"ecosystem": ecosystem, "package": package, "version": version}


def _get(base_url, path, credential):
    request = Request(
        f"{base_url}{path}", headers={"Authorization": f"Bearer {credential}"}
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"GET {path} returned HTTP {error.code}.") from None


def _verify_provenance(base_url, credential):
    path = "/exposures?deployment_id=edge-api&ecosystem=wren&limit=50"
    rows = _get(base_url, path, credential)["exposures"]
    if [(row["advisory_id"], row["via"]) for row in rows] != [("EX-101", RELAY_VIA)]:
        raise RuntimeError(
            "The sample's relay exposure did not show the expected via packages."
        )


def _verify_accepted_revision(base_url, credential):
    advisory = _get(base_url, "/advisories/EX-310", credential)["advisory"]
    if advisory["severity"] != 72 or advisory["amended_day"] != 18:
        raise RuntimeError("The sample's reporting advisory revision is missing.")

    path = "/exposures?deployment_id=reporting&ecosystem=heron&limit=50"
    before = _get(base_url, f"{path}&as_of=4", credential)["exposures"]
    now = _get(base_url, path, credential)["exposures"]
    for rows, deadline, accepted_until in ((before, 90, None), (now, 30, 55)):
        evidence = [
            (row["advisory_id"], row["fix_by"], row["accepted_until"], row["overdue"])
            for row in rows
        ]
        if evidence != [("EX-310", deadline, accepted_until, False)]:
            raise RuntimeError(
                "The sample's reporting exposure did not show the revised deadline and acceptance."
            )


def load_sample(base_url):
    feed, scanner, ops = (token_urlsafe(24) for _ in range(3))
    _post(
        base_url,
        "/_test/reset",
        {
            "teams": [
                {"team_id": "platform", "token": token_urlsafe(24)},
                {"team_id": "data", "token": token_urlsafe(24)},
            ],
            "deployments": [
                {
                    "deployment_id": "edge-api",
                    "team_id": "platform",
                    "criticality": 5,
                    "windows": [0, 3],
                },
                {
                    "deployment_id": "job-worker",
                    "team_id": "platform",
                    "criticality": 2,
                    "windows": [1, 4],
                },
                {
                    "deployment_id": "reporting",
                    "team_id": "data",
                    "criticality": 4,
                    "windows": [2, 5],
                },
            ],
            "feed_token": feed,
            "scanner_token": scanner,
            "ops_token": ops,
        },
        204,
    )

    inventory = {
        "edge-api": [
            _package("wren", "relay", "1.3.0"),
            _package("plain", "libz", "1.2.0"),
        ],
        "job-worker": [
            _package("crane", "job-runner", "1:2.0-1"),
            _package("wren", "relay", "1.4.0"),
        ],
        "reporting": [_package("heron", "reports-core", "2.0rc1")],
    }
    fixes = [
        _package("plain", "libz", "1.3.0"),
        _package("heron", "reports-core", "2.0"),
    ]
    requirements = {
        "edge-gateway": ("relay-helper", "1.0.0"),
        "relay-helper": ("relay", "1.3.0"),
        "traffic-worker": ("relay", "1.3.0"),
    }
    inventory["edge-api"].extend(
        _package("wren", name, "1.0.0") for name in requirements
    )
    for release in [row for packages in inventory.values() for row in packages] + fixes:
        body = {**release, "day": 0}
        if release["package"] in requirements:
            dependency, first = requirements[release["package"]]
            body["requires"] = [
                {
                    "package": dependency,
                    "range": {"introduced": first, "fixed": "2.0.0"},
                }
            ]
        _post(base_url, "/releases", body, 201, credential=feed)

    for advisory_id, ecosystem, name, fixed, severity in (
        ("EX-101", "wren", "relay", "1.4.0", 97),
        ("EX-205", "plain", "libz", "1.3.0", 75),
        ("EX-310", "heron", "reports-core", "2.0", 65),
    ):
        _post(
            base_url,
            "/advisories",
            {
                "advisory_id": advisory_id,
                "ecosystem": ecosystem,
                "package": name,
                "ranges": [{"introduced": None, "fixed": fixed}],
                "severity": severity,
                "likelihood": 120,
                "day": 0,
            },
            201,
            credential=feed,
        )
    for deployment_id, packages in inventory.items():
        _post(
            base_url,
            f"/deployments/{deployment_id}/scans",
            {"day": 0, "packages": packages},
            200,
            credential=scanner,
        )
    _post(base_url, "/advisories/EX-101/exploited", {"day": 4}, 200, credential=feed)
    _post(
        base_url,
        "/acceptances",
        {"deployment_id": "reporting", "advisory_id": "EX-310", "day": 12, "until": 55},
        201,
        credential=ops,
    )
    _post(
        base_url,
        "/advisories/EX-310/amendments",
        {"day": 18, "severity": 72},
        200,
        credential=feed,
    )
    _post(base_url, "/plans", {"day": 41, "slots": 0}, 201, credential=ops)
    _verify_provenance(base_url, ops)
    _verify_accepted_revision(base_url, ops)
    return ops


def _port(text):
    value = int(text)
    if not 1 <= value <= 65535:
        raise argparse.ArgumentTypeError("port must be from 1 to 65535")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host-port", type=_port, help="published port when it differs from PORT"
    )
    args = parser.parse_args()
    port = _port(os.environ.get("PORT", "8080"))
    credential = load_sample(f"http://127.0.0.1:{port}")
    with NamedTemporaryFile(mode="w", dir=ACCESS_FILE.parent, delete=False) as access:
        access.write(credential + "\n")
    Path(access.name).replace(ACCESS_FILE)

    print(f"Open http://127.0.0.1:{args.host_port or port}/dashboard")
    print(
        f"Use the ops token in {ACCESS_FILE} inside this container, then choose Open dashboard."
    )
    print(
        "All ecosystems shows exploited, overdue and open exposures. Crane shows the empty state."
    )
    print(
        "The sample's relay exposure has edge-gateway and traffic-worker as its via packages."
    )
    print(
        "The reporting advisory revision moved its deadline to day 30. Its risk is accepted through day 55."
    )
    print("Refresh fleet reloads the current view.")
    print("Open dashboard with an empty token to see the access error.")


if __name__ == "__main__":
    main()
