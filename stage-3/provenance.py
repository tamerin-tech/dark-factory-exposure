"""Find installed top-level packages that reach each package via requirements."""

import json
from collections import defaultdict
from functools import lru_cache

from validation import canonical_version, json_text

Package = tuple[str, str]


@lru_cache(maxsize=8192)
def required_packages(encoded):
    return tuple(requirement["package"] for requirement in json.loads(encoded))


def top_level_sources(installations):
    installed = {
        (ecosystem, package): requirements
        for ecosystem, package, requirements in installations
    }
    edges = {
        key: [
            (key[0], dependency)
            for dependency in required_packages(requirements)
            if (key[0], dependency) in installed
        ]
        for key, requirements in installed.items()
    }
    dependents = {
        dependency for requirements in edges.values() for dependency in requirements
    }
    sources: dict[Package, list[str]] = {key: [] for key in installed}
    for root in sorted(installed.keys() - dependents):
        pending, visited = [root], set()
        while pending:
            package = pending.pop()
            if package in visited:
                continue
            visited.add(package)
            sources[package].append(root[1])
            pending.extend(edges[package])
    return sources


def current_sources(db, deployment_ids):
    if (
        not deployment_ids
        or db.execute(
            "SELECT 1 FROM releases WHERE requires <> '[]' LIMIT 1"
        ).fetchone()
        is None
    ):
        return {}
    placeholders = ",".join("?" for _ in deployment_ids)
    installations: defaultdict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for deployment, ecosystem, package, requires in db.execute(
        f"""SELECT i.deployment_id, i.ecosystem, i.package, r.requires
            FROM running AS i JOIN releases AS r USING (ecosystem, package, version_identity)
            WHERE i.deployment_id IN ({placeholders})""",
        tuple(deployment_ids),
    ):
        installations[deployment].append((ecosystem, package, requires))
    return {
        deployment: top_level_sources(rows)
        for deployment, rows in installations.items()
    }


def historical_sources(db, packages_by_deployment):
    if not packages_by_deployment:
        return {}
    keys_by_deployment = {
        deployment: [
            (ecosystem, package, canonical_version(ecosystem, version))
            for (ecosystem, package), version in packages.items()
        ]
        for deployment, packages in packages_by_deployment.items()
    }
    keys = {key for packages in keys_by_deployment.values() for key in packages}
    requirements = {
        (ecosystem, package, identity): requires
        for ecosystem, package, identity, requires in db.execute(
            """SELECT r.ecosystem, r.package, r.version_identity, r.requires
               FROM json_each(?) AS installed CROSS JOIN releases AS r
               ON (r.ecosystem, r.package, r.version_identity) =
                  (installed.value ->> 0, installed.value ->> 1, installed.value ->> 2)
               WHERE r.requires <> '[]'""",
            (json_text(tuple(keys)),),
        )
    }
    if not requirements:
        return {}
    return {
        deployment: top_level_sources(
            (
                ecosystem,
                package,
                requirements.get((ecosystem, package, identity), "[]"),
            )
            for ecosystem, package, identity in packages
        )
        for deployment, packages in keys_by_deployment.items()
    }
