"""Run Stage 3 independent HTTP, predecessor, browser and simulator checks."""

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
    parser.add_argument("--stage-directory", required=True, type=Path)
    parser.add_argument("--stage1-directory", required=True, type=Path)
    parser.add_argument("--stage2-directory", required=True, type=Path)
    parser.add_argument("--tier", type=int, choices=(1, 2), required=True)
    parser.add_argument("--probe-python", default="python")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--simulator-directory", type=Path)
    parser.add_argument("--seed-group", action="append", default=[])
    parser.add_argument("--select", action="append", default=[], metavar="CLASS.TEST")
    args = parser.parse_args()
    if args.tier == 2 and not args.select and (args.simulator_directory is None or len(args.seed_group) != 3
                           or args.screenshots is None):
        parser.error("tier 2 needs screenshots, the simulator directory and three seed groups")
    return args


def main():
    args = arguments()
    name = f"exposure-s3-examiner-{uuid4().hex[:12]}"
    network = f"{name}-internal"
    images = {stage: f"{name}:stage{stage}" for stage in (1, 2, 3)}
    directories = {1: args.stage1_directory, 2: args.stage2_directory, 3: args.stage_directory}
    flags = ("--pull", "--no-cache") if args.tier == 2 else ()
    try:
        for stage, image in images.items():
            started = time.monotonic()
            docker("build", *flags, "--tag", image, str(directories[stage]), capture=False)
            print(f"Docker build {image} wall {time.monotonic() - started:.3f}s", flush=True)
        with contextlib.ExitStack() as stack:
            stack.enter_context(isolated_network(network))

            def start(role, stage=3):
                return stack.enter_context(service(
                    f"{name}-{role}", images[stage], network, role, args.probe_python
                ))

            candidate = start("candidate")
            previous1 = start("stage1", 1)
            previous2 = start("stage2", 2)
            inherited = ["--stage1-url", previous1, "--stage2-url", previous2]
            group = "full" if args.tier == 2 else "smoke"
            common = [str(HERE / "http_suite.py"), candidate, "--group", group,
                      "--container", f"{name}-candidate", *inherited]
            if args.select:
                for name_of_check in args.select:
                    common.extend(("--select", name_of_check))
                return command("Selected Stage 3 independent checks", common)
            if args.tier == 2:
                common.extend(("--import-url", start("receiver")))
            browser = [str(HERE.parent / "s2" / "dashboard.py"), candidate]
            if args.screenshots:
                browser.extend(("--screenshot-dir", str(args.screenshots)))
            if args.tier == 1:
                browser.append("--smoke")
            results = [
                command("Stage 3 dependency, history, transfer and failure battery", common),
                command("Frozen Stage 1 checks against Stage 3", [*common, "--legacy", "1"]),
                command("Frozen Stage 2 checks against Stage 3", [*common, "--legacy", "2"]),
                command("Stage 2 browser contract on Stage 3", browser),
            ]
            if args.tier == 2:
                baseline = start("baseline")
                baseline_checks = [str(HERE / "http_suite.py"), baseline, "--baseline", *inherited]
                simulator = [
                    str(HERE / "quarter.py"), "--simulator-directory", str(args.simulator_directory),
                    "--candidate", candidate, "--baseline", baseline,
                ]
                for seed_group in args.seed_group:
                    simulator.extend(("--seed-group", seed_group))
                results.extend([
                    command("Stage 3 starting policy", baseline_checks),
                    command("Frozen Stage 1 starting policy on Stage 3", [*baseline_checks, "--legacy", "1"]),
                    command("Frozen Stage 2 starting policy on Stage 3", [*baseline_checks, "--legacy", "2"]),
                    command("Stage 3 paired default and maximum workloads", simulator,
                            directory=args.simulator_directory),
                ])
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
