"""Stage 4 revisions and knowledge reads at full fleet size and concurrency."""

from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier

from probes import ACCEPT, s1, s2, release, requirement
from recovery import restore, snapshot


def parallel_wave(call):
    barrier = Barrier(50)

    def request(index):
        barrier.wait(timeout=5)
        return call(index)

    with ThreadPoolExecutor(max_workers=50) as pool:
        return list(pool.map(request, range(50)))


def simultaneous_requests(http, method, path, who, body=s1.MISSING, *, key=None):
    def request(_):
        try:
            return s2.raw(http, method, path, who, body, key=key, with_timing=True)
        except TimeoutError as exc:
            raise AssertionError(
                f"{method} {path}: timed out at the 0.5 s margin"
            ) from exc

    responses = parallel_wave(request)
    first = responses[0][:2]
    s1.require(
        all(reply[:2] == first for reply in responses),
        f"{method} {path} concurrent replies differ",
    )
    print(
        f"PASS 50 concurrent {method} {path}; peak {max(reply[2] for reply in responses):.3f}s",
        flush=True,
    )
    return first


def populate(http):
    http.reset(s1.reset_body(deployments=300, teams=20))
    active = [f"p{index:03d}" for index in range(30)]
    for index in range(100):
        package = f"p{index:03d}"
        successors = active[index + 1 : index + 11]
        for version in (f"0.{part}" for part in range(28)):
            release(http, "heron", package, version)
        release(
            http,
            "heron",
            package,
            "1",
            [requirement(name, None, "2") for name in successors],
        )
        release(
            http,
            "heron",
            package,
            "2.0",
            [requirement(name, "2") for name in successors],
        )
    installed = [s2.installed(package, "0!1.0", "heron") for package in active]
    for index in range(1, 301):
        s2.scan(http, f"D{index}", installed)
    for index in range(600):
        s2.disclose(
            http,
            s2.publication(
                f"A{index:03d}", "heron", None, "2", package=active[index % 30]
            ),
        )
    s1.read_summary(http, 0, 180_000, risk=48_600_000)
    return active


def mature_revision(http, active, restart):
    path = "/advisories/A000/amendments"
    s1.good(
        http.post(path, "feed", {"day": 160, "severity": 60}, key="capacity-amend"),
        200,
        "full-fleet severity amendment",
    )
    accepted = {"deployment_id": "D1", "advisory_id": "A000", "day": 165, "until": 180}
    copies = simultaneous_requests(
        http, "POST", ACCEPT, "team1", accepted, key="capacity-accept"
    )
    s1.equal(copies[0], 201, "concurrent acceptances all replay one commit")
    old = [s2.installed(package, "0!1.0", "heron") for package in active]
    for index in range(1, 52):
        s1.good(
            http.post(
                f"/deployments/D{index}/scans",
                "scanner",
                {"day": 170, "packages": old},
                key=f"capacity-next-scan-{index}",
            ),
            200,
            "later matching scan",
        )
    s2.plan(http, 178, 0, key="capacity-calendar")
    corrected = {
        "day": 164,
        "packages": [s2.installed(package, "2.0", "heron") for package in active],
    }
    late = simultaneous_requests(
        http, "POST", s1.SCAN, "scanner", corrected, key="capacity-late"
    )
    s1.equal(late[0], 200, "full-fleet late scan")
    s1.named(
        json.loads(late[1]),
        {"deployment": {"last_scan_day": 170, "packages": old}},
        "late scan did not supersede later inventory",
    )

    stale_view = s1.query(
        s1.EXPOSURES, as_of=165, known=165, deployment_id="D1", limit=500
    )
    earlier = simultaneous_requests(http, "GET", stale_view, "ops")
    s1.equal(earlier[0], 200, "full-volume known view")
    earlier_page = json.loads(earlier[1])
    s1.equal(len(earlier_page["exposures"]), 500, "known history first page")
    s1.named(
        earlier_page["exposures"][0],
        {
            "advisory_id": "A000",
            "accepted_until": 180,
            "opened_day": 0,
            "fix_by": 90,
            "overdue": False,
            "via": ["p000"],
        },
        "known history before late scan",
    )

    revised_view = s1.query(
        s1.EXPOSURES, as_of=165, known=178, deployment_id="D1", limit=500
    )
    fixed = simultaneous_requests(http, "GET", revised_view, "ops")
    s1.equal(
        json.loads(fixed[1]),
        {"exposures": [], "has_more": False},
        "revised view before next scan",
    )
    s1.named(
        s2.exposures(http, deployment_id="D1", limit=1),
        [
            {
                "advisory_id": "A000",
                "opened_day": 170,
                "fix_by": 260,
                "accepted_until": 180,
                "overdue": False,
            }
        ],
        "current reopen retains pair acceptance",
    )

    coverage = 180_000
    one_deployment = 600
    # All D2–D300 exposures are overdue. Each deployment has 599 severity-90
    # advisories and one amended severity-60 advisory.
    old_deploy_risk = 3 * 5 * (599 * 90 + 60)
    for known, count, overdue, risk in (
        (165, coverage, coverage - 1, 300 * old_deploy_risk - 3 * 5 * 60),
        (
            178,
            coverage - one_deployment,
            coverage - one_deployment,
            299 * old_deploy_risk,
        ),
    ):
        url = s1.query(s1.SUMMARY, as_of=165, known=known)
        s1.good(
            http.get(url, "ops"),
            200,
            "full-fleet known risk",
            {
                "open_exposures": count,
                "overdue": overdue,
                "risk": risk,
                "exploited_open": 0,
            },
        )
    restore(http, snapshot(http))
    restart()
    for target, expected in ((stale_view, earlier), (revised_view, fixed)):
        s1.require(
            s2.raw(http, "GET", target, "ops") == expected,
            "full reconsidered history changed after hard restart",
        )
    for target, who, body, key, expected in (
        (ACCEPT, "team1", accepted, "capacity-accept", copies),
        (s1.SCAN, "scanner", corrected, "capacity-late", late),
    ):
        s1.require(
            s2.raw(http, "POST", target, who, body, key=key) == expected,
            "full-fleet response changed after hard restart",
        )

    def distinct(index):
        deployment = f"D{index + 2}"
        path = f"/deployments/{deployment}/scans"
        try:
            reply = s2.raw(
                http,
                "POST",
                path,
                "scanner",
                corrected,
                key=f"late-{deployment}",
                with_timing=True,
            )
        except TimeoutError as exc:
            raise AssertionError(
                f"{path}: distinct late scan timed out at the 0.5 s margin"
            ) from exc
        s1.equal(reply[0], 200, "distinct late scan")
        s1.named(
            json.loads(reply[1]),
            {
                "deployment": {
                    "deployment_id": deployment,
                    "last_scan_day": 170,
                    "packages": old,
                }
            },
            "late scan retains last inventory",
        )
        return reply[2]

    peak = max(parallel_wave(distinct))
    print(
        f"PASS 50 distinct late scans affecting 600 exposures each; peak {peak:.3f}s",
        flush=True,
    )
    s1.require(
        s2.raw(http, "GET", stale_view, "ops") == earlier,
        "distinct late scans changed the original knowledge window",
    )
    count = coverage - 51 * one_deployment
    url = s1.query(s1.SUMMARY, as_of=165, known=178)
    s1.good(
        http.get(url, "ops"),
        200,
        "all distinct late scans revise the past",
        {
            "open_exposures": count,
            "overdue": count,
            "risk": 249 * old_deploy_risk,
        },
    )
