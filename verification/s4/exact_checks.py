"""Run the prescribed isolated suites and offline check on an exact candidate clone."""

import argparse
import json
from pathlib import Path
import re
import subprocess


ACCEPTED_STAGE_3 = "4a9025a06de47c5f092b572c43da5015414e7576"
FROZEN_TREES = (
    "c24a705181879127c734bb65a1bf25f97e51982f",
    "d30d525d8cb2ec07390e1123067038b71590800e",
    "3346d37b788bc49563777c4fd57fb7e9533e443b",
)
MISSING_ROOM = (
    "room.json is missing; open the room in the Band console (Band Desktop: the room's ⋮ menu, Open in Band), "
    "choose ⋮, Download, Download full session, and save the file unchanged as room.json at the repository root"
)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def verify_checkout(repo, revision):
    resolved = git(repo, "rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or resolved != revision:
        raise ValueError(f"expected checkout at {revision}, found {resolved}")
    if git(repo, "status", "--porcelain"):
        raise ValueError("the checkout has changes")
    for stage, wanted in enumerate(FROZEN_TREES, 1):
        actual = git(repo, "rev-parse", f"HEAD:stage-{stage}")
        if wanted != actual:
            raise ValueError(
                f"frozen Stage {stage} tree is {actual}, expected {wanted}"
            )
    changed = git(
        repo,
        "diff",
        "--name-only",
        ACCEPTED_STAGE_3,
        "HEAD",
        "--",
        "README.md",
        "FACTORY.md",
        "LICENSE",
        "mandates/",
    )
    if changed:
        raise ValueError(f"protected project files changed: {changed}")
    print(
        f"PASS exact commit {resolved} repository tree {git(repo, 'rev-parse', 'HEAD^{tree}')} Stage 4 tree {git(repo, 'rev-parse', 'HEAD:stage-4')}",
        flush=True,
    )


def run_harness(materials, *args):
    return subprocess.run(
        [str(materials / ".venv/bin/python"), "-B", "-m", "harness", *map(str, args)],
        cwd=materials,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )


def offline(materials, repo):
    result = run_harness(materials, "check", repo, "--track", "exposure")
    if result.returncode != 1 or result.stdout.splitlines() != [
        MISSING_ROOM,
        "1 problem(s)",
    ]:
        raise ValueError(
            "offline check did not print only the prescribed room message and count"
        )
    print(result.stdout, end="", flush=True)


def isolated(materials, repo, reports, run_id, stages, previous):
    label = "-".join(map(str, stages))
    dest = reports / f"s4-examiner-{run_id}-{label}"
    if dest.exists():
        raise ValueError(f"use a new check output folder: {dest}")
    result = run_harness(
        materials,
        "run",
        "--track",
        "exposure",
        "--mode",
        "isolated",
        "--build",
        repo / "stage-4",
        "--implementation-stage",
        4,
        "--previous-build",
        repo / f"stage-{previous}",
        "--stages",
        *stages,
        "--out",
        dest,
    )
    for line in result.stdout.splitlines():
        verdict = re.match(
            r"\s*(stage [1-4]: \S+|highest contiguous stage: [0-4])(?:\s|$)", line
        )
        if verdict:
            print(verdict.group(1), flush=True)
    report = dest / "report.json"
    if not report.is_file():
        raise ValueError(
            f"isolated suites {label} exited {result.returncode} without a report in {dest}"
        )
    data = json.loads(report.read_text())
    if sorted(data["checks"]) != [str(stage) for stage in stages]:
        raise ValueError(f"isolated report contains unexpected suites: {report}")
    okay = result.returncode == 0
    for stage in stages:
        files = data["checks"][str(stage)]["files"]
        total = sum(file["total"] for file in files.values())
        passed = sum(file["passed"] for file in files.values())
        rate = passed / total if total else 0.0
        okay &= rate >= 0.5 and data["stages"][str(stage)] == "pass"
        print(
            f"stage {stage} file rate {rate:.4f} ({passed}/{total}); {report}",
            flush=True,
        )
    if not okay:
        raise ValueError(
            f"isolated suites {label} did not meet the accepted gate threshold; {report}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--materials", required=True, type=Path)
    parser.add_argument("--reports", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--offline-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+", args.run_id):
        parser.error("run ID must contain only lowercase letters, digits and hyphens")
    repo = args.repo.resolve(strict=True)
    materials = args.materials.resolve(strict=True)
    reports = args.reports.resolve(strict=True)
    verify_checkout(repo, args.revision)
    offline(materials, repo)
    if not args.offline_only:
        failed = []
        for stages, previous in (((1, 4), 3), ((2,), 1), ((3,), 2)):
            try:
                isolated(materials, repo, reports, args.run_id, stages, previous)
            except ValueError as exc:
                failed.append(str(exc))
        if failed:
            raise SystemExit("\n".join(failed))


if __name__ == "__main__":
    main()
