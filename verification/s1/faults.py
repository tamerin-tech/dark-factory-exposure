"""Compare supplied and independent catches for two Stage 1 faults after acceptance."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


MUTATIONS = {
    "inclusive-deadline": (
        '"overdue": day > deadline,',
        '"overdue": day >= deadline,',
        "test_02_exposure_lifecycle_and_risk_recomputation",
    ),
    "inclusive-cursor": (
        "bisect_right(advisory_ids, cursor_advisory)",
        "bisect_right(advisory_ids, cursor_advisory) - int(cursor_advisory in opened)",
        "test_06_paging_filter_and_order",
    ),
}


def remaining(started):
    return max(0.001, 120 - (time.monotonic() - started))


def run(args, started, directory=None):
    return subprocess.run(args, cwd=directory, capture_output=True, text=True,
                          timeout=remaining(started), check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-directory", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--checks", required=True, type=Path)
    parser.add_argument("--task-root", required=True, type=Path)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    here = Path(__file__).resolve().parent
    rows = []
    with tempfile.TemporaryDirectory(prefix="s1-fault-", dir=args.scratch) as directory:
        for name, (original, mutant, expecting) in MUTATIONS.items():
            stage = Path(directory) / name
            shutil.copytree(args.stage_directory, stage)
            source = stage / "core.py"
            contents = source.read_text()
            if contents.count(original) != 1:
                raise RuntimeError(f"{name}: the fault site does not occur exactly once")
            source.write_text(contents.replace(original, mutant))
            output = args.checks / f"s1-examiner-fault-{args.label}-{name}"
            supplied = run([
                "env", "PYTHONDONTWRITEBYTECODE=1", "PYTEST_ADDOPTS=-pno:cacheprovider",
                sys.executable, "-B", "-m", "harness", "run", "--track", "exposure",
                "--mode", "isolated", "--build", str(stage), "--implementation-stage", "1",
                "--stages", "1", "--out", str(output), "--health-timeout", "30",
            ], started, args.task_root)
            path = output / "report.json"
            report = json.loads(path.read_text()) if path.is_file() else {}
            suite = report.get("checks", {}).get("1", {})
            independent = run([
                sys.executable, "-B", str(here / "container_gate.py"), "--tier", "1",
                "--stage-directory", str(stage), "--probe-python", "python",
            ], started)
            failures = [
                line for line in independent.stdout.splitlines() + independent.stderr.splitlines()
                if line.startswith(("FAIL: test_", "ERROR: test_"))
            ]
            row = {
                "fault": name,
                "supplied_status": supplied.returncode,
                "supplied_results": {key: suite.get(key) for key in ("passed", "failed", "errors")},
                "supplied_caught": bool(suite.get("failed")),
                "supplied_report": str(path),
                "independent_status": independent.returncode,
                "independent_caught": any(expecting in line for line in failures),
                "independent_failures": failures,
            }
            rows.append(row)
            print(json.dumps(row, sort_keys=True), flush=True)
    length = time.monotonic() - started
    print(f"Fault-seeding wall seconds: {length:.3f} of 120", flush=True)
    valid = all(row["independent_caught"] and row["supplied_results"]["passed"] is not None
                and row["supplied_results"]["errors"] == 0 for row in rows)
    return int(not valid or length > 120)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(type(exc).__name__, file=sys.stderr, flush=True)
        raise SystemExit(1) from None
