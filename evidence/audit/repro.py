#!/usr/bin/env python3
"""Reproduce the two known defects of this run against a running stage folder (stages 2 to 4).

usage: python3 repro.py http://localhost:8080 [chain length, default 10]

It resets the service (POST /_test/reset), so run it against a throwaway container only.
Stdlib only. Prints what the spec asks for next to what the service answers.
"""
import json
import sys
import time
import urllib.error
import urllib.request

base = sys.argv[1].rstrip("/")
length = int(sys.argv[2]) if len(sys.argv) > 2 else 10
count = 0


def call(method, path, body=None, token=None):
    global count
    count += 1
    headers = {"Content-Type": "application/json", "Idempotency-Key": f"repro-{count}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            text = response.read().decode()
            return response.status, json.loads(text) if text else None
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        return error.code, json.loads(text) if text else None


def reset(deployments):
    status, _ = call("POST", "/_test/reset", {
        "teams": [{"team_id": "t1", "token": "team"}], "deployments": deployments,
        "feed_token": "feed", "scanner_token": "scan", "ops_token": "ops"})
    assert status == 204, status


def deployment(name):
    return {"deployment_id": name, "team_id": "t1", "criticality": 5, "windows": [0, 1, 2, 3, 4, 5, 6]}


print("1. Version order when a part is only zeros (stage-2 spec, crane: '~ is older than the end of a run')")
reset([deployment("d1")])
for version in ("0~rc1", "0"):
    status, _ = call("POST", "/releases", {"ecosystem": "crane", "package": "libz", "version": version,
                                           "day": 0}, "feed")
    assert status == 201, (version, status)
status, body = call("POST", "/advisories", {
    "advisory_id": "A1", "ecosystem": "crane", "package": "libz",
    "ranges": [{"introduced": "0~rc1", "fixed": "0"}], "severity": 50, "likelihood": 100, "day": 0}, "feed")
print(f"   advisory with range introduced 0~rc1, fixed 0: spec 201 (0~rc1 is older than 0); "
      f"service {status} {(body or {}).get('error', '')}")

print(f"2. A plan over an unsatisfiable chain of {length} packages, three newer versions each (limit 1 s)")
reset([deployment("d1")])
for i in range(length):
    nxt = f"c{i + 1}" if i + 1 < length else "absent"
    requires = ([{"package": f"c{i + 1}", "range": {"introduced": "1.0.0", "fixed": "2.0.0"}}]
                if i + 1 < length else [])
    call("POST", "/releases", {"ecosystem": "wren", "package": f"c{i}", "version": "1.0.0", "day": 0,
                               "requires": requires}, "feed")
    for minor in range(3):
        call("POST", "/releases", {"ecosystem": "wren", "package": f"c{i}", "version": f"2.{minor}.0", "day": 0,
                                   "requires": [{"package": nxt,
                                                 "range": {"introduced": "2.0.0", "fixed": "3.0.0"}}]}, "feed")
call("POST", "/advisories", {"advisory_id": "A1", "ecosystem": "wren", "package": "c0",
                             "ranges": [{"introduced": None, "fixed": "2.0.0"}], "severity": 95,
                             "likelihood": 500, "day": 0}, "feed")
status, _ = call("POST", "/deployments/d1/scans", {"day": 0, "packages": [
    {"ecosystem": "wren", "package": f"c{i}", "version": "1.0.0"} for i in range(length)]}, "scan")
assert status in (200, 201), status
started = time.perf_counter()
status, body = call("POST", "/plans", {"day": 0, "slots": length + 2}, "ops")
elapsed = time.perf_counter() - started
print(f"   POST /plans: {status} in {elapsed:.2f} s; upgrades {body['plan']['upgrades']} "
      f"(the empty plan is right; the time is the defect)")
