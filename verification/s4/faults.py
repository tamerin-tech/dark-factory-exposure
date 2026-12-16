"""Compare the supplied and independent catches after Stage 4 acceptance."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


CASES = {
    "thirteen-day-scan": (
        "core.py",
        "self.state.history.scan_floor, earliest - 14",
        "self.state.history.scan_floor, earliest - 13",
        "test_04_late_scan_updates_history_and_respects_accepted_prefix",
    ),
    "exclusive-acceptance-end": (
        "temporal.py",
        "if index >= 0 and intervals[index][1] >= day:",
        "if index >= 0 and intervals[index][1] > day:",
        "test_06_risk_acceptance_intervals_and_planning",
    ),
}


def run(args, root, begun):
    return subprocess.run(
        [sys.executable, "-B", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=max(0.001, 120 - (time.monotonic() - begun)),
    )


def comparison(name, mutant, check, args, begun):
    named = {}
    for suites, previous in ((("1", "4"), 3), (("2",), 1), (("3",), 2)):
        label = "-".join(suites)
        output = args.checks / f"s4-examiner-fault-{args.label}-{name}-{label}"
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
                "4",
                "--previous-build",
                str(args.clone / f"stage-{previous}"),
                "--stages",
                *suites,
                "--out",
                str(output),
            ],
            args.task_root,
            begun,
        )
        report = output / "report.json"
        if not report.is_file():
            raise RuntimeError(
                f"{name} suites {label} produced no report, exit {result.returncode}"
            )
        checks = json.loads(report.read_text())["checks"]
        if set(checks) != set(suites):
            raise RuntimeError(f"{name} suites {label} reported {sorted(checks)}")
        for suite, counts in checks.items():
            named[suite] = {key: counts[key] for key in ("passed", "failed", "errors")}

    command = [str(Path(__file__).with_name("run_gate.py")), "--tier", "1"]
    for stage in (1, 2, 3):
        command.extend(
            (f"--stage{stage}-directory", str(args.clone / f"stage-{stage}"))
        )
    command.extend(("--stage4-directory", str(mutant), "--select", f"Contract.{check}"))
    independent = run(command, args.task_root, begun)
    caught = (
        independent.returncode == 1
        and f"FAIL: {check}" in independent.stdout + independent.stderr
    )
    print(
        json.dumps(
            {
                "fault": name,
                "independent_check": check,
                "independent_caught": caught,
                "supplied_caught": any(item["failed"] for item in named.values()),
                "supplied": named,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    return caught


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("clone", "task-root", "scratch", "checks"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    begun = time.monotonic()
    caught = []
    with tempfile.TemporaryDirectory(prefix="s4-fault-", dir=args.scratch) as directory:
        for name, (file, old, new, check) in CASES.items():
            mutant = Path(directory) / name
            shutil.copytree(args.clone / "stage-4", mutant)
            path = mutant / file
            source = path.read_text()
            if source.count(old) != 1:
                raise RuntimeError(f"{name} fault site did not match once")
            path.write_text(source.replace(old, new))
            caught.append(comparison(name, mutant, check, args, begun))
    seconds = time.monotonic() - begun
    print(f"Fault-seeding wall seconds: {seconds:.3f} of 120", flush=True)
    return int(not all(caught) or seconds > 120)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
