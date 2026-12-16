"""Run independent Stage 2 HTTP, predecessor, browser and simulator checks in Docker."""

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-directory", required=True, type=Path)
    parser.add_argument("--previous-stage-directory", required=True, type=Path)
    parser.add_argument("--tier", type=int, choices=(1, 2), required=True)
    parser.add_argument("--probe-python", default="python")
    parser.add_argument("--screenshots", type=Path)
    parser.add_argument("--simulator-directory", type=Path)
    parser.add_argument("--seed", type=int, action="append", default=[])
    parser.add_argument("--maximum-seed", type=int)
    args = parser.parse_args()
    if args.tier == 2 and (args.simulator_directory is None or len(args.seed) != 2
                           or args.maximum_seed is None or args.screenshots is None):
        parser.error("the full gate requires screenshots, a simulator directory and three seeds")

    name = f"exposure-s2-examiner-{uuid4().hex[:12]}"
    network = f"{name}-internal"
    stage2_image = f"{name}:stage2"
    stage1_image = f"{name}:stage1"
    flags = ("--pull", "--no-cache") if args.tier == 2 else ()
    try:
        for image, directory in ((stage2_image, args.stage_directory),
                                 (stage1_image, args.previous_stage_directory)):
            started = time.monotonic()
            docker("build", *flags, "--tag", image, str(directory), capture=False)
            print(f"Docker build {image} wall {time.monotonic() - started:.3f}s", flush=True)
        with contextlib.ExitStack() as stack:
            stack.enter_context(isolated_network(network))

            def start(role, image=stage2_image):
                return stack.enter_context(service(
                    f"{name}-{role}", image, network, role, args.probe_python
                ))

            candidate = start("candidate")
            original = start("stage1", stage1_image)
            group = "full" if args.tier == 2 else "smoke"
            common = [str(HERE / "http_suite.py"), candidate, "--group", group,
                      "--container", f"{name}-candidate"]
            legacy = [*common, "--legacy"]
            if args.tier == 2:
                receiver = start("receiver")
                legacy.extend(("--import-url", receiver))
            browser = [str(HERE / "dashboard.py"), candidate]
            if args.screenshots:
                browser.extend(("--screenshot-dir", str(args.screenshots)))
            if args.tier == 1:
                browser.append("--smoke")
            statuses = [
                command("Stage 2 native contracts, migration and failure battery",
                        [*common, "--previous-url", original]),
                command("Frozen Stage 1 checks against Stage 2", legacy),
                command("Stage 2 browser", browser),
            ]
            if args.tier == 2:
                baseline = start("baseline")
                statuses.extend([
                    command("Stage 2 starting policy", [
                        str(HERE / "http_suite.py"), baseline, "--baseline",
                        "--previous-url", original,
                    ]),
                    command("Stage 2 paired workloads", [
                        str(HERE / "quarter.py"), "--simulator-directory", str(args.simulator_directory),
                        "--candidate", candidate, "--baseline", baseline,
                        "--seed", str(args.seed[0]), "--seed", str(args.seed[1]),
                        "--maximum-seed", str(args.maximum_seed),
                    ], directory=args.simulator_directory),
                ])
            return int(any(statuses))
    finally:
        for image in (stage2_image, stage1_image):
            docker("image", "rm", image, check=False)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
