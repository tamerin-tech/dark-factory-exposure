"""Compare Stage 2 checker catches in disposable copies after acceptance."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


CASES = {
    "yank-alias": (
        "core.py",
        'yank = {**release, "day": body["day"]}',
        'yank = {**release, "version": body["version"], "day": body["day"]}',
    ),
    "dashboard-state": (
        "dashboard.js",
        'exposure.exploited ? "exploited" : exposure.overdue ? "overdue" : "open"',
        'exposure.overdue ? "overdue" : exposure.exploited ? "exploited" : "open"',
    ),
}


def run(arguments, started, directory=None):
    remaining = max(0.001, 120 - (time.monotonic() - started))
    return subprocess.run(arguments, cwd=directory, capture_output=True, text=True,
                          timeout=remaining, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-directory", required=True, type=Path)
    parser.add_argument("--previous-stage-directory", required=True, type=Path)
    parser.add_argument("--task-root", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    here = Path(__file__).resolve().parent
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="s2-fault-", dir=args.scratch) as directory:
        for name, (file, original, changed) in CASES.items():
            mutant = Path(directory) / name
            shutil.copytree(args.stage_directory, mutant)
            path = mutant / file
            contents = path.read_text()
            if contents.count(original) != 1:
                raise RuntimeError(f"{name} fault site did not match once")
            path.write_text(contents.replace(original, changed))
            output = args.checks / f"s2-examiner-fault-{args.label}-{name}"
            supplied = run([
                "env", "PYTHONDONTWRITEBYTECODE=1", "PYTEST_ADDOPTS=-pno:cacheprovider",
                sys.executable, "-B", "-m", "harness", "run", "--track", "exposure",
                "--mode", "isolated", "--build", str(mutant), "--implementation-stage", "2",
                "--previous-build", str(args.previous_stage_directory), "--stages", "1", "2",
                "--out", str(output), "--health-timeout", "30",
            ], started, args.task_root)
            report = output / "report.json"
            result = json.loads(report.read_text()) if report.is_file() else {}
            outcomes_by_suite = {
                suite: {key: data.get(key) for key in ("passed", "failed", "errors")}
                for suite, data in result.get("checks", {}).items()
            }
            independent = run([
                sys.executable, "-B", str(here / "run_gate.py"), "--tier", "1",
                "--stage-directory", str(mutant), "--previous-stage-directory",
                str(args.previous_stage_directory),
            ], started)
            errors = "\n".join((independent.stdout, independent.stderr))
            if name == "yank-alias":
                caught = "FAIL: test_04_grouped_slots_yanks_and_inclusive_freezes" in errors
            else:
                caught = ("Stage 2 browser exit 1" in errors and "exploited" in errors and "overdue" in errors)
            row = {
                "fault": name, "independent_status": independent.returncode,
                "independent_caught": caught, "supplied_status": supplied.returncode,
                "supplied_report": str(report), "supplied_suites": outcomes_by_suite,
                "supplied_caught": any(item["failed"] for item in outcomes_by_suite.values()),
            }
            outcomes.append(row)
            print(json.dumps(row, sort_keys=True), flush=True)
    elapsed = time.monotonic() - started
    print(f"Fault-seeding wall seconds: {elapsed:.3f} of 120", flush=True)
    good = all(row["independent_caught"] and set(row["supplied_suites"]) == {"1", "2"}
               for row in outcomes)
    return int(not good or elapsed > 120)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(type(error).__name__, file=sys.stderr, flush=True)
        raise SystemExit(1) from None
