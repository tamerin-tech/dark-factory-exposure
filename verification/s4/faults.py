"""Compare the independent and supplied checks after Stage 4 acceptance."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from probes import revised_history, s1, temporal_fixture
from browser_knowledge import knowledge_flow
from exact_checks import run_harness
from playwright.sync_api import TimeoutError as BrowserTimeout, sync_playwright
from run_gate import service


def dashboard_knowledge(http, folder):
    events = temporal_fixture(http)
    with sync_playwright() as agent:
        browser = agent.chromium.launch()
        try:
            knowledge_flow(
                browser,
                f"http://{http.hostname}:{http.port}",
                events,
                folder,
                1440,
                900,
            )
        finally:
            browser.close()


FAULTS = (
    (
        "late-scan-bound",
        "app.py",
        "max(current - 14, timeline.scan_floor(db))",
        "max(current - 13, timeline.scan_floor(db))",
    ),
    (
        "knowledge-cutoff",
        "timeline.py",
        "(length(day), day) > (length(:known), :known)",
        "(length(day), day) >= (length(:known), :known)",
    ),
    (
        "acceptance-maximum",
        "historical.py",
        "ORDER BY length(until_day) DESC, until_day DESC LIMIT 1) AS accepted_until",
        "ORDER BY length(until_day) ASC, until_day ASC LIMIT 1) AS accepted_until",
    ),
    (
        "dashboard-knowledge",
        "dashboard.js",
        "historyParams(query, view)}`;",
        'historyParams(query, { ...view, known: "" })}`;',
    ),
)


def supplied(repo, candidate, materials, reports, run_id, fault):
    outcome = {}
    for stages, previous in (((1, 4), 3), ((2,), 1), ((3,), 2)):
        label = "-".join(map(str, stages))
        destination = reports / f"s4-examiner-fault-{run_id}-{fault}-{label}"
        if destination.exists():
            raise ValueError(f"fault output already exists: {destination}")
        process = run_harness(
            materials,
            "run",
            "--track",
            "exposure",
            "--mode",
            "isolated",
            "--build",
            candidate,
            "--implementation-stage",
            4,
            "--previous-build",
            repo / f"stage-{previous}",
            "--stages",
            *stages,
            "--out",
            destination,
        )
        report = destination / "report.json"
        if not report.is_file():
            raise RuntimeError(
                f"isolated {label} tool exited {process.returncode} without {report}"
            )
        loaded = json.loads(report.read_text())["checks"]
        s1.equal(
            sorted(loaded), [str(stage) for stage in stages], "supplied fault suites"
        )
        for stage, checks in loaded.items():
            counted = checks["files"].values()
            outcome[stage] = (
                sum(file["passed"] for file in counted),
                sum(file["total"] for file in counted),
            )
    return outcome


def measure(repo, scratch, materials, reports, run_id):
    faults_with_errors = 0
    for label, file, before, after in FAULTS:
        tag = f"exposure-examiner:s4-fault-{run_id}-{label}"
        created_image = False
        try:
            with TemporaryDirectory(dir=scratch, prefix="s4-fault-") as area:
                folder = Path(area)
                candidate = folder / "stage-4"
                shutil.copytree(
                    repo / "stage-4",
                    candidate,
                    ignore=shutil.ignore_patterns(".*_cache", "__pycache__"),
                )
                path = candidate / file
                source = path.read_text()
                s1.equal(source.count(before), 1, f"{label} mutation location count")
                path.write_text(source.replace(before, after))
                subprocess.run(
                    ["docker", "build", "-q", "-t", tag, str(candidate)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
                created_image = True
                with service(tag, "optimized") as (_, _, http):
                    try:
                        if label == "dashboard-knowledge":
                            dashboard_knowledge(http, folder)
                        else:
                            revised_history(http)
                    except (AssertionError, BrowserTimeout) as error:
                        print(
                            s1.redacted(f"{label} independent caught: {error}"),
                            flush=True,
                        )
                    else:
                        print(f"{label} independent missed", flush=True)
                outcome = supplied(repo, candidate, materials, reports, run_id, label)
                results = ", ".join(
                    f"stage {stage}: {passed}/{total}"
                    for stage, (passed, total) in sorted(outcome.items())
                )
                print(f"{label} supplied {results}", flush=True)
        except Exception as error:
            print(s1.redacted(f"{label} comparison error: {error}"), flush=True)
            faults_with_errors += 1
        finally:
            if created_image:
                subprocess.run(
                    ["docker", "image", "rm", tag],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
    return int(bool(faults_with_errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "scratch", "materials", "reports"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+", args.run_id):
        parser.error("run ID must contain only lowercase letters, digits and hyphens")
    return measure(
        *(
            path.resolve(strict=True)
            for path in (args.repo, args.scratch, args.materials, args.reports)
        ),
        args.run_id,
    )


if __name__ == "__main__":
    raise SystemExit(main())
