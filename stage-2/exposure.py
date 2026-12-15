"""In-memory projection of the durable Exposure journal."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable

from contract import APIError, conflict, exposure_filters, missing, version_order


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


@dataclass(slots=True)
class Advisory:
    record: dict
    intervals: tuple
    grace: int

    @classmethod
    def from_publication(cls, body):
        record = {name: value for name, value in body.items() if name != "day"}
        record.update(published_day=body["day"], exploited_day=None)
        intervals = tuple(
            tuple(
                version_order(boundary) if boundary is not None else None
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
        return cls(record, intervals, grace)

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
    packages: dict[str, str] = field(default_factory=dict)
    last_scan_day: int | None = None
    episodes: dict[str, Episode] = field(default_factory=dict)
    _open_ids: tuple[str, ...] | None = None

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
                {"package": name, "version": version}
                for name, version in packages.items()
            ],
            "last_scan_day": scan_day,
        }

    def open_ids(self):
        if self._open_ids is None:
            self._open_ids = tuple(sorted(self.episodes))
        return self._open_ids

    def open_episode(self, advisory_id, episode):
        self.episodes[advisory_id] = episode
        self._open_ids = None

    def close_episode(self, advisory_id):
        episode = self.episodes.pop(advisory_id)
        self._open_ids = None
        return episode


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
        overdue = 0
        overdue_weight = 0
        for fix_by, (count, weight) in self.by_deadline.items():
            if fix_by < day:
                overdue += count
                overdue_weight += weight
        return {
            "day": day,
            "open_exposures": self.open_count,
            "overdue": overdue,
            "exploited_open": self.exploited_count,
            "risk": self.total_weight + 4 * overdue_weight,
        }


@dataclass(frozen=True, slots=True)
class Accepted:
    status: int
    body: dict
    apply: Callable[[], None]


class State:
    def __init__(self, reset=None, *, replaying=False):
        self.day = 0
        self.active_tokens = {}
        self.caller_tokens = {}
        self.issued_tokens = set()
        self.deployments = {}
        self.advisories = {}
        self.releases: dict[str, dict[str, int]] = defaultdict(dict)
        self.package_advisories: dict[str, dict[str, Advisory]] = defaultdict(dict)
        self.matches: dict[str, dict[str, frozenset[str]]] = {}
        self.match_sets: dict[str, dict[frozenset[str], frozenset[str]]] = {}
        self.plans = set()
        self.risk = RiskIndex()
        self.scan_history: dict[str, dict[str, list[tuple[int, str | None]]]] | None
        self.scan_history = {} if replaying else None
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

    def read(self, caller, operation, resource_id, query):
        if operation == "deployment":
            return {"deployment": self.deployments[resource_id].record()}
        if operation == "advisory":
            return {"advisory": self.advisories[resource_id].record}
        if operation == "summary":
            return self.risk.summary(self.day)
        filters = exposure_filters(
            query, lambda dep_id: self.find_deployment(caller, dep_id)
        )
        return self.exposure_page(caller, *filters)

    def exposure_page(self, caller, deployment_id, limit, after):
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
            advisory_ids = deployment.open_ids()
            start = (
                bisect_right(advisory_ids, after[1])
                if after and current_id == after[0]
                else 0
            )
            for index in range(start, len(advisory_ids)):
                if len(exposures) == limit:
                    return {"exposures": exposures, "has_more": True}
                advisory_id = advisory_ids[index]
                advisory = self.advisories[advisory_id].record
                episode = deployment.episodes[advisory_id]
                package = advisory["package"]
                exposures.append(
                    {
                        "deployment_id": current_id,
                        "advisory_id": advisory_id,
                        "package": package,
                        "version": deployment.packages[package],
                        "opened_day": episode.opened_day,
                        "fix_by": episode.fix_by,
                        "exploited": advisory["exploited_day"] is not None,
                        "overdue": self.day > episode.fix_by,
                    }
                )
        return {"exposures": exposures, "has_more": False}

    def _matching_advisories(self, package, version):
        if version is None or package not in self.package_advisories:
            return NO_ADVISORIES
        versions = self.matches.setdefault(package, {})
        if version not in versions:
            ordered = version_order(version)
            affected = frozenset(
                advisory_id
                for advisory_id, advisory in self.package_advisories[package].items()
                if advisory.affects(ordered)
            )
            versions[version] = self.match_sets.setdefault(package, {}).setdefault(
                affected, affected
            )
        return versions[version]

    def closes_exposure(self, package, current, upgrade):
        return bool(
            self._matching_advisories(package, current)
            - self._matching_advisories(package, upgrade)
        )

    def _open(self, deployment, advisory_id, advisory, day):
        episode = Episode(day, day + advisory.grace)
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
        package, version, day = body["package"], body["version"], body["day"]
        if version in self.releases.get(package, {}):
            raise conflict("already_released", "The version has already been released.")

        def apply():
            self.releases[package][version] = day

        return Accepted(201, {"release": body}, apply)

    def _publish(self, _, body):
        advisory_id, package, day = body["advisory_id"], body["package"], body["day"]
        if advisory_id in self.advisories:
            raise conflict("already_exists", "The advisory id already exists.")
        advisory = Advisory.from_publication(body)

        def apply():
            self.advisories[advisory_id] = advisory
            self.package_advisories[package][advisory_id] = advisory
            self.matches.pop(package, None)
            self.match_sets.pop(package, None)
            if self.scan_history is not None:
                return
            for deployment in self.deployments.values():
                version = deployment.packages.get(package)
                if version is not None and advisory.affects(version_order(version)):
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
        packages = {row["package"]: row["version"] for row in body["packages"]}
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
            version not in self.releases.get(package, {})
            for package, version in packages.items()
        ):
            raise conflict(
                "unknown_release", "A scanned package version has not been released."
            )

    def apply_scan(self, deployment, packages, day):
        history = self.scan_history
        transitions = (
            history.setdefault(deployment.deployment_id, {})
            if history is not None
            else None
        )
        for package in deployment.packages.keys() | packages.keys():
            prior_version = deployment.packages.get(package)
            new_version = packages.get(package)
            if prior_version == new_version:
                continue
            if transitions is not None:
                transitions.setdefault(package, []).append((day, new_version))
                continue
            prior = self._matching_advisories(package, prior_version)
            current = self._matching_advisories(package, new_version)
            if prior is current:
                continue
            for advisory_id in prior - current:
                self._close(deployment, advisory_id, self.advisories[advisory_id], day)
            for advisory_id in current - prior:
                self._open(deployment, advisory_id, self.advisories[advisory_id], day)
        deployment.packages = packages
        deployment.last_scan_day = day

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

    def planner_exposures(self, day, eligible):
        for deployment in eligible:
            for advisory_id, episode in deployment.episodes.items():
                advisory = self.advisories[advisory_id]
                package = advisory.record["package"]
                weight = deployment.criticality * advisory.scaled_severity(day)
                if day > episode.fix_by:
                    weight *= 5
                yield {
                    "deployment_id": deployment.deployment_id,
                    "advisory_id": advisory_id,
                    "package": package,
                    "version": deployment.packages[package],
                    "ranges": advisory.record["ranges"],
                    "weight": weight,
                }

    def _plan(self, body, select_upgrades):
        day, slots = body["day"], body["slots"]
        if day in self.plans:
            raise conflict("already_planned", "A plan already exists for this day.")
        weekday = day % 7
        eligible = [dep for dep in self.deployments.values() if weekday in dep.windows]
        upgrades = select_upgrades(
            day=day,
            slots=slots,
            deployments={
                dep.deployment_id: {"windows": dep.windows}
                for dep in self.deployments.values()
            },
            releases={
                package: list(versions) for package, versions in self.releases.items()
            },
            exposures=self.planner_exposures(day, eligible),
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

    def prepare(self, operation, resource_id, body, select_upgrades):
        self.check_day(body["day"])
        if operation == "plan":
            return self._plan(body, select_upgrades)
        return getattr(self, f"_{operation}")(resource_id, body)

    def apply(self, accepted, day):
        accepted.apply()
        self.day = day

    def finish_replay(self):
        """Find the beginning of each exposure still open at the end of the journal."""
        history = self.scan_history
        if history is None:
            return
        self.scan_history = None
        for deployment_id, transitions in history.items():
            deployment = self.deployments[deployment_id]
            for package, version in deployment.packages.items():
                pending = self._matching_advisories(package, version)
                if pending:
                    self._restore_open_episodes(
                        deployment, package, pending, transitions[package]
                    )

    def _restore_open_episodes(self, deployment, package, pending, timeline):
        matching = pending
        since = timeline[-1][0]
        for index in range(len(timeline) - 2, -1, -1):
            earlier_day, earlier_version = timeline[index]
            earlier = self._matching_advisories(package, earlier_version)
            if earlier is not matching:
                opened = pending - earlier
                self._restore_episodes_since(deployment, opened, since)
                pending = pending - opened
                if not pending:
                    return
                matching = earlier
            since = earlier_day
        self._restore_episodes_since(deployment, pending, since)

    def _restore_episodes_since(self, deployment, advisory_ids, since):
        for advisory_id in advisory_ids:
            advisory = self.advisories[advisory_id]
            opened_day = max(since, advisory.record["published_day"])
            self._open(deployment, advisory_id, advisory, opened_day)
