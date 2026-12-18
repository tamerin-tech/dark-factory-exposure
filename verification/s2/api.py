"""Black-box Stage 2 API, grouped-plan and cross-version transfer checks."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
import sys
from threading import Barrier
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s1"))
import contract as s1  # noqa: E402


YANK = "/yanks"
FREEZE = "/freezes"
ECOSYSTEMS = ("crane", "heron", "plain", "wren")


def release(package, version, ecosystem=None, day=0):
    data = s1.release(package, version, day)
    if ecosystem is not None:
        data["ecosystem"] = ecosystem
    return data


def installed(package, version, ecosystem=None):
    data = s1.installed(package, version)
    if ecosystem is not None:
        data["ecosystem"] = ecosystem
    return data


def publication(
    identity, ecosystem, lower, upper, *, package="lib-test", severity=90, day=0
):
    body = s1.advisory(identity, package, severity, day)
    body["ranges"] = [{"introduced": lower, "fixed": upper}]
    if ecosystem is not None:
        body["ecosystem"] = ecosystem
    return body


def publish(http, ecosystem, version, package="lib-test", day=0):
    body = release(package, version, ecosystem, day)
    expected = {"release": {**body, "ecosystem": ecosystem or "plain"}}
    return s1.good(http.post(s1.RELEASE, "feed", body), 201, s1.RELEASE, expected)


def disclose(http, body):
    expected = {
        "advisory": {
            **{field: value for field, value in body.items() if field != "day"},
            "ecosystem": body.get("ecosystem", "plain"),
            "published_day": body["day"],
            "exploited_day": None,
        }
    }
    return s1.good(http.post(s1.ADVISORY, "feed", body), 201, s1.ADVISORY, expected)


def scan(http, deployment, packages, day=0):
    path = f"/deployments/{deployment}/scans"
    return s1.good(
        http.post(path, "scanner", {"day": day, "packages": packages}), 200, path
    )["deployment"]


def exposures(http, who="ops", **params):
    path = s1.query(s1.EXPOSURES, **params) if params else s1.EXPOSURES
    return s1.good(http.get(path, who), 200, path)["exposures"]


def ecosystem_identity(http):
    http.reset()
    examples = {
        "crane": ("2:0.9~rc1-1", "2:0.9"),
        "heron": ("1.6rc2", "1.6"),
        "plain": ("1.9.0", "1.10.0"),
        "wren": ("1.6.0-rc.2+origin.007", "1.6.0"),
    }
    original = []
    for identity, (eco, (prior, newer)) in enumerate(examples.items()):
        discriminator = None if eco == "plain" else eco
        publish(http, discriminator, prior)
        publish(http, eco, newer)
        disclose(http, publication(f"A{identity}", discriminator, None, newer))
        original.append(installed("lib-test", prior, discriminator))
    publish(http, "crane", "1", "a-package")
    original.append(installed("a-package", "1", "crane"))
    reversed_packages = list(reversed(original))
    main = scan(http, "D1", reversed_packages)
    expected = sorted(
        [
            {**package, "ecosystem": package.get("ecosystem", "plain")}
            for package in original
        ],
        key=lambda package: (package["ecosystem"], package["package"]),
    )
    s1.named(main["packages"], expected, "ecosystem then package order")
    for role in ("ops", "team1"):
        s1.named(
            s1.good(http.get(s1.DEPLOYMENT, role), 200, "deployment read"),
            {"deployment": {"packages": expected}},
            f"{role} sees expanded packages",
        )
    shown = exposures(http)
    s1.equal(
        [item["ecosystem"] for item in shown],
        list(ECOSYSTEMS),
        "unfiltered exposure ecosystems",
    )
    for identity, eco in enumerate(examples):
        [row] = exposures(http, "team1", ecosystem=eco, deployment_id="D1", limit=1)
        s1.named(
            row,
            {
                "deployment_id": "D1",
                "advisory_id": f"A{identity}",
                "package": "lib-test",
                "ecosystem": eco,
            },
            "ecosystem-filtered exposure",
        )
        s1.equal(
            exposures(http, "team2", ecosystem=eco), [], "team isolation under filter"
        )
    with_plain_alias = [installed("lib-test", examples["plain"][0], "plain"), *original]
    s1.reject(
        http.post(s1.SCAN, "scanner", {"day": 0, "packages": with_plain_alias}),
        "implicit and explicit plain name duplicate",
    )
    s1.error(
        http.post(
            s1.SCAN,
            "scanner",
            {"day": 0, "packages": [installed("a-package", "1.0", "heron")]},
        ),
        409,
        "unknown_release",
        "name only released in another ecosystem",
    )
    s1.equal(len(exposures(http)), 4, "refused scans preserve all ecosystem exposures")


ORDER = {
    "wren": (
        "1.0.0-A",
        "1.0.0-a",
        "1.0.0-rc",
        "1.0.0-rc.2",
        "1.0.0-rc.10",
        "1.0.0-0",
        "1.0.0-0.0",
        "1.0.0-1",
        "1.0.0",
        "1.0.1-a",
    ),
    "heron": (
        "1.dev0",
        "1.0.dev1",
        "1.0a0",
        "1.0a1",
        "1.0b0",
        "1.0rc0",
        "1.0",
        "1.0.post0",
        "1.0.0.post1",
        "1.0.0.0.1.dev0",
        "1!0",
    ),
    "crane": (
        "1~",
        "1",
        "1A",
        "1a",
        "1.",
        "1+",
        "1+2",
        "1+10",
        "1+10-1~",
        "1+10-1",
        "1+10-1A",
        "2:0",
    ),
}
ALIASES = {
    "wren": ("1.0.0", "1.0.0+Build.0007"),
    "heron": ("1.0", "0!1.0.0.0"),
    "crane": ("1+2", "0:01+02-00"),
}


def version_order(http):
    for eco, early_to_late in ORDER.items():
        http.reset()
        package = "versions"
        original, alias = ALIASES[eco]
        for version in reversed(early_to_late):
            publish(http, eco, version, package)
        s1.error(
            http.post(s1.RELEASE, "feed", release(package, alias, eco)),
            409,
            "already_released",
            f"{eco} equivalent released spelling",
        )
        s1.reject(
            http.post(
                s1.ADVISORY,
                "feed",
                publication("equal", eco, original, alias, package=package),
            ),
            f"{eco} equal range bounds",
        )
        intervals = (*early_to_late, None)
        for index, (lower, upper) in enumerate(zip(intervals, intervals[1:])):
            disclose(http, publication(f"R{index}", eco, lower, upper, package=package))
        for index, version in enumerate(early_to_late):
            spelling = alias if version == original else version
            item = installed(package, spelling, eco)
            s1.named(
                scan(http, "D1", [item]),
                {"packages": [item]},
                f"{eco} retains scanned spelling",
            )
            s1.named(
                exposures(http, ecosystem=eco),
                [{"advisory_id": f"R{index}", "version": spelling, "ecosystem": eco}],
                f"{eco} right-open adjacent interval for {version}",
            )
        release_alias = (
            f"1.0.0+{'a' * 58}"
            if eco == "wren"
            else "1" + ("A" * 63 if eco == "crane" else "")
        )
        if eco in ("wren", "crane"):
            s1.equal(len(release_alias), 64, f"{eco} fixture version length")
            publish(http, eco, release_alias, package="length-check")


INVALID = {
    "plain": ("1.0", "1.0.0-a", "1.0.0\n", "1.02.0", "1.1234567890.0"),
    "wren": (
        "1.0",
        "01.0.0",
        "1.0.0-00",
        "1.0.0-1000000000",
        "1.0.0-a..b",
        "1.0.0+a..b",
        "1.0.0-a_1",
        "1.0.0+",
        "1.0.0+β",
        "1.0.0\n",
        "1.0.0+" + "a" * 59,
    ),
    "heron": (
        "1.0.0.0.0.0",
        "00!1",
        "1.00",
        "1!1!1",
        "1.0RC1",
        "1.0-rc1",
        "1.0rc1.post1",
        "1.0rc01",
        "1.0.dev",
        "1.0\n",
        "1.1234567890",
    ),
    "crane": (
        "a1",
        "01:1",
        "1:1:1",
        "1-2-3",
        "1-",
        "1_0",
        "1-2_",
        "1.1234567890",
        "1-1234567890",
        "1.0\n",
        "1" + "A" * 64,
    ),
}
VALID = {"plain": "1.0.0", "wren": "1.0.0-a", "heron": "1", "crane": "1"}


def stage2_validation(http):
    http.reset()
    for eco, patterns in INVALID.items():
        for bad in (*patterns, None, "", 1, False, [], {}):
            s1.reject(
                http.post(s1.RELEASE, "feed", release("versions", bad, eco)),
                f"{eco} release grammar",
            )
            s1.reject(
                http.post(
                    s1.SCAN,
                    "scanner",
                    {"day": 0, "packages": [installed("versions", bad, eco)]},
                ),
                f"{eco} nested scan grammar",
            )
            s1.reject(
                http.post(YANK, "feed", release("versions", bad, eco)),
                f"{eco} yank grammar",
            )
            if bad is not None:
                for bound in ("introduced", "fixed"):
                    body = publication("bad-range", eco, None, None)
                    body["ranges"][0][bound] = bad
                    s1.reject(
                        http.post(s1.ADVISORY, "feed", body),
                        f"{eco} invalid {bound} grammar",
                    )
    for wrong in ("unknown", "Plain", "plain\n", "", "w" * 65, None, 1, [], {}):
        for endpoint, body, who in (
            (s1.RELEASE, release("versions", VALID["plain"]), "feed"),
            (s1.ADVISORY, publication("bad-ecosystem", None, None, None), "feed"),
            (YANK, release("versions", VALID["plain"]), "feed"),
        ):
            s1.reject(
                http.post(endpoint, who, {**body, "ecosystem": wrong}),
                f"{endpoint} bad ecosystem",
            )
        item = {**installed("versions", VALID["plain"]), "ecosystem": wrong}
        s1.reject(
            http.post(s1.SCAN, "scanner", {"day": 0, "packages": [item]}),
            "nested bad ecosystem",
        )
    for value in ("unknown", "Plain", "plain\n", ""):
        s1.reject(
            http.get(s1.query(s1.EXPOSURES, ecosystem=value), "ops"),
            "invalid exposure ecosystem",
        )
    for path, who, body in (
        (YANK, "feed", release("versions", VALID["crane"], "crane")),
        (FREEZE, "ops", {"deployment_id": "D1", "from": 3, "until": 4, "day": 2}),
    ):
        for field, label, value in s1.shape_cases(body):
            if field == ("ecosystem",) and label == "missing":
                continue
            s1.reject(
                http.post(path, who, s1.replaced(body, field, value)),
                f"{path} {field} {label}",
            )
        s1.reject(http.post(path, who, b'{"invalid"'), f"{path} malformed JSON")
    base = {"deployment_id": "D1", "from": 3, "until": 4, "day": 2}
    for changed in (
        {"day": -1},
        {"from": -1},
        {"until": -1},
        {"from": 1},
        {"until": 2},
        {"deployment_id": "D1\n"},
        {"deployment_id": "x" * 65},
    ):
        s1.reject(
            http.post(FREEZE, "ops", {**base, **changed}), "freeze boundary validation"
        )
    s1.read_summary(http, 0)


def freeze(http, who, deploy, start, end, day, *, key=None):
    body = {"deployment_id": deploy, "from": start, "until": end, "day": day}
    return s1.good(http.post(FREEZE, who, body, key=key), 201, FREEZE, {"freeze": body})


def yank(http, index, version, original, *, package="lib-test", day=0, key=None):
    request = release(package, version, index, day)
    expected = {
        "yank": {
            "ecosystem": index or "plain",
            "package": package,
            "version": original,
            "day": day,
        }
    }
    return s1.good(http.post(YANK, "feed", request, key=key), 200, YANK, expected)


def write_scopes(http):
    http.reset()
    publish(http, "heron", "2.0")
    publish(http, None, "2.0.0")
    publish(http, None, "0.0.0")
    released = release("lib-test", "0!2.0.0", "heron", day=1)
    frozen = {"deployment_id": "D1", "from": 2, "until": 3, "day": 1}
    for who in (None, "unknown"):
        for endpoint, body in ((FREEZE, frozen), (YANK, released)):
            s1.error(http.post(endpoint, who, body), 401, "unauthenticated", endpoint)
    for who in ("scanner", "ops", "team1", "team2"):
        s1.error(http.post(YANK, who, released), 403, "forbidden", "yank role")
    for who in ("feed", "scanner"):
        s1.error(http.post(FREEZE, who, frozen), 403, "forbidden", "freeze role")
    for who, deployment in (("team2", "D1"), ("ops", "unknown")):
        s1.error(
            http.post(FREEZE, who, {**frozen, "deployment_id": deployment}),
            404,
            "not_found",
            "freeze scope",
        )
    for path, who, body in ((YANK, "feed", released), (FREEZE, "team1", frozen)):
        for missing in (s1.MISSING, "", "q" * 201):
            s1.reject(
                http.request("POST", path, who, body, key=missing),
                f"{path} bad key length",
            )
    exact = "n" * 200
    before = yank(http, "heron", "0!2.0.0", "2.0", day=1, key=exact)
    first = freeze(http, "team1", "D1", 2, 3, 1, key=exact)
    error_body = release("lib-test", "9.0", "heron", day=1)
    refusal = http.post(YANK, "feed", error_body, key="missing")
    s1.error(refusal, 409, "unknown_release", "unknown yank")
    publish(http, "heron", "9", day=2)
    duplicate = http.post(YANK, "feed", release("lib-test", "2", "heron", day=2))
    s1.error(duplicate, 409, "already_yanked", "equivalent repeated yank")
    yank(http, None, "0.0.0", "0.0.0", day=2, key="x")
    freeze(http, "ops", "D2", 2, 2, 2, key="x")
    scanner = scan(
        http,
        "D2",
        [
            installed("lib-test", "2.0.0", "heron"),
            installed("lib-test", "2.0.0", "plain"),
        ],
        day=2,
    )
    s1.equal(
        len(scanner["packages"]),
        2,
        "yanked package remains scannable and plain release separate",
    )
    replay = http.post(YANK, "feed", error_body, key="missing")
    s1.equal(
        replay.answer(),
        refusal.answer(),
        "yank refusal replay survives released target and day",
    )
    s1.equal(
        yank(http, "heron", "0!2.0.0", "2.0", day=1, key=exact),
        before,
        "yank replay before stale",
    )
    s1.equal(
        freeze(http, "team1", "D1", 2, 3, 1, key=exact),
        first,
        "freeze replay before stale",
    )
    s1.error(
        http.post(FREEZE, "team1", {**frozen, "until": 4}, key=exact),
        409,
        "idempotency_key_reuse",
        "changed stale freeze key conflict",
    )
    s1.error(
        http.post(YANK, "feed", {**released, "version": "2.0"}, key=exact),
        409,
        "idempotency_key_reuse",
        "different spelling is a different request body",
    )
    s1.error(
        http.post(YANK, "feed", released, key="new"),
        409,
        "stale_time",
        "stale yank precedes domain conflict",
    )
    s1.good(
        http.post(
            s1.ROTATE,
            "ops",
            {"team_id": "T1", "token": s1.caller("rotated-team"), "day": 3},
        ),
        200,
        "rotate team after freezing",
    )
    s1.error(
        http.post(FREEZE, "team1", frozen, key=exact),
        401,
        "unauthenticated",
        "old freeze caller retired",
    )
    s1.equal(
        freeze(http, "rotated-team", "D1", 2, 3, 1, key=exact),
        first,
        "freeze keys follow caller",
    )
    snapshot = s1.good(http.get(s1.EXPORT, None), 200, "stage 2 yank and freeze export")
    http.reset()
    publish(http, "heron", "2.0")
    yank(http, "heron", "2", "2.0")
    freeze(http, "team1", "D1", 2, 3, 1, key=exact)
    s1.good(
        http.request("POST", s1.IMPORT, body=snapshot),
        204,
        "stage 2 yank and freeze import",
    )
    s1.equal(
        freeze(http, "rotated-team", "D1", 2, 3, 1, key=exact),
        first,
        "restored freeze replay",
    )
    s1.equal(
        yank(http, "heron", "0!2.0.0", "2.0", day=1, key=exact),
        before,
        "restored yank replay",
    )
    s1.error(
        http.post(YANK, "feed", {**released, "day": 3}),
        409,
        "already_yanked",
        "restored yank effect",
    )


def stage2_route_errors(http):
    """New routes participate in the same JSON error contract and method boundary."""
    for path, method, who in (
        (YANK, "POST", "feed"),
        (FREEZE, "POST", "ops"),
        ("/dashboard", "GET", None),
        ("/dashboard.css", "GET", None),
        ("/dashboard.js", "GET", None),
    ):
        for attempted in (
            "GET",
            "POST",
            "HEAD",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS",
            "TRACE",
        ):
            if attempted == method:
                continue
            result = http.request(attempted, path, who)
            where = f"unserved {attempted} {path}"
            s1.require(
                400 <= result.status < 500,
                f"{where}: expected 4xx, observed {result.status}",
            )
            if attempted == "HEAD":
                s1.require(
                    "json" in result.content_type.lower(), f"{where}: JSON content type"
                )
            else:
                s1.require(
                    isinstance(result.body, dict), f"{where}: JSON error envelope"
                )
                s1.require(
                    set(result.body) == {"error"},
                    f"{where}: exact outer error envelope",
                )
                inner = result.body["error"]
                s1.require(
                    isinstance(inner, dict) and set(inner) == {"code", "message"},
                    f"{where}: exact error fields",
                )
                s1.require(
                    all(isinstance(member, str) for member in inner.values()),
                    f"{where}: string fields",
                )
    for path, accepted_types in (
        ("/dashboard", ("text/html",)),
        ("/dashboard.css", ("text/css",)),
        ("/dashboard.js", ("text/javascript", "application/javascript")),
    ):
        result = http.get(path, None)
        s1.good(result, 200, "unauthenticated dashboard asset")
        media_type = result.content_type.split(";", 1)[0].strip().lower()
        s1.require(media_type in accepted_types, f"wrong content type for {path}")


def plan(http, day, slots, key=None):
    answer = s1.good(
        http.post(s1.PLAN, "ops", {"day": day, "slots": slots}, key=key), 201, s1.PLAN
    )
    s1.named(answer["plan"], {"day": day, "slots": slots}, "plan envelope")
    return answer["plan"]["upgrades"]


def pair(item):
    return item["deployment_id"], item["ecosystem"], item["package"]


def costs(upgrades):
    """The fixtures require one original spelling per target, even when installed aliases differ."""
    plain = sum(item["ecosystem"] == "plain" for item in upgrades)
    shared = {
        (item["ecosystem"], item["package"], item["version"])
        for item in upgrades
        if item["ecosystem"] != "plain"
    }
    return plain + len(shared)


def check_plan(upgrades, slots, available, closers):
    """Check an explicitly enumerated independent set of newer unyanked targets and closures."""
    s1.require(isinstance(upgrades, list), "upgrades must be a list")
    used = set()
    for upgrade in upgrades:
        key = pair(upgrade)
        s1.require(key not in used, f"duplicate upgrade for {key}")
        used.add(key)
        s1.require(
            upgrade["version"] in available.get(key, ()),
            f"ineligible upgrade for {key}",
        )
    cost = costs(upgrades)
    s1.require(cost <= slots, f"grouped plan used {cost} slots of {slots}")
    if cost < slots:
        s1.require(
            not (set(closers) - used),
            "underfilled grouped plan left an available exposure closure",
        )


def grouped_baseline(http, *, check_baseline=False):
    fleet = s1.reset_body(deployments=5)
    fleet["deployments"][0]["criticality"] = 5
    fleet["deployments"][1]["criticality"] = 4
    http.reset(fleet)
    for ecosystem, versions in (
        ("heron", ("1.0", "2", "2.5", "3.0.0", "4")),
        ("crane", ("1", "2")),
        ("plain", ("1.0.0", "2.0.0")),
    ):
        for version in versions:
            publish(http, ecosystem, version)
    yank(http, "heron", "0!4.0", "4")
    disclose(http, publication("A-high", "heron", "2.0", "3"))
    disclose(http, publication("B-low", "heron", None, "2", severity=80))
    disclose(http, publication("C-crane", "crane", None, "2", severity=70))
    disclose(http, publication("D-plain", "plain", None, "2.0.0", severity=50))
    scan(http, "D1", [installed("lib-test", "2.5.0", "heron")])
    scan(http, "D2", [installed("lib-test", "0!1", "heron")])
    scan(http, "D3", [installed("lib-test", "1", "heron")])
    scan(
        http,
        "D4",
        [installed("lib-test", "1", "crane"), installed("lib-test", "1.0.0", "plain")],
    )
    scan(http, "D5", [installed("lib-test", "1.0.0", "plain")])
    freeze(http, "team1", "D3", 0, 1, 0)
    freeze(http, "ops", "D3", 1, 2, 0)
    compare = {
        ("D1", "heron", "lib-test"): ("3.0.0",),
        ("D2", "heron", "lib-test"): ("2", "2.5", "3.0.0"),
        ("D4", "crane", "lib-test"): ("2",),
        ("D4", "plain", "lib-test"): ("2.0.0",),
        ("D5", "plain", "lib-test"): ("2.0.0",),
    }
    frozen_rows = exposures(http)
    for day, slots in ((0, 1), (1, 2), (2, 20), (3, 20)):
        available = dict(compare)
        if day == 3:
            available[("D3", "heron", "lib-test")] = compare[
                ("D2", "heron", "lib-test")
            ]
        answer = plan(http, day, slots)
        check_plan(answer, slots, available, available)
        if check_baseline and day in (0, 1):
            expected = [
                {"deployment_id": "D1", **installed("lib-test", "3.0.0", "heron")},
                {
                    "deployment_id": "D2",
                    **installed("lib-test", "3.0.0" if day == 0 else "2", "heron"),
                },
            ]
            s1.named(
                answer, expected, "stage 2 baseline keeps walking at full group cost"
            )
        latest = exposures(http)
        s1.named(latest, frozen_rows, "no plan changes what a deployment runs")


def raw(http, method, path, who, body=s1.MISSING, *, key=None, with_timing=False):
    """Return exact response bytes without printing stored bodies or auth values."""
    headers = {}
    if who is not None:
        headers["Authorization"] = f"Bearer {s1.caller(who)}"
    if key is not None:
        headers["Idempotency-Key"] = key
    data = None
    if body is not s1.MISSING:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, separators=(",", ":")).encode()
    limit = 5 if path in (s1.IMPORT, s1.RESET) else 0.5
    start = monotonic()
    connection = HTTPConnection(http.hostname, http.port, timeout=limit)
    try:
        connection.request(method, path, data, headers)
        reply = connection.getresponse()
        status, payload = reply.status, reply.read()
    finally:
        connection.close()
    elapsed = monotonic() - start
    s1.require(elapsed <= limit, f"{path} raw response took {elapsed:.3f}s")
    return (status, payload, elapsed) if with_timing else (status, payload)


def migrate(stage1, stage2):
    stage1.reset()
    successes, refused = [], []
    for index, (endpoint, who, body, expected) in enumerate(s1.write_examples(1)):
        key = f"legacy-success-{index}"
        before = raw(stage1, "POST", endpoint, who, body, key=key)
        s1.equal(before[0], expected, f"legacy {endpoint} accepted")
        successes.append((endpoint, who, body, key, before))
    for index, (endpoint, who, body, expected) in enumerate(
        (
            (s1.RELEASE, "feed", s1.release(day=1), 409),
            (s1.ADVISORY, "feed", s1.advisory(day=1), 409),
            (s1.FLAG, "feed", {"day": 1}, 409),
            (
                s1.SCAN,
                "scanner",
                {"day": 1, "packages": [s1.installed("later", "1.0.0")]},
                409,
            ),
            (s1.CHANGE, "ops", {"day": 0, "criticality": 1}, 409),
            (
                s1.ROTATE,
                "ops",
                {"day": 1, "role": "feed", "token": s1.caller("feed")},
                409,
            ),
            (s1.PLAN, "ops", {"day": 1, "slots": 2}, 409),
        )
    ):
        key = f"legacy-refused-{index}"
        before = raw(stage1, "POST", endpoint, who, body, key=key)
        s1.equal(before[0], expected, f"legacy {endpoint} refused")
        refused.append((endpoint, who, body, key, before))
    publish_later = s1.release("later", "1.0.0", 2)
    s1.good(stage1.post(s1.RELEASE, "feed", publish_later), 201, "resolve old refusal")
    s1.good(
        stage1.post(
            s1.ROTATE,
            "ops",
            {"role": "feed", "token": s1.caller("after-feed"), "day": 2},
        ),
        200,
        "legacy feed rotation",
    )
    snapshot = s1.good(stage1.get(s1.EXPORT, None), 200, "legacy export")
    stage2.reset()
    before = s1.good(stage2.get(s1.SUMMARY, "ops"), 200, "receiver before import")
    s1.equal(before["day"], 0, "new receiver day")
    s1.good(
        stage2.request("POST", s1.IMPORT, body=snapshot), 204, "import from Stage 1"
    )
    for path, who, body, key, received in (*successes, *refused):
        if who == "feed":
            who = "after-feed"
        result = raw(stage2, "POST", path, who, body, key=key)
        s1.require(
            result == received, f"legacy replay of {path} changed status or raw body"
        )
    s1.error(
        stage2.post(s1.RELEASE, "feed", s1.release(day=2)),
        401,
        "unauthenticated",
        "retired legacy bearer",
    )
    s1.read_summary(stage2, 2, 1, 0, 1, 2700)
    active = s1.good(
        stage2.get(s1.DEPLOYMENT, "t1"), 200, "legacy deployment in new schema"
    )
    s1.named(
        active["deployment"]["packages"],
        [installed("lib-test", "1.9.0", "plain")],
        "migrated scan identity",
    )
    s1.named(
        exposures(stage2),
        [{"ecosystem": "plain", "advisory_id": "A1", "opened_day": 1}],
        "migrated exposure",
    )
    advice = s1.good(stage2.get("/advisories/A1", "ops"), 200, "migrated advisory")
    s1.equal(advice["advisory"]["ecosystem"], "plain", "migrated advisory identity")
    body = release("lib-test", "1.9", "heron", 2)
    s1.good(
        stage2.post(s1.RELEASE, "after-feed", body),
        201,
        "new same-name package after migration",
    )
    illegal = stage2.post(s1.PLAN, "ops", {"day": 1, "slots": 1})
    s1.error(illegal, 409, "stale_time", "stale time survives migration")
    s1.reject(
        stage2.request("POST", s1.IMPORT, body={"unknown": True}),
        "invalid post-migration import",
    )
    s1.read_summary(stage2, 2, 1, 0, 1, 2700)


def raw_plan_race(http, body, key):
    start = Barrier(50)

    def send(_index):
        start.wait(timeout=5)
        return raw(http, "POST", s1.PLAN, "ops", body, key=key, with_timing=True)

    with ThreadPoolExecutor(max_workers=50) as workers:
        results = list(workers.map(send, range(50)))
    expected = results[0][:2]
    s1.equal(expected[0], 201, "50-way identical plan status")
    for result in results:
        s1.require(
            result[:2] == expected,
            "identical plan did not replay original response bytes",
        )
    return expected, max(response[2] for response in results)


def exact_grouped_plan(http):
    body = {"day": 176, "slots": 1000}
    original, elapsed = raw_plan_race(http, body, "exact-grouped-max")
    first = json.loads(original[1])
    upgrades = first["plan"]["upgrades"]
    s1.equal(
        len(upgrades),
        9000,
        "joint maximum plan expands all covered deployment/package pairs",
    )
    s1.equal(
        len({pair(upgrade) for upgrade in upgrades}),
        9000,
        "joint maximum contains no duplicate pair",
    )
    s1.equal(costs(upgrades), 30, "joint maximum plan pays one slot per shared target")
    print(
        f"PASS 180,000 exposures and 9,000 grouped upgrades; 50-way peak {elapsed:.3f}s",
        flush=True,
    )
    return body, original


def max_grouped_concurrency(http, *, restart=None, baseline=None):
    http.reset(s1.reset_body(deployments=300, teams=20))
    active_count = 30
    catalogue = {}
    for index in range(100):
        choices = ("crane", "heron", "wren") if index < active_count else ECOSYSTEMS
        eco = choices[index % len(choices)]
        package = f"p{index:03d}"
        versions = [
            f"1.0.{offset}" if eco in ("wren", "plain") else f"1.{offset}"
            for offset in range(30)
        ]
        catalogue[(eco, package)] = versions
        for version in versions:
            publish(http, eco, version, package)
    selected = list(catalogue)[:active_count]
    current = [
        installed(package, catalogue[(eco, package)][0], eco)
        for eco, package in selected
    ]
    for index in range(1, 301):
        scan(http, f"D{index}", current)
    for index in range(600):
        eco, package = selected[index % active_count]
        disclose(
            http,
            publication(
                f"A{index:03d}",
                eco,
                None,
                catalogue[(eco, package)][-1],
                package=package,
            ),
        )
    s1.read_summary(http, 0, 180_000, risk=48_600_000)
    for eco in ECOSYSTEMS:
        s1.equal(
            len(exposures(http, ecosystem=eco, limit=500)),
            0 if eco == "plain" else 500,
            "full page in selected ecosystem",
        )
    if baseline is not None:
        state = s1.good(
            http.get(s1.EXPORT, None), 200, "joint maximum baseline fixture export"
        )
        baseline(state)
    max_body, max_response = exact_grouped_plan(http)
    if restart is not None:
        restart()
        s1.require(
            raw(http, "POST", s1.PLAN, "ops", max_body, key="exact-grouped-max")
            == max_response,
            "joint-maximum replay changes bytes after hard restart",
        )
        print("PASS joint-maximum byte-exact replay after hard restart", flush=True)

    unavailable = selected[0]
    eco, package = unavailable
    last = catalogue[unavailable][-1]
    yank(http, eco, last, last, package=package, day=177)
    freeze(http, "ops", "D1", 177, 179, 177)
    body = {"day": 177, "slots": 1000}
    original, elapsed = raw_plan_race(http, body, "shared-capacity")
    first = json.loads(original[1])
    print(
        f"PASS frozen and yanked grouped duplicate burst; peak {elapsed:.3f}s",
        flush=True,
    )
    upgrades = first["plan"]["upgrades"]
    available = {}
    closers = set()
    for index in range(2, 301):
        for eco, package in selected:
            identity = (f"D{index}", eco, package)
            targets = catalogue[(eco, package)][1:]
            available[identity] = (
                targets[:-1] if (eco, package) == unavailable else targets
            )
            if (eco, package) != unavailable:
                closers.add(identity)
    check_plan(upgrades, 1000, available, closers)
    s1.error(
        http.post(s1.PLAN, "ops", body),
        409,
        "already_planned",
        "capacity one plan effect",
    )

    body = {"day": 178, "slots": 0}
    variants = [
        (dict(body, slots=index % 2), "competing-capacity") for index in range(50)
    ]
    results = s1.race(http, variants)
    success = [
        (case["slots"], result.answer())
        for (case, _), result in zip(variants, results)
        if result.status == 201
    ]
    s1.equal(len(success), 25, "one variant accepted in grouped 50-way conflict")
    winner, accepted = success[0]
    for (case, _), result in zip(variants, results):
        if case["slots"] == winner:
            s1.require(
                result.answer() == accepted,
                "accepted grouped variant changed on replay",
            )
        else:
            s1.error(
                result,
                409,
                "idempotency_key_reuse",
                "rejected grouped variant conflict",
            )
    results = s1.race(
        http, [(dict(body, day=179), f"distinct-{index}") for index in range(50)]
    )
    s1.equal(
        sum(result.status == 201 for result in results),
        1,
        "one distinct-key plan effect",
    )
    for result in results:
        if result.status != 201:
            s1.error(result, 409, "already_planned", "distinct-key cap conflict")
    s1.read_summary(http, 179, 180_000, overdue=180_000, risk=243_000_000)
    state = s1.good(http.get(s1.EXPORT, None), 200, "full mixed-state export")
    s1.good(http.request("POST", s1.IMPORT, body=state), 204, "full mixed-state import")
    s1.read_summary(http, 179, 180_000, overdue=180_000, risk=243_000_000)
    s1.require(
        raw(http, "POST", s1.PLAN, "ops", max_body, key="exact-grouped-max")
        == max_response,
        "joint-maximum replay changes bytes after native import",
    )


GROUPS = (
    ecosystem_identity,
    version_order,
    stage2_validation,
    write_scopes,
    grouped_baseline,
    stage2_route_errors,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--legacy-url")
    parser.add_argument("--group", choices=[group.__name__ for group in GROUPS])
    args = parser.parse_args()
    service = s1.Http(args.url)
    if args.legacy_url:
        migrate(s1.Http(args.legacy_url), service)
        print("PASS Stage 1 byte-exact migration")
    if args.baseline:
        grouped_baseline(service, check_baseline=True)
        print("PASS Stage 2 literal baseline")
        return 0
    selected = [
        group for group in GROUPS if args.group is None or group.__name__ == args.group
    ]
    return int(bool(s1.run_groups(service, selected)))


if __name__ == "__main__":
    sys.exit(main())
