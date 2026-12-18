"""Transfer from both accepted earlier services and preserve Stage 3 history."""

from cases import requirement, s1, s2


def import_stage1(original, current, *, restart=None):
    s2.migrate(original, current)
    s1.good(
        current.get(s1.query(s1.SUMMARY, as_of=0), "ops"),
        200,
        "Stage 1 reconstructs the pre-scan day",
        {"day": 0, "open_exposures": 0, "risk": 0},
    )
    # The Stage 1 format lacks ecosystem; its releases have no dependency edges.
    s1.named(
        s2.exposures(current, as_of=2),
        [
            {
                "ecosystem": "plain",
                "package": "lib-test",
                "advisory_id": "A1",
                "via": ["lib-test"],
            }
        ],
        "first provable imported Stage 1 ancestry",
    )
    s1.good(
        current.get(s1.query(s1.SUMMARY, as_of=2), "ops"),
        200,
        "Stage 1 direct import preserves accepted day",
        {"day": 2, "open_exposures": 1, "risk": 2700},
    )
    if restart:
        before = s2.raw(
            current,
            "POST",
            s1.RELEASE,
            "after-feed",
            s1.release(),
            key="legacy-success-0",
        )
        restart()
        after = s2.raw(
            current,
            "POST",
            s1.RELEASE,
            "after-feed",
            s1.release(),
            key="legacy-success-0",
        )
        s1.require(before == after, "direct Stage 1 replay changed after restart")
    print(
        "PASS direct Stage 1 import and byte-exact historical write replay", flush=True
    )


def seed_stage2(original):
    original.reset()
    legacy = []

    def remember(path, who, body, key, expected):
        captured = s2.raw(original, "POST", path, who, body, key=key)
        s1.equal(
            captured[0], expected, f"Stage 2 {path} expected distinguished outcome"
        )
        legacy.append((path, who, body, key, captured))

    eco = "heron"
    remember(s1.RELEASE, "feed", s2.release("lib", "1.0", eco), "first-lib", 201)
    remember(s1.RELEASE, "feed", s2.release("lib", "2.0", eco), "next-lib", 201)
    remember(s1.RELEASE, "feed", s2.release("lib", "1.0.0"), "plain-lib", 201)
    remember(
        s1.ADVISORY,
        "feed",
        s2.publication("A", eco, None, "2", package="lib", day=1),
        "old-advice",
        201,
    )
    installed = [
        s2.installed("lib", "0!1.0", eco),
        s2.installed("lib", "1.0.0", "plain"),
    ]
    remember(s1.SCAN, "scanner", {"day": 2, "packages": installed}, "old-scan", 200)
    remember(
        s2.FREEZE,
        "team1",
        {"deployment_id": "D1", "from": 6, "until": 100, "day": 3},
        "old-freeze",
        201,
    )
    remember(s2.YANK, "feed", s2.release("lib", "2.0.0", eco, 4), "old-yank", 200)
    remember(s2.YANK, "feed", s2.release("lib", "0!2", eco, 4), "old-yank-refusal", 409)
    remember(s1.CHANGE, "ops", {"day": 5, "criticality": 5}, "old-importance", 200)
    remember(s1.PLAN, "ops", {"day": 6, "slots": 1}, "old-plan", 201)
    remember(
        s1.ROTATE,
        "ops",
        {"day": 7, "role": "feed", "token": s1.caller("rotated-legacy-feed")},
        "legacy-feed-change",
        200,
    )
    state = s1.good(original.get(s1.EXPORT, None), 200, "accepted Stage 2 export")
    return state, legacy, installed


def verify_stage2_transfer(current, legacy, installed):
    for path, who, body, key, before in legacy:
        identity = "rotated-legacy-feed" if who == "feed" else who
        after = s2.raw(current, "POST", path, identity, body, key=key)
        s1.require(after == before, f"Stage 2 {path} changed completed status or bytes")
    for endpoint in (s1.EXPOSURES, s1.SUMMARY, s1.DEPLOYMENT):
        for before_import in (0, 6):
            s1.reject(
                current.get(s1.query(endpoint, as_of=before_import), "ops"),
                f"Stage 2 historical floor at day 7 for {endpoint}",
            )
    s1.named(
        s2.exposures(current, as_of=7),
        [
            {
                "ecosystem": "heron",
                "package": "lib",
                "version": "0!1.0",
                "via": ["lib"],
                "opened_day": 2,
                "fix_by": 9,
            }
        ],
        "Stage 2 version spelling, ecosystem, no dependencies and effect preserved",
    )
    s1.good(
        current.get(s1.query(s1.DEPLOYMENT, as_of=7), "team1"),
        200,
        "Stage 2 valid historical floor",
        {"deployment": {"criticality": 5, "packages": installed, "last_scan_day": 2}},
    )
    s1.good(
        current.get(s1.query(s1.SUMMARY, as_of=7), "ops"),
        200,
        "Stage 2 legacy floor is the accepted clock, not freeze end",
        {"day": 7, "open_exposures": 1, "risk": 450},
    )


def import_stage2(original, current, *, restart=None):
    state, historical, installed = seed_stage2(original)
    current.reset()
    s1.good(
        current.request("POST", s1.IMPORT, body=state), 204, "restore Stage 2 export"
    )
    verify_stage2_transfer(current, historical, installed)
    body = {
        **s2.release("app", "1.0", "heron", day=8),
        "requires": [requirement("lib", None, "2")],
    }
    s1.good(
        current.post(s1.RELEASE, "rotated-legacy-feed", body),
        201,
        "rotated feed continues after Stage 2 import",
        {"release": body},
    )
    s2.scan(current, "D1", [*installed, s2.installed("app", "1.0", "heron")], 8)
    s1.named(
        s2.exposures(current),
        [{"via": ["app"], "opened_day": 2}],
        "new dependency does not reopen inherited exposure",
    )
    s1.named(
        s2.exposures(current, as_of=7),
        [{"via": ["lib"]}],
        "historical ancestry unchanged at migration boundary",
    )
    stale = s1.good(
        current.get(s1.EXPORT, None),
        200,
        "Stage 3 native snapshot after Stage 2 import",
    )
    current.reset()
    s1.good(
        current.request("POST", s1.IMPORT, body=stale),
        204,
        "Stage 3 native restore after Stage 2 import",
    )
    verify_stage2_transfer(current, historical, installed)
    s1.named(
        s2.exposures(current, as_of=8),
        [{"via": ["app"]}],
        "native snapshot keeps newly recorded history",
    )
    if restart:
        restart()
        verify_stage2_transfer(current, historical, installed)
        s1.named(
            s2.exposures(current, as_of=8),
            [{"via": ["app"]}],
            "restart retains post-migration history",
        )
    print(
        "PASS Stage 2 migration, retained history floor and byte-exact success/refusal replay",
        flush=True,
    )
