"""Compare the independent and supplied checks on four benign service mutations."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from contract import header_bounds, lifecycle, paging, redacted
from run_gate import service


FAULTS = (
    ("due-boundary", "store.py", "AND fix_by < :day", "AND fix_by <= :day", lifecycle),
    ("key-boundary", "app.py", "len(keys[0]) <= 200", "len(keys[0]) <= 199", header_bounds),
    ("slots-boundary", "validation.py", 'body["slots"], "slots", 0, 1_000', 'body["slots"], "slots", 1, 1_000', lifecycle),
    ("cursor-boundary", "store.py", "(e.deployment_id, e.advisory_id) > (?, ?)", "(e.deployment_id, e.advisory_id) >= (?, ?)", paging),
)


def run_faults(source, scratch, materials, output):
    """Use a disposable copy for each mutation. Keep harness reports for comparison."""
    failed_to_run = False
    for number, (label, file_name, original, changed, probed) in enumerate(FAULTS, 3):
        harness_report = output / f"s1-examiner-{number}"
        if harness_report.exists():
            raise ValueError(f"existing harness folder for {label}")
        image = f"exposure-examiner:s1-fault-{label}"
        with tempfile.TemporaryDirectory(dir=scratch, prefix="s1-fault-") as folder:
            target = Path(folder) / "stage-1"
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(".*_cache", "__pycache__"))
            path = target / file_name
            text = path.read_text(encoding="utf-8")
            if text.count(original) != 1:
                raise ValueError(f"{label} does not match exactly one candidate line")
            path.write_text(text.replace(original, changed), encoding="utf-8")
            built = subprocess.run(
                ["docker", "build", "-t", image, str(target)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if built.returncode:
                print(f"{label} could not build its own image", flush=True)
                failed_to_run = True
                continue
            try:
                with service(image, "optimized") as (_, _, http):
                    try:
                        probed(http)
                    except AssertionError as error:
                        print(redacted(f"{label} independent caught: {error}"), flush=True)
                    else:
                        print(f"{label} independent missed", flush=True)
                result = subprocess.run(
                    [
                        str(materials / ".venv/bin/python"), "-m", "harness", "run",
                        "--track", "exposure", "--mode", "isolated", "--build", str(target),
                        "--implementation-stage", "1", "--stages", "1",
                        "--out", str(harness_report),
                    ],
                    cwd=materials,
                    check=False,
                )
                report_file = harness_report / "report.json"
                if not report_file.is_file():
                    failed_to_run = True
                    print(f"{label} supplied checker did not produce a report", flush=True)
                    continue
                report = json.loads(report_file.read_text(encoding="utf-8"))
                suite = report["checks"]["1"]
                print(
                    f"{label} supplied passed {suite['passed']}/{suite['collected']} "
                    f"(exit {result.returncode})",
                    flush=True,
                )
            finally:
                subprocess.run(
                    ["docker", "image", "rm", image],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
    return int(failed_to_run)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "scratch", "materials", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    return run_faults(args.source, args.scratch, args.materials, args.output)


if __name__ == "__main__":
    sys.exit(main())
