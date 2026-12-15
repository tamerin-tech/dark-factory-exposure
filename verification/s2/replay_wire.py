"""Compare exact HTTP status and body bytes through Stage 1 to Stage 2 migration."""

from __future__ import annotations

import argparse
import http.client
import json

from api_check import PACKAGE
from acceptance import docker_restart
from http_check import Http, advisory, fleet, release


def post_wire(api, path, actor, key, fields):
    connection = http.client.HTTPConnection(api.host, api.port, timeout=1)
    try:
        connection.request("POST", path, json.dumps(fields, separators=(",", ":")).encode(),
                           {"Content-Type": "application/json", "Idempotency-Key": key,
                            "Authorization": f"Bearer {actor}"})
        reply = connection.getresponse()
        return reply.status, reply.read()
    finally:
        connection.close()


def check(reply, expected, action):
    if reply.status != expected:
        raise AssertionError(f"{action}: expected {expected}, got {reply.status}")
    return reply.body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-url", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--peer-url", required=True)
    parser.add_argument("--peer-container-id", required=True)
    args = parser.parse_args()
    old, target, peer = (Http(url) for url in (args.previous_url, args.url, args.peer_url))
    check(old.post("/_test/reset", body=fleet()), 204, "Stage 1 reset")
    events = [
        ("/releases", "f0", "release-old", release(PACKAGE, "1.0.0"), 201),
        ("/releases", "f0", "release-new", release(PACKAGE, "2.0.0"), 201),
        ("/advisories", "f0", "advisory", advisory("A:wire", PACKAGE,
            ranges=[{"introduced": None, "fixed": "2.0.0"}]), 201),
        ("/deployments/D:a/scans", "s0", "scan", {"day": 0, "packages": [
            {"package": PACKAGE, "version": "1.0.0"}]}, 200),
        ("/deployments/D:a/changes", "o0", "change", {"day": 1, "criticality": 5}, 200),
        ("/advisories/A:wire/exploited", "f0", "flag", {"day": 2}, 200),
        ("/tokens", "o0", "rotate", {"day": 3, "role": "feed", "token": "f1"}, 200),
        ("/plans", "o0", "plan", {"day": 3, "slots": 1}, 201),
        ("/deployments/D:a/scans", "s0", "unknown-release", {"day": 4, "packages": [
            {"package": "later-lib", "version": "1.0.0"}]}, 409),
        ("/releases", "f1", "stale", release("earlier-lib", "1.0.0", 0), 409),
    ]
    replies = []
    for path, actor, key, body, expected in events:
        wire = post_wire(old, path, actor, key, body)
        assert wire[0] == expected, f"Seed {key}: expected {expected}, got {wire[0]}"
        replies.append(wire)

    def compare(api, phase):
        for (path, actor, key, body, _), expected in zip(events, replies):
            reply = post_wire(api, path, "f1" if actor == "f0" else actor, key, body)
            assert reply == expected, f"{phase}: changed status or body for {key}"

    exported = check(old.get("/_test/export"), 200, "Stage 1 export")
    check(target.post("/_test/import", body=exported), 204, "Stage 2 migration")
    continued = release("later-lib", "1.0.0", 4)
    check(target.post("/releases", "f1", continued), 201, "sent the previously missing release")
    compare(target, "Stage 2 migration")
    transferred = check(target.get("/_test/export"), 200, "Stage 2 re-export")
    check(peer.post("/_test/import", body=transferred), 204, "Stage 2 internal transfer")
    docker_restart(peer, args.peer_container_id)
    compare(peer, "Stage 2 re-export, transfer and hard restart")
    print(f"{len(replies)} identical Stage 1 status/body byte pairs after both migration passes")


if __name__ == "__main__":
    main()
