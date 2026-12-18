"""Small exhaustive plan oracle derived from Stage 3 final-state rules."""

from dataclasses import dataclass
from itertools import product

from cases import release, requirement, s1, s2


def rank(eco, version):
    """Order simple numeric fixture releases and the explicit fixture aliases."""
    if eco == "heron":
        epoch, separator, release_text = version.partition("!")
        if not separator:
            epoch, release_text = "0", epoch
        numbers = tuple(map(int, release_text.split(".")))
        return int(epoch), (*numbers, *([0] * (5 - len(numbers))))
    if eco == "wren":
        version = version.split("+", 1)[0]
    return tuple(map(int, version.split(".")))


def inside(eco, version, limits):
    at = rank(eco, version)
    low, high = limits["introduced"], limits["fixed"]
    return (low is None or rank(eco, low) <= at) and (
        high is None or at < rank(eco, high)
    )


@dataclass(frozen=True)
class Record:
    version: str
    demands: tuple[dict, ...]


@dataclass(frozen=True)
class Advisory:
    key: tuple[str, str]
    limits: dict


class Fleet:
    def __init__(self, http, count=2):
        self.http = http
        self.seed = s1.reset_body(deployments=count)
        http.reset(self.seed)
        self.catalog = {}
        self.frozen = {}
        self.yanked = set()
        self.inventory = {row["deployment_id"]: {} for row in self.seed["deployments"]}
        self.advisories = []

    def add(self, eco, package, version, demands=()):
        release(self.http, eco, package, version, list(demands))
        self.catalog.setdefault((eco, package), {})[rank(eco, version)] = Record(
            version, tuple(demands)
        )

    def install(self, deploy, packages):
        self.inventory[deploy] = {
            (eco, package): version for eco, package, version in packages
        }
        s2.scan(
            self.http,
            deploy,
            [s2.installed(package, version, eco) for eco, package, version in packages],
        )

    def flag_range(self, identity, eco, package, fixed, *, severity=90):
        body = s2.publication(
            identity, eco, None, fixed, package=package, severity=severity
        )
        s2.disclose(self.http, body)
        self.advisories.append(Advisory((eco, package), body["ranges"][0]))

    def freeze(self, deploy, low, high, who="ops"):
        s2.freeze(self.http, who, deploy, low, high, 0)
        self.frozen.setdefault(deploy, []).append((low, high))

    def yank(self, eco, package, version, equivalent=None):
        s2.yank(self.http, eco, equivalent or version, version, package=package)
        self.yanked.add((eco, package, rank(eco, version)))

    def windowed(self, deploy, day):
        definition = next(
            item for item in self.seed["deployments"] if item["deployment_id"] == deploy
        )
        return day % 7 in definition["windows"] and not any(
            start <= day <= end for start, end in self.frozen.get(deploy, ())
        )

    def targets(self, key, running):
        eco, package = key
        return [
            release.version
            for candidate, release in self.catalog[key].items()
            if candidate > rank(eco, running)
            and (eco, package, candidate) not in self.yanked
        ]

    def final_state_holds(self, deploy, proposed):
        final = {**self.inventory[deploy], **proposed}
        for owner, version in final.items():
            eco, _name = owner
            source = self.catalog[owner][rank(eco, version)]
            for req in source.demands:
                target = eco, req["package"]
                if owner not in proposed and target not in proposed:
                    continue
                if target not in final or not inside(eco, final[target], req["range"]):
                    return False
        return True

    def closes(self, deploy, extras):
        running = self.inventory[deploy]
        return any(
            advice.key in extras
            and inside(advice.key[0], running[advice.key], advice.limits)
            and not inside(advice.key[0], extras[advice.key], advice.limits)
            for advice in self.advisories
        )

    @staticmethod
    def cost(plan):
        plain = 0
        grouped = set()
        for choices in plan.values():
            for (eco, package), spelling in choices.items():
                if eco == "plain":
                    plain += 1
                else:
                    grouped.add((eco, package, rank(eco, spelling)))
        return plain + len(grouped)

    def residual(self, deploy, proposed, slots):
        used = proposed[deploy]
        domains = {
            key: [None, *self.targets(key, running)]
            for key, running in self.inventory[deploy].items()
            if key not in used
        }
        for combination in product(*domains.values()):
            extra = {
                key: choice
                for key, choice in zip(domains, combination, strict=True)
                if choice is not None
            }
            if not self.closes(deploy, extra):
                continue
            union = {**used, **extra}
            if self.cost(
                {**proposed, deploy: union}
            ) <= slots and self.final_state_holds(deploy, union):
                return extra
        return None

    def verify(self, day, slots):
        actual = s2.plan(self.http, day, slots)
        proposed = {deploy: {} for deploy in self.inventory}
        for upgrade in actual:
            deploy, eco, package = s2.pair(upgrade)
            key = eco, package
            s1.require(
                deploy in proposed and self.windowed(deploy, day),
                "upgrade for unknown, frozen or unwindowed deployment",
            )
            s1.require(
                key in self.inventory[deploy],
                "upgrade tries to install a missing package",
            )
            s1.require(key not in proposed[deploy], "duplicate selected upgrade")
            spelling = upgrade["version"]
            s1.require(
                spelling in self.targets(key, self.inventory[deploy][key]),
                "upgrade is not an exact newer, unyanked released target",
            )
            proposed[deploy][key] = spelling
        cost = self.cost(proposed)
        s1.require(cost <= slots, "dependency plan exceeds slot budget")
        for deploy, choices in proposed.items():
            s1.require(
                self.final_state_holds(deploy, choices),
                f"final dependency constraint broken for {deploy}",
            )
            if cost < slots and self.windowed(deploy, day):
                more = self.residual(deploy, proposed, slots)
                s1.require(
                    more is None,
                    f"underfilled dependency plan leaves legal bundle {more} on {deploy}",
                )
        return proposed

    def unchanged(self):
        for deploy, expected in self.inventory.items():
            path = f"/deployments/{deploy}"
            current = s1.good(self.http.get(path, "ops"), 200, "deployment after plan")
            packages = [
                s2.installed(package, version, eco)
                for (eco, package), version in sorted(expected.items())
            ]
            s1.named(
                current["deployment"]["packages"], packages, "planning does not install"
            )


