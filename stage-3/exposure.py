"""In-memory projection of the durable Exposure journal."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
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
    parse_query,
    version_order,
)
from dependencies import via_by_package
from history import RiskCheckpoint, summarize_risk, timeline_index


NO_ADVISORIES: frozenset[str] = frozenset()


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
    intervals: tuple
    grace: int

    @classmethod
    def from_publication(cls, body):
        package = package_id(body)
        record = {name: value for name, value in body.items() if name != "day"}
        record.update(
            ecosystem=package[0], published_day=body["day"], exploited_day=None
        )
        intervals = tuple(
            tuple(
                version_order(package[0], boundary) if boundary is not None else None
                for boundary in (interval["introduced"], interval["fixed"])
            )
            for interval in record["ranges"]
        )
        severity = record["severity"]
        grace = next(
            days
            for minimum, days in ((90, 7), (70, 30), (40, 90), (0, 180))
            if severity >= minimum
        )
        return cls(package, record, intervals, grace)

    def affects(self, version):
        return any(
            (lower is None or lower <= version) and (upper is None or version < upper)
            for lower, upper in self.intervals
        )

    def scaled_severity(self, day):
        exploited = self.record["exploited_day"]
        return self.record["severity"] * (
            10 if exploited is not None and exploited <= day else 1
        )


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
    scan_days: list[int] = field(default_factory=list)
    package_history: dict[Package, list[tuple[int, str | None]]] = field(
        default_factory=dict
    )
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

    def installed_at(self, day):
        packages: dict[Package, str] = {}
        for package, timeline in self.package_history.items():
            index = timeline_index(timeline, day)
            if index >= 0 and (version := timeline[index][1]) is not None:
                packages[package] = version
        return dict(sorted(packages.items()))

    def record_at(self, day):
        _, criticality, windows = self.settings_history[
            timeline_index(self.settings_history, day)
        ]
        result = self.record(
            packages=self.installed_at(day),
            changes={"criticality": criticality, "windows": windows},
        )
        index = bisect_right(self.scan_days, day) - 1
        result["last_scan_day"] = self.scan_days[index] if index >= 0 else None
        return result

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
    via: dict[Package, list[str]]


@dataclass(frozen=True, slots=True)
class Accepted:
    status: int
    body: dict
    apply: Callable[[], None]


class State:
    def __init__(self, reset=None, *, replaying=False):
        self.day = 0
        self.history_floor = 0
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
        self.legacy_summary = lru_cache(maxsize=256)(self._legacy_summary)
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
            return self.exposure_page(
                caller, deployment_id, limit, after, ecosystem, day
            )
        day = parse_as_of(query, self.history_floor, self.day)
        if operation == "summary":
            return self.summary_at(day)
        deployment = self.deployments[resource_id]
        return {
            "deployment": deployment.record()
            if day == self.day
            else deployment.record_at(day)
        }

    def summary_at(self, day):
        if day == self.day:
            return self.risk.summary(day)
        index = bisect_right(self.risk_history, day, key=attrgetter("day")) - 1
        if index < 0:
            return self.legacy_summary(day)
        return self.risk_history[index].summary(day)

    def _legacy_summary(self, day):
        # Direct Stage 1 imports have their scan history but precede risk checkpoints.
        risk = RiskIndex()
        for deployment in self.deployments.values():
            _, criticality, _ = deployment.settings_history[
                timeline_index(deployment.settings_history, day)
            ]
            view = self.historical_exposures(deployment.deployment_id, day, None)
            for advisory_id, episode in view.episodes.items():
                advisory = self.advisories[advisory_id]
                exploited = advisory.record["exploited_day"]
                risk.adjust(
                    episode.fix_by,
                    count=1,
                    weight=criticality * advisory.scaled_severity(day),
                    exploited=int(exploited is not None and exploited <= day),
                )
        return risk.summary(day)

    def exposure_page(self, caller, deployment_id, limit, after, ecosystem, day):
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
                observed = self.historical_exposures(current_id, day, ecosystem)
                packages, episodes = observed.packages, observed.episodes
                advisory_ids, via = observed.advisory_ids, observed.via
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
                exploited_day = advisory.record["exploited_day"]
                exposures.append(
                    {
                        "deployment_id": current_id,
                        "advisory_id": advisory_id,
                        **package_record(package, packages[package]),
                        "via": via[package],
                        "opened_day": episode.opened_day,
                        "fix_by": episode.fix_by,
                        "exploited": exploited_day is not None and exploited_day <= day,
                        "overdue": day > episode.fix_by,
                    }
                )
        return {"exposures": exposures, "has_more": False}

    def _historical_exposures(self, deployment_id, day, ecosystem):
        deployment = self.deployments[deployment_id]
        packages = deployment.installed_at(day)
        episodes = {}
        for package, version in packages.items():
            if ecosystem is not None and package[0] != ecosystem:
                continue
            matching = self._matching_advisories(package, version)
            eligible = (
                self.historical_matches(package, version, day)
                if matching
                else NO_ADVISORIES
            )
            if eligible:
                timeline = deployment.package_history[package]
                index = timeline_index(timeline, day)
                for advisory_id, opened_day in self.episode_starts(
                    package, matching, eligible, timeline, index
                ):
                    advisory = self.advisories[advisory_id]
                    episodes[advisory_id] = Episode(
                        opened_day, opened_day + advisory.grace, package[0]
                    )
        via = via_by_package(packages, self.release_requirements) if episodes else {}
        return ExposureDay(packages, episodes, tuple(sorted(episodes)), via)

    def _historical_matches(self, package, version, day):
        return frozenset(
            advisory_id
            for advisory_id in self._matching_advisories(package, version)
            if self.advisories[advisory_id].record["published_day"] <= day
        )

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
            weight=deployment.criticality * advisory.scaled_severity(self.day),
            exploited=int(advisory.record["exploited_day"] is not None),
        )

    def _close(self, deployment, advisory_id, advisory, day):
        episode = deployment.close_episode(advisory_id)
        self.risk.adjust(
            episode.fix_by,
            count=-1,
            weight=-deployment.criticality * advisory.scaled_severity(day),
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
            self.advisories[advisory_id] = advisory
            self.package_advisories[package][advisory_id] = advisory
            self.matches.pop(package, None)
            self.match_sets.pop(package, None)
            if self.replaying:
                return
            for deployment in self.deployments.values():
                version = deployment.packages.get(package)
                if version is not None and advisory.affects(
                    version_order(package[0], version)
                ):
                    self._open(deployment, advisory_id, advisory, day)

        return Accepted(201, {"advisory": advisory.record}, apply)

    def _exploit(self, advisory_id, body):
        advisory = self.advisories[advisory_id]
        if advisory.record["exploited_day"] is not None:
            raise conflict(
                "already_exploited", "The advisory is already flagged as exploited."
            )
        record = {**advisory.record, "exploited_day": body["day"]}

        def apply():
            advisory.record = record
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
        response = deployment.record(packages=packages, scan_day=day)
        return Accepted(
            200,
            {"deployment": response},
            lambda: self.apply_scan(deployment, packages, day),
        )

    def check_scan_releases(self, packages):
        if any(
            self.find_release(package, version) is None
            for package, version in packages.items()
        ):
            raise conflict(
                "unknown_release", "A scanned package version has not been released."
            )

    def apply_scan(self, deployment, packages, day):
        for package in deployment.packages.keys() | packages.keys():
            prior_version = deployment.packages.get(package)
            new_version = packages.get(package)
            if prior_version == new_version:
                continue
            deployment.package_history.setdefault(package, []).append(
                (day, new_version)
            )
            if self.replaying:
                continue
            prior = self._matching_advisories(package, prior_version)
            current = self._matching_advisories(package, new_version)
            if prior is current:
                continue
            for advisory_id in prior - current:
                self._close(deployment, advisory_id, self.advisories[advisory_id], day)
            for advisory_id in current - prior:
                self._open(deployment, advisory_id, self.advisories[advisory_id], day)
        if packages != deployment.packages:
            deployment.via = None
        deployment.packages = packages
        deployment.last_scan_day = day
        if not deployment.scan_days or deployment.scan_days[-1] != day:
            deployment.scan_days.append(day)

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
                        * self.advisories[advisory_id].scaled_severity(body["day"]),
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

    def planner_exposures(self, day, eligible):
        advisory_data = {
            advisory_id: (
                advisory.package,
                advisory.record["ranges"],
                advisory.scaled_severity(day),
            )
            for advisory_id, advisory in self.advisories.items()
        }
        for deployment in eligible:
            deployment_id = deployment.deployment_id
            criticality = deployment.criticality
            packages = deployment.packages
            for advisory_id, episode in deployment.episodes.items():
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

    def check_day(self, day):
        if day < self.day:
            raise conflict(
                "stale_time", "The request day precedes the latest accepted day."
            )

    def prepare(self, operation, resource_id, body, select_upgrades, caller):
        self.check_day(body["day"])
        if operation == "plan":
            return self._plan(body, select_upgrades)
        if operation == "freeze":
            return self._freeze(caller, body)
        return getattr(self, f"_{operation}")(resource_id, body)

    def apply(self, accepted, day, checkpoint=None):
        accepted.apply()
        self.advance_day(day, checkpoint)

    def checkpoint_for(self, day):
        return self.risk.checkpoint(self.day) if day > self.day else None

    def advance_day(self, day, checkpoint):
        if checkpoint is not None:
            self.risk_history.append(checkpoint)
        self.day = day

    def finish_replay(self):
        """Find the beginning of each exposure still open at the end of the journal."""
        if not self.replaying:
            return
        self.replaying = False
        for deployment in self.deployments.values():
            for package, version in deployment.packages.items():
                pending = self._matching_advisories(package, version)
                if pending:
                    timeline = deployment.package_history[package]
                    for advisory_id, opened_day in self.episode_starts(
                        package, pending, pending, timeline, len(timeline) - 1
                    ):
                        self._open(
                            deployment,
                            advisory_id,
                            self.advisories[advisory_id],
                            opened_day,
                        )

    def episode_starts(self, package, matching, pending, timeline, index):
        since = timeline[index][0]
        for index in range(index - 1, -1, -1):
            earlier_day, earlier_version = timeline[index]
            earlier = self._matching_advisories(package, earlier_version)
            if earlier is not matching:
                opened = pending - earlier
                yield from self._opened_by(opened, since)
                pending = pending - opened
                if not pending:
                    return
                matching = earlier
            since = earlier_day
        yield from self._opened_by(pending, since)

    def _opened_by(self, advisory_ids, since):
        for advisory_id in advisory_ids:
            advisory = self.advisories[advisory_id]
            yield advisory_id, max(since, advisory.record["published_day"])
