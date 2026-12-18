"""Compare independent and supplied Stage 2 checks on four benign boundary faults."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import TimeoutError as BrowserTimeout, sync_playwright

from api import grouped_baseline, s1, version_order, write_scopes
from dashboard import dashboard_states, prepare
from run_gate import service


def row_limit(http, folder):
    prepare(http)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            dashboard_states(
                browser, f"http://{http.hostname}:{http.port}", http, folder, 1440, 900
            )
        finally:
            browser.close()


FAULTS = (
    (
        "heron-padding",
        "versioning.py",
        "values + (0,) * (5 - len(values)),",
        "values,",
        version_order,
    ),
    (
        "yank-spelling",
        "store.py",
        '"ecosystem": key[0], "version": row["version"]',
        '"ecosystem": key[0], "version": body["version"]',
        write_scopes,
    ),
    (
        "freeze-until",
        "planner.py",
        "start <= date <= end for start, end in freezes",
        "start <= date < end for start, end in freezes",
        grouped_baseline,
    ),
    (
        "dashboard-limit",
        "dashboard.js",
        "page.exposures.slice(0, 50)",
        "page.exposures.slice(0, 49)",
        row_limit,
    ),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "previous", "scratch", "materials", "output"):
        parser.add_argument(argument, type=Path)
    options = parser.parse_args()
    missed_runs = False
    for index, (label, file_name, original, change, probe) in enumerate(FAULTS, 3):
        out = options.output / f"s2-examiner-{index}"
        if out.exists():
            raise ValueError(f"existing harness folder for {label}")
        tag = f"exposure-examiner:s2-fault-{label}"
        with tempfile.TemporaryDirectory(
            dir=options.scratch, prefix="s2-fault-"
        ) as work:
            root = Path(work)
            tree = root / "stage-2"
            shutil.copytree(
                options.source,
                tree,
                ignore=shutil.ignore_patterns(".*_cache", "__pycache__"),
            )
            file = tree / file_name
            source = file.read_text(encoding="utf-8")
            if source.count(original) != 1:
                raise ValueError(
                    f"mutation {label} does not match exactly one candidate location"
                )
            file.write_text(source.replace(original, change), encoding="utf-8")
            build = subprocess.run(
                ["docker", "build", "-t", tag, str(tree)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if build.returncode:
                missed_runs = True
                print(f"{label} image build had exit {build.returncode}", flush=True)
                continue
            try:
                with service(tag, "optimized") as (_, _, http):
                    try:
                        if probe is row_limit:
                            probe(http, root)
                        else:
                            probe(http)
                    except (AssertionError, BrowserTimeout) as error:
                        print(
                            s1.redacted(f"{label} independent caught: {error}"),
                            flush=True,
                        )
                    else:
                        print(f"{label} independent missed", flush=True)
                run = subprocess.run(
                    [
                        str(options.materials / ".venv/bin/python"),
                        "-m",
                        "harness",
                        "run",
                        "--track",
                        "exposure",
                        "--mode",
                        "isolated",
                        "--build",
                        str(tree),
                        "--previous-build",
                        str(options.previous),
                        "--implementation-stage",
                        "2",
                        "--stages",
                        "1",
                        "2",
                        "--out",
                        str(out),
                    ],
                    cwd=options.materials,
                    check=False,
                )
                report = out / "report.json"
                if not report.is_file():
                    missed_runs = True
                    print(f"{label} supplied checker produced no report", flush=True)
                    continue
                checks = json.loads(report.read_text(encoding="utf-8"))["checks"]
                totals = [
                    f"stage {number}: {result['passed']}/{result['collected']}"
                    for number, result in sorted(checks.items())
                ]
                print(
                    f"{label} supplied {', '.join(totals)} (exit {run.returncode})",
                    flush=True,
                )
            finally:
                subprocess.run(
                    ["docker", "image", "rm", tag],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
    return int(missed_runs)


if __name__ == "__main__":
    raise SystemExit(main())
