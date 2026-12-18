"""Independent Stage 4 HTTP probes, derived from the four specifications."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "s3"))
from cases import release, requirement, s1, s2  # noqa: E402


AMEND = "/advisories/H/amendments"
WITHDRAW = "/advisories/H/withdrawal"
FLAG = "/advisories/H/exploited"
ACCEPT = "/acceptances"
OLD = s2.installed("lib", "1.0.0+installed", "wren")
MIDDLE = s2.installed("lib", "1.1.0", "wren")
FIXED = s2.installed("lib", "2.0.0", "wren")
APP = s2.installed("app", "1.0.0", "wren")
RANGE = {"introduced": None, "fixed": "2.0.0"}
NO_COVERAGE = {"introduced": "2.0.0", "fixed": None}


def seed(http):
    http.reset()
    for item in (OLD, MIDDLE, FIXED):
        release(http, "wren", "lib", item["version"])
    release(http, "wren", "app", "1.0.0", [requirement("lib")])
    return s2.publication("H", "wren", None, "2.0.0", package="lib", severity=55, day=1)


def advisory_record(publication, **changes):
    record = {key: value for key, value in publication.items() if key != "day"}
    return {
        "advisory": {
            **record,
            "published_day": publication["day"],
            "exploited_day": None,
            "amended_day": None,
            "withdrawn_day": None,
            **changes,
        }
    }


def advisory_mutations(http):
    publication = seed(http)
    original = s2.disclose(http, publication)
    s1.equal(original, advisory_record(publication), "publication revision fields")
    original = s1.good(http.get("/advisories/H", "ops"), 200, "advisory read")
    s1.equal(original, advisory_record(publication), "advisory read revision fields")
    s2.scan(http, "D1", [OLD], 2)
    for who, status, code in (
        (None, 401, "unauthenticated"),
        ("ops", 403, "forbidden"),
    ):
        for path in (AMEND, WITHDRAW, FLAG):
            s1.error(http.request("POST", path, who, b"{invalid"), status, code, path)
    for path in (AMEND, WITHDRAW, FLAG):
        unknown = path.replace("/H/", "/missing/")
        s1.error(
            http.request("POST", unknown, "feed", b"{invalid"),
            404,
            "not_found",
            unknown,
        )
        s1.reject(
            http.request(
                "POST",
                path,
                "feed",
                {"day": 3, "severity": 90} if path == AMEND else {"day": 3},
            ),
            f"missing key at {path}",
        )
    for body in (
        {},
        {"day": 3},
        {"severity": 90},
        {"day": True, "severity": 90},
        {"day": 3, "severity": True},
        {"day": 3, "severity": -1},
        {"day": 3, "severity": 101},
        {"day": 3, "severity": 89.5},
        {"day": 3, "severity": 90, "ecosystem": "wren"},
        {"day": 3, "ranges": []},
        {"day": 3, "ranges": [RANGE] * 11},
        {"day": 3, "ranges": [{"fixed": "2.0.0"}]},
        {"day": 3, "ranges": [{**RANGE, "day": 3}]},
        {"day": 3, "ranges": [{**RANGE, "fixed": "2.0.0\n"}]},
        {"day": 3, "ranges": [{"introduced": "2.0.0+meta", "fixed": "2.0.0"}]},
    ):
        s1.reject(http.post(AMEND, "feed", body), "invalid amendment")
    for body in ({}, {"day": True}, {"day": 3, "withdrawn_day": 3}):
        s1.reject(http.post(WITHDRAW, "feed", body), "invalid withdrawal")
    for since in (-1, True, 3.5, "2", None, 4):
        s1.reject(http.post(FLAG, "feed", {"day": 3, "since": since}), "invalid since")
    premature = {"day": 3, "since": 0}
    refusal = http.post(FLAG, "feed", premature, key="early-effective")
    s1.error(refusal, 409, "before_publication", "since zero before publication")
    body = {"day": 3, "severity": 90}
    first = s2.raw(http, "POST", AMEND, "feed", body, key="revise-exact")
    s1.equal(first[0], 200, "severity-only amendment")
    s1.equal(
        s1.good(http.get("/advisories/H", "ops"), 200, "amended record"),
        advisory_record(publication, severity=90, amended_day=3),
        "severity-only amendment retains ranges",
    )
    s1.named(
        s2.exposures(http, as_of=2), [{"opened_day": 2, "fix_by": 92}], "earlier due"
    )
    s1.named(s2.exposures(http), [{"opened_day": 2, "fix_by": 9}], "amended due")
    narrow = {"day": 4, "ranges": [NO_COVERAGE]}
    s1.good(http.post(AMEND, "feed", narrow), 200, "range-only amendment")
    s1.equal(s2.exposures(http), [], "range-only amendment ends exposure")
    wide = {"day": 4, "ranges": [RANGE], "severity": 70}
    s1.equal(
        s1.good(http.post(AMEND, "feed", wide), 200, "combined amendment"),
        advisory_record(publication, severity=70, amended_day=4),
        "combined amendment",
    )
    s1.named(
        s2.exposures(http, as_of=4),
        [{"opened_day": 4, "fix_by": 34}],
        "same-day reopen",
    )
    s1.equal(
        s1.good(
            http.post(FLAG, "feed", {"day": 5, "since": 1}),
            200,
            "inclusive publication",
        ),
        advisory_record(publication, severity=70, amended_day=4, exploited_day=1),
        "effective flag day",
    )
    s1.equal(
        http.post(FLAG, "feed", premature, key="early-effective").answer(),
        refusal.answer(),
        "refused flag replay before stale/already exploited",
    )
    withdrawn = {"day": 6}
    first_withdrawal = s2.raw(
        http, "POST", WITHDRAW, "feed", withdrawn, key="withdraw-exact"
    )
    s1.equal(first_withdrawal[0], 200, "withdrawal")
    s1.equal(
        s1.good(http.get("/advisories/H", "ops"), 200, "withdrawn record"),
        advisory_record(
            publication, severity=70, amended_day=4, exploited_day=1, withdrawn_day=6
        ),
        "withdrawn advisory fields",
    )
    s1.equal(s2.exposures(http), [], "withdrawal removes current exposure")
    s1.named(
        s2.exposures(http, as_of=5),
        [{"exploited": True}],
        "withdrawal leaves past exposure",
    )
    for path, request in (
        (AMEND, {"day": 7, "severity": 90}),
        (WITHDRAW, {"day": 7}),
        (FLAG, {"day": 7}),
    ):
        s1.error(
            http.post(path, "feed", request),
            409,
            "withdrawn",
            f"withdrawn conflicts at {path}",
        )
    s1.require(
        s2.raw(http, "POST", AMEND, "feed", body, key="revise-exact") == first,
        "pre-withdrawal amendment replay changed",
    )
    s1.require(
        s2.raw(http, "POST", WITHDRAW, "feed", withdrawn, key="withdraw-exact")
        == first_withdrawal,
        "withdrawal replay changed",
    )
    s1.error(
        http.post(WITHDRAW, "feed", {"day": 7}, key="revise-exact"),
        409,
        "idempotency_key_reuse",
        "same feed key across revision routes",
    )
    s2.disclose(
        http, s2.publication("zero", "wren", None, "2.0.0", package="lib", day=6)
    )
    s1.good(
        http.post("/advisories/zero/exploited", "feed", {"day": 7}),
        200,
        "omitted since",
        {"advisory": {"exploited_day": 7}},
    )
    http.reset()
    s2.disclose(http, s2.publication("zero", "wren", None, "2.0.0", day=0))
    s1.good(
        http.post("/advisories/zero/exploited", "feed", {"day": 0, "since": 0}),
        200,
        "since zero equals both request and publication",
        {"advisory": {"exploited_day": 0}},
    )


@dataclass(frozen=True)
class Event:
    day: int
    kind: str
    value: object = None


def projection(events, day, known=None):
    """Replay a scratch timeline from zero. Index in events is acceptance order."""
    eligible = []
    for event in events:
        if known is not None and event.day > known:
            break
        eligible.append(event)
    inventory = {"D1": [], "D2": []}
    opened = {"D1": None, "D2": None}
    criticality = {"D1": 3, "D2": 3}
    acceptances = []
    severity = None
    exposed_versions = set()
    exploited = any(event.kind == "flag" and event.value <= day for event in eligible)
    for event in sorted(eligible, key=lambda event: event.day):
        if event.day > day:
            break
        if event.kind == "publish":
            severity = event.value
            exposed_versions = {OLD["version"], MIDDLE["version"]}
        elif event.kind == "severity":
            severity = event.value
        elif event.kind == "withdraw":
            exposed_versions = set()
        elif event.kind == "scan":
            deployment, packages = event.value
            inventory[deployment] = packages
        elif event.kind == "accept":
            deployment, until = event.value
            acceptances.append((deployment, until))
        elif event.kind == "criticality":
            deployment, value = event.value
            criticality[deployment] = value
        for deployment, packages in inventory.items():
            holds = any(
                item["package"] == "lib" and item["version"] in exposed_versions
                for item in packages
            )
            if not holds:
                opened[deployment] = None
            elif opened[deployment] is None:
                opened[deployment] = event.day
    rows = []
    risk = 0
    for deployment, opening in opened.items():
        if opening is None:
            continue
        until = max(
            (end for owner, end in acceptances if owner == deployment and end >= day),
            default=None,
        )
        offset = next(
            delta
            for lower, delta in ((90, 7), (70, 30), (40, 90), (0, 180))
            if severity >= lower
        )
        due = opening + offset
        overdue = until is None and day > due
        if until is None:
            risk += (
                criticality[deployment]
                * severity
                * (10 if exploited else 1)
                * (5 if overdue else 1)
            )
        installed = inventory[deployment]
        rows.append(
            {
                "deployment_id": deployment,
                "advisory_id": "H",
                "ecosystem": "wren",
                "package": "lib",
                "version": next(
                    item["version"] for item in installed if item["package"] == "lib"
                ),
                "via": ["app"] if APP in installed else ["lib"],
                "opened_day": opening,
                "fix_by": due,
                "exploited": exploited,
                "overdue": overdue,
                "accepted_until": until,
            }
        )
    return rows, {
        "day": day,
        "open_exposures": len(rows),
        "overdue": sum(r["overdue"] for r in rows),
        "exploited_open": sum(r["exploited"] for r in rows),
        "risk": risk,
    }


def compare_view(http, events, day, known=None, *, current=False):
    query = {} if current else {"as_of": day}
    if known is not None:
        query["known"] = known
    rows, summary = projection(events, day, known)
    for endpoint, expected in (
        (s1.EXPOSURES, {"exposures": rows, "has_more": False}),
        (s1.SUMMARY, summary),
    ):
        path = s1.query(endpoint, **query) if query else endpoint
        s1.equal(s1.good(http.get(path, "ops"), 200, path), expected, path)


def acceptance(http, deploy, until, day, *, who="ops", key=None):
    body = {"deployment_id": deploy, "advisory_id": "H", "day": day, "until": until}
    expected = {
        "acceptance": {
            "deployment_id": deploy,
            "advisory_id": "H",
            "from": day,
            "until": until,
        }
    }
    s1.equal(
        s1.good(http.post(ACCEPT, who, body, key=key), 201, "accept risk"),
        expected,
        "acceptance shape",
    )
    return body


def temporal_fixture(http):
    publication = seed(http)
    s2.disclose(http, publication)
    events = [Event(1, "publish", 55)]

    def scanned(day, deployment, packages):
        result = s2.scan(http, deployment, packages, day)
        events.append(Event(day, "scan", (deployment, packages)))
        return result

    scanned(2, "D1", [APP, OLD])
    scanned(2, "D2", [OLD])
    duplicate = s2.release("lib", OLD["version"], "wren", 100)
    s1.error(
        http.post(s1.RELEASE, "feed", duplicate, key="future-refusal"),
        409,
        "already_released",
        "future refusal before cutoff",
    )
    s2.plan(http, 5, 0)
    events.append(Event(5, "plan"))
    scanned(5, "D1", [MIDDLE])
    s1.good(
        http.post(AMEND, "feed", {"day": 6, "severity": 90}), 200, "amend on day six"
    )
    events.append(Event(6, "severity", 90))
    scanned(8, "D1", [FIXED])
    scanned(9, "D1", [APP, OLD])
    body = acceptance(http, "D1", 23, 12, who="team1", key="team-accept")
    events.append(Event(12, "accept", ("D1", 23)))
    s1.good(http.post(FLAG, "feed", {"day": 13, "since": 3}), 200, "late observed flag")
    events.append(Event(13, "flag", 3))
    acceptance(http, "D2", 20, 14, who="team2")
    events.append(Event(14, "accept", ("D2", 20)))
    acceptance(http, "D1", 16, 15)
    events.append(Event(15, "accept", ("D1", 16)))
    acceptance(http, "D1", 24, 15)
    events.append(Event(15, "accept", ("D1", 24)))
    s1.good(
        http.post(s1.CHANGE, "ops", {"day": 17, "criticality": 5}),
        200,
        "criticality changes only on its date",
    )
    events.append(Event(17, "criticality", ("D1", 5)))
    s2.plan(http, 18, 0)
    events.append(Event(18, "plan"))
    compare_view(http, events, 4, known=4)
    s1.error(
        http.post(s1.SCAN, "scanner", {"day": 3, "packages": []}),
        409,
        "stale_time",
        "day fifteen is outside late scan bound",
    )
    for packages in ([], [MIDDLE]):
        result = scanned(4, "D1", packages)
        s1.named(
            result,
            {"last_scan_day": 9, "packages": [APP, OLD]},
            "late scan does not replace the most recent scan",
        )
    s1.error(
        http.post(AMEND, "feed", {"day": 17, "severity": 80}),
        409,
        "stale_time",
        "amendments retain stale rule",
    )
    compare_view(http, events, 18, current=True)
    s1.good(
        http.post(
            s1.ROTATE,
            "ops",
            {"day": 18, "team_id": "T1", "token": s1.caller("team-new")},
        ),
        200,
        "rotate acceptance caller",
    )
    events.append(Event(18, "rotation"))
    s1.error(
        http.post(ACCEPT, "team1", body, key="team-accept"),
        401,
        "unauthenticated",
        "old team token invalid before replay",
    )
    s1.good(
        http.post(ACCEPT, "team-new", body, key="team-accept"),
        201,
        "accepted risk replay after rotation and stale day",
    )
    s2.plan(http, 25, 0)
    events.append(Event(25, "plan"))
    s1.good(
        http.post(WITHDRAW, "feed", {"day": 26}), 200, "end all exposure at withdrawal"
    )
    events.append(Event(26, "withdraw"))
    return events


def temporal_reads(http, events):
    for day in range(27):
        compare_view(http, events, day)
    for day, known in (
        (2, 2),
        (4, 4),
        (4, 5),
        (4, 12),
        (4, 13),
        (4, 17),
        (4, 18),
        (4, 25),
        (8, 18),
        (9, 12),
        (12, 12),
        (18, 18),
        (18, 26),
        (25, 26),
        (26, 26),
    ):
        compare_view(http, events, day, known)
    for day, last_scan, packages in (
        (3, 2, [APP, OLD]),
        (4, 4, [MIDDLE]),
        (7, 5, [MIDDLE]),
        (8, 8, [FIXED]),
        (25, 9, [APP, OLD]),
    ):
        s1.good(
            http.get(s1.query(s1.DEPLOYMENT, as_of=day), "team-new"),
            200,
            "revised historical deployment",
            {"deployment": {"last_scan_day": last_scan, "packages": packages}},
        )
    params = {"as_of": 4, "known": 18, "limit": 1, "ecosystem": "wren"}
    rows, _ = projection(events, 4, 18)
    for extras, who, expected in (
        ({}, "ops", rows[:1]),
        ({"after": "D1/H"}, "ops", rows[1:]),
        ({}, "team2", rows[1:]),
    ):
        s1.equal(
            s2.exposures(http, who, **params, **extras),
            expected,
            "known scope and cursor",
        )
    for endpoint in (s1.EXPOSURES, s1.SUMMARY):
        for invalid in (
            {"known": 2},
            {"as_of": 2, "known": 1},
            {"as_of": 2, "known": 27},
            {"as_of": 2, "known": "2.0"},
            {"as_of": 2, "known": "2\n"},
            {"as_of": 27, "known": 2},
        ):
            s1.reject(
                http.get(s1.query(endpoint, **invalid), "ops"), "invalid known or as_of"
            )
        s1.reject(
            http.get(f"{endpoint}?as_of=2&known=2&known=3", "ops"), "duplicate known"
        )
        for invalid_as_of, invalid_known in (("-1", "-2"), ("30", "3.1")):
            expected = http.get(s1.query(endpoint, as_of=invalid_as_of), "ops").answer()
            actual = http.get(
                s1.query(endpoint, as_of=invalid_as_of, known=invalid_known), "ops"
            ).answer()
            s1.equal(actual, expected, "as_of validation precedes known")
    compare_view(http, events, 26, current=True)


def revised_history(http):
    events = temporal_fixture(http)
    temporal_reads(http, events)


def methods(http):
    s2.disclose(http, seed(http))
    for path, who in ((AMEND, "feed"), (WITHDRAW, "feed"), (ACCEPT, "ops")):
        for method in ("GET", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE"):
            reply = http.request(method, path, who)
            where = f"unserved {method} {path}"
            s1.require(400 <= reply.status < 500, f"{where} returned {reply.status}")
            if method == "HEAD":
                s1.require(
                    "json" in reply.content_type.lower(), f"{where} requires JSON type"
                )
            else:
                s1.require(isinstance(reply.body, dict), f"{where} requires JSON error")
                s1.require(
                    isinstance(reply.body.get("error"), dict),
                    f"{where} requires error envelope",
                )
                s1.error(reply, reply.status, reply.body["error"].get("code"), where)
                s1.require(
                    isinstance(reply.body["error"]["code"], str),
                    f"{where} requires a text code",
                )


def accepted_plans(http):
    publication = seed(http)
    s2.disclose(http, publication)
    s2.scan(http, "D1", [OLD], 2)
    body = {"deployment_id": "D1", "advisory_id": "H", "day": 3, "until": 12}
    for who, status, code in (
        (None, 401, "unauthenticated"),
        ("feed", 403, "forbidden"),
        ("scanner", 403, "forbidden"),
    ):
        s1.error(http.post(ACCEPT, who, body), status, code, "acceptance role")
    for wrong in (
        {},
        {**body, "day": True},
        {**body, "until": 2},
        {**body, "until": False},
        {**body, "until": "12"},
        {**body, "from": 3},
        {**body, "advisory_id": "H\n"},
        {**body, "advisory_id": ""},
        {**body, "advisory_id": "X" * 65},
        {**body, "deployment_id": "D1\n"},
        {**body, "deployment_id": 1},
    ):
        s1.reject(http.post(ACCEPT, "ops", wrong), "invalid acceptance shape")
    s1.reject(http.request("POST", ACCEPT, "ops", body), "acceptance requires key")
    for who, deployment in (("team2", "D1"), ("team1", "D2"), ("ops", "missing")):
        s1.error(
            http.post(ACCEPT, who, {**body, "deployment_id": deployment}),
            404,
            "not_found",
            "acceptance deployment scope",
        )
    for wrong in ({**body, "advisory_id": "unknown"}, {**body, "deployment_id": "D2"}):
        s1.error(
            http.post(ACCEPT, "ops", wrong),
            409,
            "not_exposed",
            "acceptance requires an open exposure",
        )
    refused_body = {**body, "deployment_id": "D2"}
    refused = s2.raw(http, "POST", ACCEPT, "ops", refused_body, key="closed-pair")
    s1.equal(refused[0], 409, "original refused acceptance")
    accepted = s2.raw(http, "POST", ACCEPT, "team1", body, key="shared-key")
    s1.equal(accepted[0], 201, "original own-team acceptance")
    s1.equal(
        json.loads(accepted[1]),
        {
            "acceptance": {
                "deployment_id": "D1",
                "advisory_id": "H",
                "from": 3,
                "until": 12,
            }
        },
        "own-team acceptance response",
    )
    acceptance(http, "D1", 11, 3, key="shared-key")
    s1.equal(s2.plan(http, 3, 10), [], "accepted-only deployment needs no change")
    s1.read_summary(http, 3, 1, risk=0)
    s2.scan(http, "D2", [OLD], 4)
    s1.require(
        s2.raw(http, "POST", ACCEPT, "ops", refused_body, key="closed-pair") == refused,
        "acceptance refusal changed after the pair opened",
    )
    s1.require(
        s2.raw(http, "POST", ACCEPT, "team1", body, key="shared-key") == accepted,
        "acceptance success did not replay its original bytes",
    )
    s1.error(
        http.post(ACCEPT, "team1", {**body, "until": 10}, key="shared-key"),
        409,
        "idempotency_key_reuse",
        "acceptance key conflict precedes stale date",
    )
    expected = {"deployment_id": "D2", **FIXED}
    for day in (5, 6):
        actual = s2.plan(http, day, 1)
        s1.require(
            expected in actual, f"day {day}: pending uncovered exposure needs repair"
        )
        s1.require(
            all(upgrade["version"] == FIXED["version"] for upgrade in actual),
            "target must close exposure",
        )
        s1.named(
            s2.exposures(http),
            [
                {"deployment_id": "D1", "version": OLD["version"]},
                {"deployment_id": "D2", "version": OLD["version"]},
            ],
            "a plan leaves running versions unchanged",
        )
    s2.scan(http, "D2", [FIXED], 6)
    s1.error(
        http.post(ACCEPT, "ops", {**body, "deployment_id": "D2", "day": 6}),
        409,
        "not_exposed",
        "fixed deployment has no exposure",
    )
    s2.scan(http, "D1", [FIXED], 9)
    s2.scan(http, "D1", [OLD], 10)
    s1.named(
        s2.exposures(http),
        [{"opened_day": 10, "accepted_until": 12}],
        "acceptance covers reopened pair",
    )
    s1.equal(s2.plan(http, 12, 1), [], "acceptance covers end day")
    s1.equal(
        s2.plan(http, 13, 1),
        [{"deployment_id": "D1", **FIXED}],
        "expired acceptance restores plan priority",
    )
    s1.read_summary(http, 13, 1, risk=165)


GROUPS = (advisory_mutations, revised_history, methods)
