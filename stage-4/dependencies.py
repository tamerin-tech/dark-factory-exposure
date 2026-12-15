"""Dependency metadata and top-level attribution for an installed package map."""

from typing import NamedTuple

from versions import version_key


class Requirement(NamedTuple):
    package: tuple[str, str]
    introduced: tuple | None
    fixed: tuple | None

    def holds(self, version):
        return (
            version is not None
            and (self.introduced is None or self.introduced <= version)
            and (self.fixed is None or version < self.fixed)
        )


class RequirementIndex:
    """Parse ranges once per release in a plan, including installed yanked releases."""

    def __init__(self, release_requirements):
        self._raw = release_requirements
        self._compiled: dict[tuple, tuple[Requirement, ...]] = {}

    def for_release(self, package, version):
        identifier = (*package, version)
        if identifier not in self._compiled:
            self._compiled[identifier] = tuple(
                self._parse(package[0], item) for item in self._raw.get(identifier, ())
            )
        return self._compiled[identifier]

    @staticmethod
    def _parse(ecosystem, item):
        introduced = item["range"]["introduced"]
        fixed = item["range"]["fixed"]
        return Requirement(
            (ecosystem, item["package"]),
            None if introduced is None else version_key(ecosystem, introduced),
            None if fixed is None else version_key(ecosystem, fixed),
        )


def via_by_package(packages, release_requirements):
    """Map installed packages to the top-level names that reach them."""
    roots = set(packages)
    edges: dict[tuple[str, str], list[tuple[str, str]]] = {}
    via: dict[tuple[str, str], list[str]] = {package: [] for package in packages}
    for package, text in packages.items():
        ecosystem = package[0]
        release = (*package, version_key(ecosystem, text))
        targets = [
            (ecosystem, item["package"])
            for item in release_requirements.get(release, ())
        ]
        edges[package] = [target for target in targets if target in packages]
        roots.difference_update(edges[package])

    for root in sorted(roots):
        remaining = [root]
        visited = {root}
        while remaining:
            package = remaining.pop()
            via[package].append(root[1])
            for target in edges[package]:
                if target not in visited:
                    visited.add(target)
                    remaining.append(target)
    return via
