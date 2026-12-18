"""Compare independent checks and supplied suites on four benign Stage 3 defects."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import TimeoutError as BrowserTimeout, sync_playwright

from browser_history import history_flow
from cases import ancestry, history, requirement_schema, s1, seed_history
from run_gate import service


def historical_dashboard(http, folder):
    seed_history(http)
    with sync_playwright() as agent:
        browser = agent.chromium.launch()
        try:
            history_flow(
                browser, f"http://{http.hostname}:{http.port}", http, folder, 1440, 900
            )
        finally:
            browser.close()


FAULTS = (
    (
        "requirements-limit",
        "validation.py",
        'array(requirements, "requires", 0, 10)',
        'array(requirements, "requires", 0, 11)',
        requirement_schema,
    ),
    (
        "transitive-ancestry",
        "provenance.py",
        "pending.extend(edges[package])",
        "pending.extend(())",
        ancestry,
    ),
    (
        "history-ceiling",
        "historical.py",
        "floor <= requested <= current",
        "floor <= requested < current",
        history,
    ),
    (
        "dashboard-history-filter",
        "dashboard.js",
        '  if (asOf !== "") query.set("as_of", asOf);',
        "",
        historical_dashboard,
    ),
)


def marker(stage2, stage1, materials, build, reports, first):
    outcome = {}
    tool_errors = False
    for index, (previous, suites) in enumerate(
        ((stage2, ("1", "3")), (stage1, ("2",)))
    ):
        folder = reports / f"s3-examiner-{first + index}"
        if folder.exists():
            raise ValueError("fault harness output must be new")
        process = subprocess.run(
            [
                str(materials / ".venv/bin/python"),
                "-m",
                "harness",
                "run",
                "--track",
                "exposure",
                "--mode",
                "isolated",
                "--build",
                str(build),
                "--previous-build",
                str(previous),
                "--implementation-stage",
                "3",
                "--stages",
                *suites,
                "--out",
                str(folder),
            ],
            cwd=materials,
            check=False,
        )
        file = folder / "report.json"
        if not file.is_file():
            tool_errors = True
            print(
                f"fault supplied checker exited {process.returncode} without report",
                flush=True,
            )
            continue
        checks = json.loads(file.read_text(encoding="utf-8"))["checks"]
        for stage, entry in checks.items():
            outcome[stage] = f"{entry['passed']}/{entry['collected']}"
    return outcome, tool_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "stage2", "stage1", "scratch", "materials", "reports"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    missing = False
    for index, (label, file_name, before, after, probe) in enumerate(FAULTS):
        tag = f"exposure-examiner:s3-fault-{label}"
        with tempfile.TemporaryDirectory(dir=args.scratch, prefix="s3-fault-") as area:
            folder = Path(area)
            candidate = folder / "stage-3"
            shutil.copytree(
                args.source,
                candidate,
                ignore=shutil.ignore_patterns(".*_cache", "__pycache__"),
            )
            path = candidate / file_name
            content = path.read_text(encoding="utf-8")
            if content.count(before) != 1:
                raise ValueError(
                    f"{label} fault must replace exactly one source fragment"
                )
            path.write_text(content.replace(before, after), encoding="utf-8")
            built = subprocess.run(
                ["docker", "build", "-t", tag, str(candidate)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if built.returncode:
                print(
                    f"{label} throwaway image build exited {built.returncode}",
                    flush=True,
                )
                missing = True
                continue
            try:
                with service(tag, "optimized") as (_, _, http):
                    try:
                        if probe is historical_dashboard:
                            probe(http, folder)
                        else:
                            probe(http)
                    except (AssertionError, BrowserTimeout) as error:
                        print(
                            s1.redacted(f"{label} independent caught: {error}"),
                            flush=True,
                        )
                    else:
                        print(f"{label} independent missed", flush=True)
                observed, failed = marker(
                    args.stage2,
                    args.stage1,
                    args.materials,
                    candidate,
                    args.reports,
                    4 + 2 * index,
                )
                missing |= failed
                result = ", ".join(
                    f"stage {stage}: {count}"
                    for stage, count in sorted(observed.items())
                )
                print(f"{label} supplied {result}", flush=True)
            finally:
                subprocess.run(
                    ["docker", "image", "rm", tag],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
    return int(missing)


if __name__ == "__main__":
    raise SystemExit(main())