def simultaneous(http):
    fleet = Fleet(http)
    eco = "plain"
    fleet.add(eco, "libz", "1.0.0")
    fleet.add(eco, "libz", "1.1.0")
    fleet.add(eco, "libz", "2.0.0")
    for package in ("api", "worker"):
        fleet.add(eco, package, "1.0.0", [requirement("libz", None, "1.1.0")])
    fleet.add(eco, "api", "2.0.0", [requirement("libz", "1.1.0")])
    fleet.add(eco, "worker", "2.0.0", [requirement("libz", "1.1.0", "2.0.0")])
    fleet.install(
        "D1", [(eco, package, "1.0.0") for package in ("libz", "api", "worker")]
    )
    fleet.flag_range("LIB", eco, "libz", "1.1.0")
    s1.equal(fleet.verify(0, 2)["D1"], {}, "no co-upgrade fits with two slots")
    s1.equal(
        fleet.verify(1, 3)["D1"],
        {
            ("plain", "libz"): "1.1.0",
            ("plain", "api"): "2.0.0",
            ("plain", "worker"): "2.0.0",
        },
        "all three simultaneous repairs",
    )
    fleet.unchanged()


def cycles_and_groups(http, *, baseline=False):
    fleet = Fleet(http)
    eco = "heron"
    for here, companion in (("a", "b"), ("b", "a")):
        fleet.add(eco, here, "1", [requirement(companion, None, "2")])
        fleet.add(eco, here, "2.0", [requirement(companion, "0!2.0.0", "3")])
        fleet.add(eco, here, "3", [requirement(companion, "3")])
    fleet.add(eco, "unrelated", "1.0", [requirement("absent")])
    fleet.yank(eco, "a", "3")
    fleet.yank(eco, "b", "1", equivalent="0!1.0.0")
    fleet.install("D1", [(eco, item, "1.0") for item in ("a", "b", "unrelated")])
    fleet.install("D2", [(eco, item, "0!1") for item in ("a", "b")])
    fleet.flag_range("CYCLIC", eco, "a", "2")
    fleet.freeze("D2", 0, 0, "team2")
    expected = {(eco, "a"): "2.0", (eco, "b"): "2.0"}
    s1.equal(
        fleet.verify(0, 2), {"D1": expected, "D2": {}}, "same-day frozen cycle excluded"
    )
    shared = fleet.verify(1, 3)
    s1.equal(
        shared,
        {"D1": expected, "D2": expected},
        "legal residual set shares both previously paid target groups",
    )
    if baseline:
        s1.equal(
            fleet.verify(2, 2),
            shared,
            "baseline walks again when every added pair reuses paid slots",
        )
    fleet.unchanged()


def baseline_rewalk(http):
    eco = "plain"
    fleet = Fleet(http)
    fleet.add(eco, "a", "1.0.0")
    fleet.add(eco, "a", "2.0.0", [requirement("b", "2.0.0")])
    fleet.add(eco, "a", "3.0.0", [requirement("b", "2.0.0")])
    fleet.add(eco, "b", "1.0.0")
    fleet.add(eco, "b", "2.0.0")
    fleet.install("D1", [(eco, item, "1.0.0") for item in ("a", "b")])
    fleet.flag_range("HIGH", eco, "a", "2.0.0")
    fleet.flag_range("LOW", eco, "b", "2.0.0", severity=60)
    actual = fleet.verify(0, 3)
    s1.equal(
        actual["D1"],
        {(eco, "a"): "2.0.0", (eco, "b"): "2.0.0"},
        "baseline revisits higher-weight exposure and picks oldest legal",
    )


def baseline_minimum_bundle(http):
    fleet = Fleet(http)
    eco = "plain"
    fleet.add(eco, "a", "1.0.0", [requirement("b", None, "2.0.0")])
    fleet.add(eco, "a", "2.0.0", [requirement("b", "2.0.0"), requirement("c", "2.0.0")])
    fleet.add(eco, "a", "3.0.0", [requirement("b", "2.0.0")])
    for package in ("b", "c"):
        for version in ("1.0.0", "2.0.0"):
            fleet.add(eco, package, version)
    fleet.install("D1", [(eco, item, "1.0.0") for item in ("a", "b", "c")])
    fleet.flag_range("BUNDLE", eco, "a", "2.0.0")
    actual = fleet.verify(0, 3)
    s1.equal(
        actual["D1"],
        {(eco, "a"): "3.0.0", (eco, "b"): "2.0.0"},
        "baseline minimizes upgrades when no single closing move works",
    )


GROUPS = (simultaneous, cycles_and_groups)
BASELINE = (simultaneous, baseline_rewalk, baseline_minimum_bundle)
