"""Verify the Stage 4 service with isolated Docker and genuine predecessors."""

import argparse
import contextlib
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s1"))
from container_gate import command, docker, isolated_network, service  # noqa: E402


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in range(1, 5):
        parser.add_argument(f"--stage{stage}-directory", required=True, type=Path)
    parser.add_argument("--pre-plan-directory", type=Path)
    parser.add_argument("--tier", type=int, choices=(1, 2), required=True)
    parser.add_argument(
        "--phase", choices=("all", "contracts", "workloads"), default="all"
    )
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--simulator-directory", type=Path)
    parser.add_argument("--seed-group", action="append", default=[])
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST")
    parser.add_argument("--legacy", choices=(1, 2, 3), type=int)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    if (args.legacy or args.baseline) and not args.select:
        parser.error("legacy and baseline overrides require selected tests")
    if args.phase == "workloads" and (args.tier != 2 or args.select):
        parser.error("the workloads phase requires tier 2 without selected tests")
    if args.tier == 2 and not args.select:
        if args.phase != "contracts" and (
            not args.simulator_directory or len(args.seed_group) != 4
        ):
            parser.error(
                "the tier 2 workloads need the simulator directory and four seed groups"
            )
        if args.phase != "workloads" and not args.screenshots:
            parser.error("the tier 2 contract phase needs a screenshot directory")
    return args


def main():
    args = arguments()
    name = f"exposure-s4-examiner-{uuid4().hex[:12]}"
    network = f"{name}-internal"
    stages = (4,) if args.phase == "workloads" else (1, 2, 3, 4)
    images = {stage: f"{name}:stage{stage}" for stage in stages}
    directories = {stage: getattr(args, f"stage{stage}_directory") for stage in stages}
    if args.pre_plan_directory:
        images["pre-plan"] = f"{name}:pre-plan"
        directories["pre-plan"] = args.pre_plan_directory
    flags = ("--pull", "--no-cache") if args.tier == 2 else ()
    results = []
    try:
        for stage, image in images.items():
            started = time.monotonic()
            docker(
                "build",
                *flags,
                "--tag",
                image,
                str(directories[stage]),
                capture=False,
            )
            print(
                f"Docker build {image} wall {time.monotonic() - started:.3f}s",
                flush=True,
            )

        with contextlib.ExitStack() as stack:
            stack.enter_context(isolated_network(network))

            def start(role, stage=4):
                return stack.enter_context(
                    service(f"{name}-{role}", images[stage], network, role, "python")
                )

            candidate = start("baseline" if args.baseline else "candidate")
            if args.phase != "workloads":
                donors = []
                for stage in (1, 2, 3):
                    donors.extend(
                        (f"--stage{stage}-url", start(f"stage{stage}", stage))
                    )
                if args.pre_plan_directory:
                    donors.extend(("--pre-plan-url", start("pre-plan", "pre-plan")))
                battery = [
                    str(HERE / "http_suite.py"),
                    candidate,
                    "--group",
                    "full" if args.tier == 2 else "smoke",
                    "--container",
                    f"{name}-{'baseline' if args.baseline else 'candidate'}",
                    *donors,
                ]
                if args.select:
                    if args.legacy:
                        battery.extend(("--legacy", str(args.legacy)))
                    if args.baseline:
                        battery.append("--baseline")
                    for test in args.select:
                        battery.extend(("--select", test))
                    return int(
                        bool(command("Selected Stage 4 independent tests", battery))
                    )
                if args.tier == 2:
                    battery.extend(
                        (
                            "--import-url",
                            start("receiver"),
                            "--import-container",
                            f"{name}-receiver",
                        )
                    )
                results.append(
                    command(
                        "Stage 4 contract, capacity and temporal transfer battery",
                        battery,
                    )
                )
                for stage in (1, 2, 3):
                    results.append(
                        command(
                            f"Frozen Stage {stage} checks against Stage 4",
                            [*battery, "--legacy", str(stage)],
                        )
                    )
                browser = [str(HERE.parent / "s2" / "dashboard.py"), candidate]
                if args.screenshots:
                    browser.extend(("--screenshot-dir", str(args.screenshots)))
                if args.tier == 1:
                    browser.append("--smoke")
                results.append(command("Dashboard contract on Stage 4", browser))
                if args.tier == 2:
                    baseline = start("baseline")
                    checks = [
                        str(HERE / "http_suite.py"),
                        baseline,
                        "--baseline",
                        *donors,
                    ]
                    results.append(command("Stage 4 starting policy contracts", checks))
                    for stage in (1, 2, 3):
                        results.append(
                            command(
                                f"Stage {stage} starting policy regression on Stage 4",
                                [*checks, "--legacy", str(stage)],
                            )
                        )
            elif args.tier == 2:
                baseline = start("baseline")

            if args.tier == 2 and args.phase != "contracts":
                simulator = [
                    str(HERE / "quarter.py"),
                    "--simulator-directory",
                    str(args.simulator_directory),
                    "--candidate",
                    candidate,
                    "--baseline",
                    baseline,
                ]
                for group in args.seed_group:
                    simulator.extend(("--seed-group", group))
                results.append(
                    command(
                        "Stage 4 paired workloads",
                        simulator,
                        directory=args.simulator_directory,
                    )
                )
        return int(any(results))
    finally:
        for image in images.values():
            docker("image", "rm", image, check=False)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
