"""Native recovery and direct import of a frozen Stage 3 service."""

from probes import (
    ACCEPT,
    AMEND,
    OLD,
    WITHDRAW,
    compare_view,
    s1,
    s2,
    seed,
    temporal_fixture,
    temporal_reads,
)


def snapshot(http):
    return s1.good(http.get(s1.EXPORT, None), 200, "snapshot export")


def restore(http, archive):
    http.reset()
    s1.good(http.request("POST", s1.IMPORT, body=archive), 204, "snapshot import")


def replay(http, requests):
    for path, who, body, key, first in requests:
        current = s2.raw(http, "POST", path, who, body, key=key)
        s1.require(current == first, f"{path} replay changed status or body bytes")


def native(http, restart):
    events = temporal_fixture(http)
    archived_replies = []
    for path, who, body, key, wanted_status in (
        (
            ACCEPT,
            "team-new",
            {"deployment_id": "D1", "advisory_id": "H", "day": 12, "until": 23},
            "team-accept",
            201,
        ),
        (
            s1.RELEASE,
            "feed",
            s2.release("lib", OLD["version"], "wren", 100),
            "future-refusal",
            409,
        ),
        (
            ACCEPT,
            "team2",
            {"deployment_id": "D2", "advisory_id": "H", "day": 27, "until": 27},
            "absent-exposure",
            409,
        ),
        (AMEND, "feed", {"day": 27, "severity": 95}, "withdrawn-amendment", 409),
    ):
        first = s2.raw(http, "POST", path, who, body, key=key)
        s1.equal(first[0], wanted_status, f"{path} original outcome")
        archived_replies.append((path, who, body, key, first))
    archive = snapshot(http)
    restart()
    temporal_reads(http, events)
    replay(http, archived_replies)
    restore(http, archive)
    for invalid in (None, 42, {"foreign": True}, b'{"malformed":'):
        s1.reject(
            http.request("POST", s1.IMPORT, body=invalid), "invalid import is atomic"
        )
        compare_view(http, events, 18, 18)
    restart()
    temporal_reads(http, events)
    replay(http, archived_replies)


def direct_stage3(original, current, *, restart=None):
    publication = seed(original)
    records = []

    def remember(path, who, body, key, status):
        first = s2.raw(original, "POST", path, who, body, key=key)
        s1.equal(first[0], status, f"Stage 3 original {path}")
        records.append((path, who, body, key, first))

    remember(s1.ADVISORY, "feed", publication, "old-publication", 201)
    remember(s1.SCAN, "scanner", {"day": 2, "packages": [OLD]}, "old-scan", 200)
    remember("/advisories/H/exploited", "feed", {"day": 3}, "old-flag", 200)
    remember(s1.PLAN, "ops", {"day": 10, "slots": 0}, "old-plan", 201)
    remember(s1.SCAN, "scanner", {"day": 9, "packages": []}, "old-stale-scan", 409)
    restore(current, snapshot(original))

    def check_floors():
        replay(current, records)
        for endpoint in (s1.SUMMARY, s1.EXPOSURES, s1.DEPLOYMENT):
            s1.good(
                current.get(s1.query(endpoint, as_of=2), "ops"),
                200,
                "Stage 3 retained as_of history",
            )
        for endpoint in (s1.SUMMARY, s1.EXPOSURES):
            s1.reject(
                current.get(s1.query(endpoint, as_of=2, known=9), "ops"),
                "Stage 3 imported known floor",
            )
            s1.good(
                current.get(s1.query(endpoint, as_of=2, known=10), "ops"),
                200,
                "Stage 3 known floor inclusive",
            )
        s1.error(
            current.post(s1.SCAN, "scanner", {"day": 9, "packages": []}),
            409,
            "stale_time",
            "Stage 3 scan floor is independent of lookback",
        )

    check_floors()
    s1.named(
        s2.exposures(current, as_of=2, known=10),
        [
            {
                "opened_day": 2,
                "fix_by": 92,
                "accepted_until": None,
                "exploited": False,
                "via": ["lib"],
            }
        ],
        "Stage 3 retained state at day 2",
    )
    s1.good(
        current.get("/advisories/H", "ops"),
        200,
        "Stage 3 migrated advisory fields",
        {"advisory": {"amended_day": None, "withdrawn_day": None, "exploited_day": 3}},
    )
    s2.plan(current, 12, 0)
    scan = {"day": 10, "packages": []}
    s1.good(
        current.post(s1.SCAN, "scanner", scan), 200, "late scan exactly at import floor"
    )
    s1.equal(
        s2.exposures(current, as_of=10), [], "late scan revises past at imported floor"
    )
    s1.named(
        s2.exposures(current, as_of=10, known=10),
        [{"opened_day": 2, "exploited": True}],
        "imported floor view ends before new late scan",
    )
    restore(current, snapshot(current))
    if restart:
        restart()
    check_floors()
    s1.equal(s2.exposures(current, as_of=10), [], "late scan survived native restore")
    s1.good(
        current.post(WITHDRAW, "feed", {"day": 12}), 200, "withdraw migrated advisory"
    )
    print(
        "PASS direct Stage 3 replay, retained history, distinct floors and native restore",
        flush=True,
    )
