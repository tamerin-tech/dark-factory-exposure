"""In-memory projection of the durable Exposure journal."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from operator import attrgetter, itemgetter
from typing import Callable

from contract import (
    APIError,
    Package,
    conflict,
    exposure_filters,
    missing,
    package_id,
    package_record,
    parse_as_of,
    parse_known,
    parse_query,
    version_order,
)
from dependencies import via_by_package
from history import (
    RiskCheckpoint,
    Scan,
    package_timeline,
    remember_version,
    scan_changes,
    summarize_risk,
    timeline_index,
)
from temporal import accepted_until, exposure_start, knowledge_cutoff


NO_ADVISORIES: frozenset[str] = frozenset()


def grace_period(severity):
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    return 90 if severity >= 40 else 180


def range_keys(ecosystem, ranges):
    return tuple(
        tuple(
            version_order(ecosystem, interval[name])
            if interval[name] is not None
            else None
            for name in ("introduced", "fixed")
        )
        for interval in ranges
    )


def covered(intervals, version):
    return intervals is not None and any(
        (lower is None or lower <= version) and (upper is None or version < upper)
        for lower, upper in intervals
    )


@dataclass(frozen=True, slots=True)
class Caller:
    role: str
    identity: str
    team_id: str | None = None


@dataclass(frozen=True, slots=True)
class Episode:
    opened_day: int
    fix_by: int
    ecosystem: str


@dataclass(slots=True)
class Release:
    version: str
    day: int
    yanked_day: int | None = None


@dataclass(slots=True)
class Advisory:
    package: Package
    record: dict
    intervals: tuple | None
    grace: int
    coverage: list[tuple[int, int, tuple | None]] = field(default_factory=list)
    severity_history: list[tuple[int, int]] = field(default_factory=list)
    flag_sequence: int | None = None

    @classmethod
    def from_publication(cls, body):
        package = package_id(body)
        record = {name: value for name, value in body.items() if name != "day"}
        record.update(
            ecosystem=package[0],
            published_day=body["day"],
            exploited_day=None,
            amended_day=None,
            withdrawn_day=None,
        )
        return cls(
            package,
            record,
            range_keys(package[0], record["ranges"]),
            grace_period(record["severity"]),
        )

    def affects(self, version):
        return covered(self.intervals, version)

    def exploited_at(self, day, stop_before=None):
        return self.flag_sequence is not None and (
            self.record["exploited_day"] <= day
            and (stop_before is None or self.flag_sequence < stop_before)
        )

    def severity_at(self, day):
        return self.severity_history[timeline_index(self.severity_history, day)][1]

    def scaled_severity(self):
        return self.record["severity"] * (10 if self.flag_sequence is not None else 1)


@dataclass(slots=True)
class Deployment:
    deployment_id: str
    team_id: str
    criticality: int
    windows: list[int]
    packages: dict[Package, str] = field(default_factory=dict)
    last_scan_day: int | None = None
    episodes: dict[str, Episode] = field(default_factory=dict)
    freezes: list[tuple[int, int]] = field(default_factory=list)
    scans: list[Scan] = field(default_factory=list)
    late_scans: list[tuple[int, int]] = field(default_factory=list)
    package_history: dict[Package, list[tuple[int, int, object]]] = field(
        default_factory=dict
    )
    acceptances: dict[str, list[tuple[int, int, int]]] = field(default_factory=dict)
    settings_history: list[tuple[int, int, list[int]]] = field(default_factory=list)
    via: dict[Package, list[str]] | None = None
    _open_ids: dict[str | None, tuple[str, ...]] = field(default_factory=dict)

    def __post_init__(self):
        self.settings_history.append((0, self.criticality, self.windows))

    def record(self, packages=None, scan_day=None, changes=None):
        if packages is None:
            packages = self.packages
        if scan_day is None:
            scan_day = self.last_scan_day
        if changes is None:
            changes = {}
        return {
            "deployment_id": self.deployment_id,
            "team_id": self.team_id,
            "criticality": changes.get("criticality", self.criticality),
            "windows": changes.get("windows", self.windows),
            "packages": [
                package_record(package, version)
                for package, version in packages.items()
            ],
            "last_scan_day": scan_day,
        }

    def scan_at(self, day, stop_before=None):
        for index in range(timeline_index(self.scans, day), -1, -1):
            scan = self.scans[index]
            if stop_before is None or scan.sequence < stop_before:
                return scan
        return None

    def record_at(self, day):
        _, criticality, windows = self.settings_history[
            timeline_index(self.settings_history, day)
        ]
        scan = self.scan_at(day)
        result = self.record(
            packages=scan.packages if scan is not None else {},
            changes={"criticality": criticality, "windows": windows},
        )
        result["last_scan_day"] = scan.day if scan is not None else None
        return result

    def acceptance_end(self, advisory_id, day, stop_before=None):
        intervals = self.acceptances.get(advisory_id)
        return (
            accepted_until(intervals, day=day, stop_before=stop_before)
            if intervals
            else None
        )

    def open_ids(self, ecosystem):
        if ecosystem not in self._open_ids:
            self._open_ids[ecosystem] = tuple(
                sorted(
                    advisory_id
                    for advisory_id, episode in self.episodes.items()
                    if ecosystem is None or episode.ecosystem == ecosystem
                )
            )
        return self._open_ids[ecosystem]

    def open_episode(self, advisory_id, episode):
        self.episodes[advisory_id] = episode
        self._open_ids.clear()

    def close_episode(self, advisory_id):
        episode = self.episodes.pop(advisory_id)
        self._open_ids.clear()
        return episode

    def add_freeze(self, start, end):
        merged: list[tuple[int, int]] = []
        for first, last in sorted([*self.freezes, (start, end)]):
            if merged and first <= merged[-1][1] + 1:
                merged[-1] = (merged[-1][0], max(last, merged[-1][1]))
            else:
                merged.append((first, last))
        self.freezes = merged

    def frozen(self, day):
        index = bisect_right(self.freezes, day, key=itemgetter(0))
        return index > 0 and day <= self.freezes[index - 1][1]


class RiskIndex:
    def __init__(self):
        self.open_count = 0
        self.exploited_count = 0
        self.total_weight = 0
        self.by_deadline = {}

    def adjust(self, fix_by, *, weight, count=0, exploited=0):
        self.open_count += count
        self.exploited_count += exploited
        self.total_weight += weight
        current_count, current_weight = self.by_deadline.get(fix_by, (0, 0))
        if current_count + count:
            self.by_deadline[fix_by] = (current_count + count, current_weight + weight)
        else:
            self.by_deadline.pop(fix_by, None)

    def summary(self, day):
        deadlines = (
            (fix_by, count, weight)
            for fix_by, (count, weight) in self.by_deadline.items()
        )
        return summarize_risk(
            day, self.open_count, self.exploited_count, self.total_weight, deadlines
        )

    def checkpoint(self, day):
        deadlines = tuple(
            (fix_by, count, weight)
            for fix_by, (count, weight) in sorted(self.by_deadline.items())
        )
        return RiskCheckpoint(
            day, self.open_count, self.exploited_count, self.total_weight, deadlines
        )


@dataclass(frozen=True, slots=True)
class ExposureDay:
    packages: dict[Package, str]
    episodes: dict[str, Episode]
    advisory_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Accepted:
    status: int
    body: dict
    apply: Callable[[], None]


class State:
    def __init__(self, reset=None, *, replaying=False):
        self.day = 0
        self.sequence = 0
        self.history_floor = 0
        self.stage3_floor = 0
        self.day_advances: list[tuple[int, int]] = []
        self.scan_corrections: list[tuple[int, int, str, set[Package]]] = []
        self.flag_corrections: list[tuple[int, int, str]] = []
        self.scan_inventories: dict[tuple, dict[Package, str]] = {}
        self.scan_trajectories: dict[tuple[int, int, int], int] = {}
        self.inventory_changes: dict[tuple[int, int], set[Package]] = {}
        self.active_tokens = {}
        self.caller_tokens = {}
        self.issued_tokens = set()
        self.deployments = {}
        self.advisories = {}
        self.releases: dict[Package, dict[object, Release]] = defaultdict(dict)
        self.release_requirements: dict[tuple[str, str, object], list[dict]] = {}
        self.package_advisories: dict[Package, dict[str, Advisory]] = defaultdict(dict)
        self.matches: dict[Package, dict[object, frozenset[str]]] = {}
        self.match_sets: dict[Package, dict[frozenset[str], frozenset[str]]] = {}
        self.plans = set()
        self.risk = RiskIndex()
        self.risk_history: list[RiskCheckpoint] = []
        self.replaying = replaying
        self.historical_exposures = lru_cache(maxsize=1024)(self._historical_exposures)
        self.historical_matches = lru_cache(maxsize=8192)(self._historical_matches)
        self.historical_summary = lru_cache(maxsize=256)(self._historical_summary)
        self.live_summary = None
        teams = defaultdict(list)
        if reset is not None:
            for role in ("feed", "scanner", "ops"):
                self.set_token(Caller(role, role), reset[f"{role}_token"])
            for team in reset["teams"]:
                team_id = team["team_id"]
                self.set_token(
                    Caller("team", f"team:{team_id}", team_id), team["token"]
                )
            for record in reset["deployments"]:
                deployment = Deployment(**record)
                self.deployments[deployment.deployment_id] = deployment
                teams[deployment.team_id].append(deployment.deployment_id)
        self.deployment_ids = tuple(sorted(self.deployments))
        self.team_deployments = {
            team: tuple(sorted(ids)) for team, ids in teams.items()
        }

    def authenticate(self, authorization):
        if authorization is not None:
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() == "bearer" and token:
                caller = self.active_tokens.get(token)
                if caller is None and not token.isascii():
                    # The HTTP parser decodes headers as Latin-1.
                    try:
                        caller = self.active_tokens.get(
                            token.encode("latin-1").decode("utf-8")
                        )
                    except UnicodeError:
                        pass
                if caller is not None:
                    return caller
        raise APIError(401, "unauthenticated", "A valid bearer token is required.")

    def authorize(self, route, caller, resource_id):
        if route is None:
            raise missing()
        if caller.role not in route.roles:
            raise APIError(
                403, "forbidden", "The caller may not perform this operation."
            )
        if route.resource == "deployment":
            self.find_deployment(caller, resource_id)
        elif route.resource == "advisory" and resource_id not in self.advisories:
            raise missing()

    def find_deployment(self, caller, deployment_id):
        deployment = self.deployments.get(deployment_id)
        if deployment is None or (
            caller.role == "team" and caller.team_id != deployment.team_id
        ):
            raise missing()
        return deployment

    def set_token(self, caller, token):
        previous = self.caller_tokens.get(caller.identity)
        if previous is not None:
            del self.active_tokens[previous]
        self.active_tokens[token] = caller
        self.caller_tokens[caller.identity] = token
        self.issued_tokens.add(token)

    def caller_by_identity(self, identity):
        return self.active_tokens.get(self.caller_tokens.get(identity))

    def read(self, caller, operation, resource_id, query):
        if operation == "advisory":
            return {"advisory": self.advisories[resource_id].record}
        query = parse_query(query)
        if operation == "exposures":
            deployment_id, limit, after, ecosystem = exposure_filters(
                query, lambda dep_id: self.find_deployment(caller, dep_id)
            )
            day = parse_as_of(query, self.history_floor, self.day)
            known = parse_known(query, day, self.stage3_floor, self.day)
            return self.exposure_page(
                caller,
                deployment_id,
                limit,
                after,
                ecosystem,
                day,
                knowledge_cutoff(self.day_advances, known),
            )
        day = parse_as_of(query, self.history_floor, self.day)
        if operation == "summary":
            known = parse_known(query, day, self.stage3_floor, self.day)
            return self.summary_at(day, knowledge_cutoff(self.day_advances, known))
        deployment = self.deployments[resource_id]
        return {
            "deployment": deployment.record()
            if day == self.day
            else deployment.record_at(day)
        }

    def summary_at(self, day, stop_before=None):
        if day == self.day:
            if self.live_summary is None:
                self.live_summary = self.risk.summary(day)
                self._subtract_accepted(self.live_summary, day, None)
            return self.live_summary
        return self.historical_summary(day, stop_before)

    def _historical_summary(self, day, stop_before):
        recorded_before = knowledge_cutoff(self.day_advances, day)
        index = bisect_right(self.risk_history, day, key=attrgetter("day")) - 1
        if index < 0:
            return self._project_summary(day, stop_before)
        summary = self.risk_history[index].summary(day)
        if recorded_before is not None:
            self._apply_corrections(summary, day, recorded_before, stop_before)
        self._subtract_accepted(summary, day, stop_before)
        return summary

    def _apply_corrections(self, summary, day, recorded_before, stop_before):
        def visible(effective_day, sequence):
            return (
                effective_day <= day
                and recorded_before <= sequence
                and (stop_before is None or sequence < stop_before)
            )

        changed: dict[str, set[Package]] = defaultdict(set)
        for effective_day, sequence, deployment_id, packages in self.scan_corrections:
            if visible(effective_day, sequence):
                changed[deployment_id].update(packages)
        flags: dict[Package, set[str]] = defaultdict(set)
        for effective_day, sequence, advisory_id in self.flag_corrections:
            if visible(effective_day, sequence):
                flags[self.advisories[advisory_id].package].add(advisory_id)

        for deployment_id, packages in changed.items():
            deployment = self.deployments[deployment_id]
            for cutoff, direction in ((recorded_before, -1), (stop_before, 1)):
                scan, replay = self._historical_scan(deployment, day, cutoff)
                if scan is None:
                    continue
                for package in packages & scan.packages.keys():
                    candidates = self.historical_matches(
                        package, scan.packages[package], day
                    )
                    episodes = self._package_episodes(
                        deployment, package, candidates, day, cutoff, replay
                    )
                    self._adjust_projection(
                        summary, deployment, episodes, day, cutoff, direction
                    )

        if flags:
            self._apply_flag_corrections(summary, flags, changed, day, stop_before)

    def _apply_flag_corrections(self, summary, flags, changed, day, stop_before):
        stable: dict[Package, set[str]] = defaultdict(set)
        revised: dict[Package, set[str]] = defaultdict(set)
        for package, ids in flags.items():
            for advisory_id in ids:
                coverage = self.advisories[advisory_id].coverage
                target = revised if timeline_index(coverage, day) > 0 else stable
                target[package].add(advisory_id)
        by_trajectory: dict[int, tuple[int, int]] = {}
        for deployment_id, deployment in self.deployments.items():
            scan, replay = self._historical_scan(deployment, day, stop_before)
            if scan is None:
                continue
            skip = changed.get(deployment_id, ())
            criticality = deployment.settings_history[
                timeline_index(deployment.settings_history, day)
            ][1]
            # An unchanged range has the same opening day on identical scan
            # trajectories, regardless of its publication order within that day.
            cacheable = not replay and not skip
            cached = by_trajectory.get(scan.trajectory) if cacheable else None
            if cached is None:
                cached = self._flag_delta(
                    deployment, scan.packages, replay, stable, skip, day, stop_before
                )
                if cacheable:
                    by_trajectory[scan.trajectory] = cached
            count, delta = cached
            if revised:
                additional, risk = self._flag_delta(
                    deployment, scan.packages, replay, revised, skip, day, stop_before
                )
                count += additional
                delta += risk
            summary["exploited_open"] += count
            summary["risk"] += 9 * criticality * delta

    def _flag_delta(self, deployment, installed, replay, flags, skip, day, stop_before):
        count = weight = 0
        for package, ids in flags.items():
            if package in skip or package not in installed:
                continue
            all_candidates = self.historical_matches(package, installed[package], day)
            candidates = {
                advisory_id: all_candidates[advisory_id]
                for advisory_id in ids & all_candidates.keys()
            }
            for advisory_id, episode in self._package_episodes(
                deployment, package, candidates, day, stop_before, replay
            ):
                advisory = self.advisories[advisory_id]
                count += 1
                weight += advisory.severity_at(day) * (5 if day > episode.fix_by else 1)
        return count, weight

    def _adjust_projection(
        self, summary, deployment, episodes, day, stop_before, direction
    ):
        criticality = deployment.settings_history[
            timeline_index(deployment.settings_history, day)
        ][1]
        for advisory_id, episode in episodes:
            advisory = self.advisories[advisory_id]
            exploited = advisory.exploited_at(day, stop_before)
            overdue = day > episode.fix_by
            summary["open_exposures"] += direction
            summary["exploited_open"] += direction * int(exploited)
            summary["overdue"] += direction * int(overdue)
            summary["risk"] += (
                direction
                * criticality
                * advisory.severity_at(day)
                * (10 if exploited else 1)
                * (5 if overdue else 1)
            )

    def _project_summary(self, day, stop_before):
        summary = summarize_risk(day, 0, 0, 0, ())
        for deployment in self.deployments.values():
            _, criticality, _ = deployment.settings_history[
                timeline_index(deployment.settings_history, day)
            ]
            view = self.historical_exposures(
                deployment.deployment_id, day, None, stop_before
            )
            for advisory_id, episode in view.episodes.items():
                advisory = self.advisories[advisory_id]
                exploited = advisory.exploited_at(day, stop_before)
                summary["open_exposures"] += 1
                summary["exploited_open"] += int(exploited)
                if deployment.acceptance_end(advisory_id, day, stop_before) is None:
                    overdue = day > episode.fix_by
                    summary["overdue"] += int(overdue)
                    summary["risk"] += (
                        criticality
                        * advisory.severity_at(day)
                        * (10 if exploited else 1)
                        * (5 if overdue else 1)
                    )
        return summary

    def _subtract_accepted(self, summary, day, stop_before):
        for deployment in self.deployments.values():
            active = [
                advisory_id
                for advisory_id in deployment.acceptances
                if deployment.acceptance_end(advisory_id, day, stop_before) is not None
            ]
            if not active:
                continue
            if day == self.day:
                episodes = deployment.episodes
                criticality = deployment.criticality
            else:
                episodes = self.historical_exposures(
                    deployment.deployment_id, day, None, stop_before
                ).episodes
                _, criticality, _ = deployment.settings_history[
                    timeline_index(deployment.settings_history, day)
                ]
            for advisory_id in active:
                episode = episodes.get(advisory_id)
                if episode is None:
                    continue
                advisory = self.advisories[advisory_id]
                overdue = day > episode.fix_by
                summary["overdue"] -= int(overdue)
                summary["risk"] -= (
                    criticality
                    * advisory.severity_at(day)
                    * (10 if advisory.exploited_at(day, stop_before) else 1)
                    * (5 if overdue else 1)
                )

    def exposure_page(
        self, caller, deployment_id, limit, after, ecosystem, day, stop_before=None
    ):
        deployment_ids: tuple[str, ...]
        if deployment_id is not None:
            deployment_ids = (deployment_id,)
        elif caller.role == "team":
            deployment_ids = self.team_deployments.get(caller.team_id, ())
        else:
            deployment_ids = self.deployment_ids
        exposures: list[dict] = []
        first = bisect_left(deployment_ids, after[0]) if after is not None else 0
        for current_id in deployment_ids[first:]:
            deployment = self.deployments[current_id]
            if day == self.day:
                packages, episodes = deployment.packages, deployment.episodes
                advisory_ids = deployment.open_ids(ecosystem)
                if advisory_ids and deployment.via is None:
                    deployment.via = via_by_package(packages, self.release_requirements)
                via = deployment.via or {}
            else:
                observed = self.historical_exposures(
                    current_id, day, ecosystem, stop_before
                )
                packages, episodes = observed.packages, observed.episodes
                advisory_ids = observed.advisory_ids
                via = (
                    via_by_package(packages, self.release_requirements)
                    if advisory_ids
                    else {}
                )
            start = (
                bisect_right(advisory_ids, after[1])
                if after and current_id == after[0]
                else 0
            )
            for index in range(start, len(advisory_ids)):
                if len(exposures) == limit:
                    return {"exposures": exposures, "has_more": True}
                advisory_id = advisory_ids[index]
                advisory = self.advisories[advisory_id]
                episode = episodes[advisory_id]
                package = advisory.package
                acceptance_end = deployment.acceptance_end(
                    advisory_id, day, stop_before
                )
                exposures.append(
                    {
                        "deployment_id": current_id,
                        "advisory_id": advisory_id,
                        **package_record(package, packages[package]),
                        "via": via[package],
                        "opened_day": episode.opened_day,
                        "fix_by": episode.fix_by,
                        "exploited": advisory.exploited_at(day, stop_before),
                        "overdue": acceptance_end is None and day > episode.fix_by,
                        "accepted_until": acceptance_end,
                    }
                )
        return {"exposures": exposures, "has_more": False}

    def _historical_exposures(self, deployment_id, day, ecosystem, stop_before):
        deployment = self.deployments[deployment_id]
        scan, replay = self._historical_scan(deployment, day, stop_before)
        packages = scan.packages if scan is not None else {}
        episodes = {}
        for package, version in packages.items():
            if ecosystem is not None and package[0] != ecosystem:
                continue
            candidates = self.historical_matches(package, version, day)
            episodes.update(
                self._package_episodes(
                    deployment, package, candidates, day, stop_before, replay
                )
            )
        return ExposureDay(packages, episodes, tuple(sorted(episodes)))

    def _historical_scan(self, deployment, day, stop_before):
        scan = deployment.scan_at(day, stop_before)
        excluded_scan = stop_before is not None and any(
            effective_day <= day and sequence >= stop_before
            for effective_day, sequence in deployment.late_scans
        )
        return scan, excluded_scan

    def _package_episodes(
        self, deployment, package, candidates, day, stop_before, replay
    ):
        if not candidates:
            return ()
        timeline = (
            package_timeline(
                deployment.scans, package, day=day, stop_before=stop_before
            )
            if replay
            else deployment.package_history[package]
        )
        return self.project_episodes(package, timeline, candidates, day)

    def _historical_matches(self, package, version, day):
        ordered = version_order(package[0], version)
        result = {}
        for advisory_id, advisory in self.package_advisories.get(package, {}).items():
            index = timeline_index(advisory.coverage, day)
            if index >= 0 and covered(advisory.coverage[index][2], ordered):
                result[advisory_id] = (index, grace_period(advisory.severity_at(day)))
        return result

    def project_episodes(self, package, timeline, candidates, day):
        return (
            (advisory_id, Episode(opened, opened + grace, package[0]))
            for advisory_id, opened, grace in self.project_openings(
                timeline, candidates, day
            )
        )

    def project_openings(self, timeline, candidates, day):
        stable_openings = {}
        for advisory_id, (index, grace) in candidates.items():
            advisory = self.advisories[advisory_id]
            if index == 0:
                published, _, intervals = advisory.coverage[0]
                if intervals not in stable_openings:
                    stable_openings[intervals] = exposure_start(
                        timeline, ((0, 0, intervals),), day=day
                    )
                opened = stable_openings[intervals]
                if opened is not None:
                    opened = max(published, opened)
            else:
                opened = exposure_start(timeline, advisory.coverage, day=day)
            if opened is not None:
                yield advisory_id, opened, grace

    def _matching_advisories(self, package, version):
        if version is None or package not in self.package_advisories:
            return NO_ADVISORIES
        versions = self.matches.setdefault(package, {})
        ordered = version_order(package[0], version)
        if ordered not in versions:
            affected = frozenset(
                advisory_id
                for advisory_id, advisory in self.package_advisories[package].items()
                if advisory.affects(ordered)
            )
            versions[ordered] = self.match_sets.setdefault(package, {}).setdefault(
                affected, affected
            )
        return versions[ordered]

    def closes_exposure(self, package, current, upgrade):
        return bool(
            self._matching_advisories(package, current)
            - self._matching_advisories(package, upgrade)
        )

    def _open(self, deployment, advisory_id, advisory, day):
        episode = Episode(day, day + advisory.grace, advisory.package[0])
        deployment.open_episode(advisory_id, episode)
        self.risk.adjust(
            episode.fix_by,
            count=1,
            weight=deployment.criticality * advisory.scaled_severity(),
            exploited=int(advisory.record["exploited_day"] is not None),
        )

    def _close(self, deployment, advisory_id, advisory):
        episode = deployment.close_episode(advisory_id)
        self.risk.adjust(
            episode.fix_by,
            count=-1,
            weight=-deployment.criticality * advisory.scaled_severity(),
            exploited=-int(advisory.record["exploited_day"] is not None),
        )

    def _release(self, _, body):
        package, version, day = package_id(body), body["version"], body["day"]
        key = version_order(package[0], version)
        if key in self.releases.get(package, {}):
            raise conflict("already_released", "The version has already been released.")

        requirements = body.get("requires", [])

        def apply():
            self.releases[package][key] = Release(version, day)
            self.release_requirements[(*package, key)] = requirements

        return Accepted(
            201,
            {
                "release": {
                    **package_record(package, version),
                    "day": day,
                    "requires": requirements,
                }
            },
            apply,
        )

    def find_release(self, package, version):
        return self.releases.get(package, {}).get(version_order(package[0], version))

    def _yank(self, _, body):
        package, day = package_id(body), body["day"]
        release = self.find_release(package, body["version"])
        if release is None:
            raise conflict("unknown_release", "The version has not been released.")
        if release.yanked_day is not None:
            raise conflict("already_yanked", "The release has already been yanked.")

        def apply():
            release.yanked_day = day

        return Accepted(
            200,
            {"yank": {**package_record(package, release.version), "day": day}},
            apply,
        )

    def _publish(self, _, body):
        advisory_id, package, day = body["advisory_id"], package_id(body), body["day"]
        if advisory_id in self.advisories:
            raise conflict("already_exists", "The advisory id already exists.")
        advisory = Advisory.from_publication(body)

        def apply():
            advisory.coverage.append((day, self.sequence, advisory.intervals))
            advisory.severity_history.append((day, advisory.record["severity"]))
            self.advisories[advisory_id] = advisory
            self.package_advisories[package][advisory_id] = advisory
            self.matches.pop(package, None)
            self.match_sets.pop(package, None)
            self.historical_matches.cache_clear()
            if self.replaying:
                return
            for deployment in self.deployments.values():
                version = deployment.packages.get(package)
                if version is not None and advisory.affects(
                    version_order(package[0], version)
                ):
                    self._open(deployment, advisory_id, advisory, day)

        return Accepted(201, {"advisory": advisory.record}, apply)

    def _check_withdrawal(self, advisory):
        if advisory.record["withdrawn_day"] is not None:
            raise conflict("withdrawn", "The advisory has been withdrawn.")

    def _amend(self, advisory_id, body):
        advisory = self.advisories[advisory_id]
        self._check_withdrawal(advisory)
        day = body["day"]
        record = {**advisory.record, "amended_day": day}
        for name in ("ranges", "severity"):
            if name in body:
                record[name] = body[name]
        intervals = (
            range_keys(advisory.package[0], body["ranges"])
            if "ranges" in body
            else advisory.intervals
        )
        return self._revise(advisory_id, advisory, day, record, intervals)

    def _withdraw(self, advisory_id, body):
        advisory = self.advisories[advisory_id]
        self._check_withdrawal(advisory)
        day = body["day"]
        record = {**advisory.record, "withdrawn_day": day}
        return self._revise(advisory_id, advisory, day, record, None)

    def _revise(self, advisory_id, advisory, day, record, intervals):
        package = advisory.package
        severity = record["severity"]
        grace = grace_period(severity)

        def apply():
            prior_openings = {}
            if not self.replaying:
                for deployment in self.deployments.values():
                    old = deployment.episodes.get(advisory_id)
                    if old is not None:
                        prior_openings[deployment.deployment_id] = old.opened_day
                        self._close(deployment, advisory_id, advisory)
            if advisory.intervals != intervals:
                self.matches.pop(package, None)
                self.match_sets.pop(package, None)
                self.historical_matches.cache_clear()
                advisory.coverage.append((day, self.sequence, intervals))
            if severity != advisory.record["severity"]:
                advisory.severity_history.append((day, severity))
                self.historical_matches.cache_clear()
            advisory.record = record
            advisory.intervals = intervals
            advisory.grace = grace
            if self.replaying or intervals is None:
                return
            for deployment in self.deployments.values():
                version = deployment.packages.get(package)
                if version is not None and covered(
                    intervals, version_order(package[0], version)
                ):
                    self._open(
                        deployment,
                        advisory_id,
                        advisory,
                        prior_openings.get(deployment.deployment_id, day),
                    )

        return Accepted(200, {"advisory": record}, apply)

    def _exploit(self, advisory_id, body):
        advisory = self.advisories[advisory_id]
        self._check_withdrawal(advisory)
        day = body["day"]
        since = body.get("since", day)
        if since < advisory.record["published_day"]:
            raise conflict(
                "before_publication", "Exploitation cannot precede publication."
            )
        if advisory.record["exploited_day"] is not None:
            raise conflict(
                "already_exploited", "The advisory is already flagged as exploited."
            )
        record = {**advisory.record, "exploited_day": since}

        def apply():
            advisory.record = record
            advisory.flag_sequence = self.sequence
            if since < day:
                self.flag_corrections.append((since, self.sequence, advisory_id))
                self.historical_summary.cache_clear()
            if self.replaying:
                return
            for deployment in self.deployments.values():
                episode = deployment.episodes.get(advisory_id)
                if episode is not None:
                    self.risk.adjust(
                        episode.fix_by,
                        weight=9 * deployment.criticality * record["severity"],
                        exploited=1,
                    )

        return Accepted(200, {"advisory": record}, apply)

    def _scan(self, deployment_id, body):
        deployment = self.deployments[deployment_id]
        day = body["day"]
        packages = {package_id(row): row["version"] for row in body["packages"]}
        self.check_scan_releases(packages)
        packages = dict(sorted(packages.items()))
        response = self.scan_record(deployment, packages, day)
        return Accepted(
            200,
            {"deployment": response},
            lambda: self.apply_scan(deployment, self.intern_inventory(packages), day),
        )

    def check_scan_releases(self, packages):
        if any(
            self.find_release(package, version) is None
            for package, version in packages.items()
        ):
            raise conflict(
                "unknown_release", "A scanned package version has not been released."
            )

    def scan_record(self, deployment, packages, day):
        if deployment.last_scan_day is not None and day < deployment.last_scan_day:
            return deployment.record()
        return deployment.record(packages=packages, scan_day=day)

    def scan_trajectory(self, previous, day, packages):
        key = (previous, day, id(packages))
        return self.scan_trajectories.setdefault(key, len(self.scan_trajectories) + 1)

    def intern_inventory(self, packages):
        return self.scan_inventories.setdefault(tuple(packages.items()), packages)

    def changed_packages(self, previous, current):
        if not previous or not current or previous is current:
            return scan_changes(previous, current)
        key = (id(previous), id(current))
        changed = self.inventory_changes.get(key)
        if changed is None:
            changed = scan_changes(previous, current)
            if len(self.inventory_changes) >= 1024:
                self.inventory_changes.clear()
            self.inventory_changes[key] = changed
        return changed

    def apply_scan(self, deployment, packages, day):
        prior_packages = deployment.packages
        if deployment.last_scan_day is not None and day < deployment.last_scan_day:
            index = timeline_index(deployment.scans, day) + 1
            prior_scan = deployment.scans[index - 1] if index else None
            changed = self.changed_packages(
                prior_scan.packages if prior_scan else {}, packages
            )
            trajectory = self.scan_trajectory(
                prior_scan.trajectory if prior_scan else 0, day, packages
            )
            deployment.scans.insert(
                index, Scan(day, self.sequence, packages, trajectory)
            )
            for offset in range(index + 1, len(deployment.scans)):
                later = deployment.scans[offset]
                trajectory = self.scan_trajectory(trajectory, later.day, later.packages)
                deployment.scans[offset] = later._replace(trajectory=trajectory)
            recent = deployment.scans[index:]
            for package in changed:
                timeline = deployment.package_history.setdefault(package, [])
                del timeline[timeline_index(timeline, day) + 1 :]
                for moment in recent:
                    remember_version(
                        timeline,
                        moment.day,
                        moment.sequence,
                        package,
                        moment.packages.get(package),
                    )
        else:
            changed = self.changed_packages(prior_packages, packages)
            trajectory = self.scan_trajectory(
                deployment.scans[-1].trajectory if deployment.scans else 0,
                day,
                packages,
            )
            deployment.scans.append(Scan(day, self.sequence, packages, trajectory))
            for package in changed:
                remember_version(
                    deployment.package_history.setdefault(package, []),
                    day,
                    self.sequence,
                    package,
                    packages.get(package),
                )
            if changed:
                deployment.via = None
            deployment.packages = packages
            deployment.last_scan_day = day
        if day < self.day:
            deployment.late_scans.append((day, self.sequence))
            if changed:
                self.scan_corrections.append(
                    (day, self.sequence, deployment.deployment_id, changed)
                )
            self.historical_exposures.cache_clear()
            self.historical_summary.cache_clear()
        if self.replaying:
            return
        if day < self.day:
            self._correct_episodes(deployment, changed, prior_packages)
            return
        for package in changed:
            prior = self._matching_advisories(package, prior_packages.get(package))
            current = self._matching_advisories(
                package, deployment.packages.get(package)
            )
            for advisory_id in prior - current:
                self._close(deployment, advisory_id, self.advisories[advisory_id])
            for advisory_id in current - prior:
                self._open(deployment, advisory_id, self.advisories[advisory_id], day)

    def _correct_episodes(self, deployment, changed, prior_packages):
        deadline_counts: Counter[int] = Counter()
        deadline_weights: Counter[int] = Counter()
        exploited = 0
        for package in changed:
            prior = self._matching_advisories(package, prior_packages.get(package))
            installed = deployment.packages.get(package)
            current = (
                dict(
                    self.project_episodes(
                        package,
                        deployment.package_history[package],
                        self.historical_matches(package, installed, self.day),
                        self.day,
                    )
                )
                if installed is not None
                else {}
            )
            if prior != current.keys():
                deployment._open_ids.clear()
            for advisory_id in prior | current.keys():
                old = deployment.episodes.get(advisory_id)
                new = current.get(advisory_id)
                if old == new:
                    continue
                advisory = self.advisories[advisory_id]
                weight = deployment.criticality * advisory.scaled_severity()
                if old is not None:
                    deadline_counts[old.fix_by] -= 1
                    deadline_weights[old.fix_by] -= weight
                    exploited -= int(advisory.flag_sequence is not None)
                if new is not None:
                    deployment.episodes[advisory_id] = new
                    deadline_counts[new.fix_by] += 1
                    deadline_weights[new.fix_by] += weight
                    exploited += int(advisory.flag_sequence is not None)
                else:
                    del deployment.episodes[advisory_id]
        for deadline, count in deadline_counts.items():
            self.risk.adjust(deadline, count=count, weight=deadline_weights[deadline])
        self.risk.exploited_count += exploited

    def _change(self, deployment_id, body):
        deployment = self.deployments[deployment_id]
        response = deployment.record(changes=body)
        new_criticality = response["criticality"]
        difference = new_criticality - deployment.criticality

        def apply():
            if difference:
                for advisory_id, episode in deployment.episodes.items():
                    self.risk.adjust(
                        episode.fix_by,
                        weight=difference
                        * self.advisories[advisory_id].scaled_severity(),
                    )
            deployment.criticality = new_criticality
            deployment.windows = response["windows"]
            deployment.settings_history.append(
                (body["day"], new_criticality, deployment.windows)
            )

        return Accepted(200, {"deployment": response}, apply)

    def _rotate(self, _, body):
        if "team_id" in body:
            team_id = body["team_id"]
            identity = f"team:{team_id}"
            if identity not in self.caller_tokens:
                raise missing()
            caller = Caller("team", identity, team_id)
            target = {"team_id": team_id}
        else:
            role = body["role"]
            caller = Caller(role, role)
            target = {"role": role}
        token = body["token"]
        if token in self.issued_tokens:
            raise conflict("token_taken", "The token has already been issued.")
        return Accepted(
            200,
            {"token": {**target, "day": body["day"]}},
            lambda: self.set_token(caller, token),
        )

    def _freeze(self, caller, body):
        deployment = self.find_deployment(caller, body["deployment_id"])
        return Accepted(
            201,
            {"freeze": body},
            lambda: deployment.add_freeze(body["from"], body["until"]),
        )

    def _accept(self, caller, body):
        deployment = self.find_deployment(caller, body["deployment_id"])
        advisory_id = body["advisory_id"]
        advisory = self.advisories.get(advisory_id)
        installed = deployment.packages.get(advisory.package) if advisory else None
        if (
            advisory is None
            or installed is None
            or not advisory.affects(version_order(advisory.package[0], installed))
        ):
            raise conflict(
                "not_exposed", "The deployment is not exposed to the advisory."
            )
        day, until = body["day"], body["until"]

        def apply():
            deployment.acceptances.setdefault(advisory_id, []).append(
                (day, until, self.sequence)
            )

        return Accepted(
            201,
            {
                "acceptance": {
                    "deployment_id": deployment.deployment_id,
                    "advisory_id": advisory_id,
                    "from": day,
                    "until": until,
                }
            },
            apply,
        )

    def planner_exposures(self, day, eligible):
        advisory_data = {
            advisory_id: (
                advisory.package,
                advisory.record["ranges"],
                advisory.scaled_severity(),
            )
            for advisory_id, advisory in self.advisories.items()
        }
        for deployment in eligible:
            deployment_id = deployment.deployment_id
            criticality = deployment.criticality
            packages = deployment.packages
            for advisory_id, episode in deployment.episodes.items():
                if (
                    advisory_id in deployment.acceptances
                    and deployment.acceptance_end(advisory_id, day) is not None
                ):
                    continue
                package, ranges, severity = advisory_data[advisory_id]
                weight = criticality * severity * (5 if day > episode.fix_by else 1)
                yield {
                    "deployment_id": deployment_id,
                    "advisory_id": advisory_id,
                    "ecosystem": package[0],
                    "package": package[1],
                    "version": packages[package],
                    "ranges": ranges,
                    "weight": weight,
                }

    def _plan(self, body, select_upgrades):
        day, slots = body["day"], body["slots"]
        if day in self.plans:
            raise conflict("already_planned", "A plan already exists for this day.")
        weekday = day % 7
        deployments = {
            dep.deployment_id: {
                "windows": dep.windows,
                "frozen": dep.frozen(day),
                "packages": dep.packages,
            }
            for dep in self.deployments.values()
        }
        eligible = [
            dep
            for dep in self.deployments.values()
            if weekday in dep.windows and not deployments[dep.deployment_id]["frozen"]
        ]
        upgrades = select_upgrades(
            day=day,
            slots=slots,
            deployments=deployments,
            releases={
                package: [
                    release.version
                    for release in versions.values()
                    if release.yanked_day is None
                ]
                for package, versions in self.releases.items()
            },
            exposures=self.planner_exposures(day, eligible),
            release_requirements=self.release_requirements,
        )
        return Accepted(
            201,
            {"plan": {"day": day, "slots": slots, "upgrades": upgrades}},
            lambda: self.plans.add(day),
        )

    def check_day(self, day, *, scan=False):
        minimum = max(self.stage3_floor, self.day - 14) if scan else self.day
        if day < minimum:
            raise conflict(
                "stale_time", "The request day precedes the latest accepted day."
            )

    def prepare(self, operation, resource_id, body, select_upgrades, caller):
        self.check_day(body["day"], scan=operation == "scan")
        if operation == "plan":
            return self._plan(body, select_upgrades)
        if operation == "freeze":
            return self._freeze(caller, body)
        if operation == "accept":
            return self._accept(caller, body)
        return getattr(self, f"_{operation}")(resource_id, body)

    def apply(self, accepted, day, checkpoint=None):
        self.sequence += 1
        accepted.apply()
        self.advance_day(day, checkpoint)

    def replay_scan(self, deployment, packages, day, checkpoint):
        self.sequence += 1
        self.apply_scan(deployment, packages, day)
        self.advance_day(day, checkpoint)

    def checkpoint_for(self, day):
        return self.risk.checkpoint(self.day) if day > self.day else None

    def advance_day(self, day, checkpoint):
        if checkpoint is not None:
            self.risk_history.append(checkpoint)
        if day > self.day:
            self.day_advances.append((day, self.sequence))
            self.day = day
        self.live_summary = None

    def finish_replay(self):
        """Find the beginning of each exposure still open at the end of the journal."""
        if not self.replaying:
            return
        self.replaying = False
        trajectories = Counter(
            deployment.scans[-1].trajectory
            for deployment in self.deployments.values()
            if deployment.scans
        )
        shared_openings: dict[
            tuple[int, Package], tuple[tuple[str, int, int], ...]
        ] = {}
        for deployment in self.deployments.values():
            if not deployment.packages:
                continue
            trajectory = deployment.scans[-1].trajectory
            for package, version in deployment.packages.items():
                candidates = self.historical_matches(package, version, self.day)
                if not candidates:
                    continue
                key = (trajectory, package)
                openings = shared_openings.get(key)
                if openings is None:
                    openings = tuple(
                        self.project_openings(
                            deployment.package_history[package], candidates, self.day
                        )
                    )
                    if trajectories[trajectory] > 1 and all(
                        index == 0 for index, _ in candidates.values()
                    ):
                        shared_openings[key] = openings
                for advisory_id, opened, _ in openings:
                    self._open(
                        deployment, advisory_id, self.advisories[advisory_id], opened
                    )
