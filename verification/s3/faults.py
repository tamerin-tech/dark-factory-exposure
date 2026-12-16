"""Compare supplied and independent Stage 3 catches on disposable builds."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


CASES = {
    "empty-provenance": (
        'result["via"] = via[ecosystem, package]',
        'result["via"] = []',
        "test_02_via_uses_installed_edges_and_versions_even_when_unsatisfied",
    ),
    "due-day-overdue": (
        '"overdue": day > deadline,\n        }',
        '"overdue": day >= deadline,\n        }',
        "test_07_end_of_day_history_is_exact",
    ),
}


def run(arguments, root, started):
    remaining = max(0.001, 120 - (time.monotonic() - started))
    return subprocess.run(
        [sys.executable, "-B", *arguments],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=remaining,
        check=False,
    )


def supplied_checks(mutant, args, name, started):
    counts = {}
    for stages, previous in ((("1", "3"), "stage-2"), (("2",), "stage-1")):
        label = "-".join(stages)
        output = args.checks / f"s3-examiner-fault-{args.label}-{name}-{label}"
        result = run(
            [
                "-m",
                "harness",
                "run",
                "--track",
                "exposure",
                "--mode",
                "isolated",
                "--build",
                str(mutant),
                "--implementation-stage",
                "3",
                "--previous-build",
                str(args.clone / previous),
                "--stages",
                *stages,
                "--out",
                str(output),
            ],
            args.task_root,
            started,
        )
        report = output / "report.json"
        if not report.is_file():
            raise RuntimeError(
                f"{name} suites {label} produced no report, exit {result.returncode}"
            )
        suites = json.loads(report.read_text())["checks"]
        if set(suites) != set(stages):
            raise RuntimeError(f"{name} suites {label} reported {sorted(suites)}")
        for suite, checks in suites.items():
            counts[suite] = {key: checks[key] for key in ("passed", "failed", "errors")}
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("clone", "task-root", "scratch", "checks"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    caught = []
    runner = args.clone / "verification/s3/run_gate.py"
    with tempfile.TemporaryDirectory(prefix="s3-fault-", dir=args.scratch) as directory:
        for name, (original, changed, check) in CASES.items():
            mutant = Path(directory) / name
            shutil.copytree(args.clone / "stage-3", mutant)
            path = mutant / "core.py"
            source = path.read_text()
            if source.count(original) != 1:
                raise RuntimeError(f"{name} fault site did not match once")
            path.write_text(source.replace(original, changed))
            supplied = supplied_checks(mutant, args, name, started)
            independent = run(
                [
                    str(runner),
                    "--tier",
                    "1",
                    "--stage-directory",
                    str(mutant),
                    "--stage1-directory",
                    str(args.clone / "stage-1"),
                    "--stage2-directory",
                    str(args.clone / "stage-2"),
                    "--select",
                    f"Contract.{check}",
                ],
                args.task_root,
                started,
            )
            independent_caught = (
                independent.returncode == 1
                and f"FAIL: {check}" in independent.stdout + independent.stderr
            )
            caught.append(independent_caught)
            print(
                json.dumps(
                    {
                        "fault": name,
                        "independent_check": check,
                        "independent_caught": independent_caught,
                        "supplied_caught": any(
                            row["failed"] for row in supplied.values()
                        ),
                        "supplied": supplied,
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
    elapsed = time.monotonic() - started
    print(f"Fault-seeding wall seconds: {elapsed:.3f} of 120", flush=True)
    return int(not all(caught) or elapsed > 120)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
