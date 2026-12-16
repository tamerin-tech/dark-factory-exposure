"""Exercise Stage 1's literal RUN.md commands with a dedicated cold Docker builder."""

import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

from http_suite import Service, ready


SERVICE = "exposure-stage-1"
VOLUME = "exposure-stage-1-data"
START = (
    "docker build -t exposure:stage-1 . && docker run --name exposure-stage-1 "
    "--cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-1-data:/data exposure:stage-1"
)
TEST = "docker run --rm exposure:stage-1 python -m unittest discover -s tests -v"


def docker(*args, check=True):
    return subprocess.run(["docker", *args], check=check, capture_output=True, text=True)


def assert_available():
    checks = (
        ("container", docker("container", "inspect", SERVICE, check=False)),
        ("volume", docker("volume", "inspect", VOLUME, check=False)),
    )
    for description, result in checks:
        if result.returncode == 0:
            raise RuntimeError(f"the documented {description} already exists")
        if "no such" not in result.stderr.lower():
            raise RuntimeError(f"could not check the documented {description}")


def wait_for_container(process, deadline):
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"documented build and run exited {process.returncode} before health")
        state = docker("container", "inspect", "--format",
                       "{{.Id}} {{.State.Running}} {{.State.StartedAt}}", SERVICE, check=False)
        if state.returncode == 0:
            identifier, running, started = state.stdout.strip().split()
            if running == "true":
                return identifier, dt.datetime.fromisoformat(started).timestamp()
        time.sleep(0.05)
    raise RuntimeError("documented build and run reached the gate deadline")


def run_documentation(stage, deadline):
    instructions = (stage / "RUN.md").read_text().splitlines()
    if START not in instructions or TEST not in instructions:
        raise RuntimeError("the documented commands differ from the pinned revision")
    assert_available()
    builder = f"exposure-examiner-cold-{uuid4().hex[:12]}"
    process = None
    identifier = None
    try:
        docker("buildx", "create", "--name", builder, "--driver", "docker-container",
               "--driver-opt", "default-load=true")
        print(f"Fresh Docker BuildKit builder {builder}", flush=True)
        print(START, flush=True)
        process = subprocess.Popen(["env", f"BUILDX_BUILDER={builder}", "sh", "-c", START], cwd=stage)
        identifier, container_start = wait_for_container(process, deadline)
        seconds_since_start = time.time() - container_start
        elapsed = ready(Service("http://127.0.0.1:8080"), time.monotonic() - seconds_since_start)
        print(f"Documented start first healthy response: {elapsed:.6f}s", flush=True)
        print(TEST, flush=True)
        subprocess.run(["sh", "-c", TEST], cwd=stage, check=True)
    finally:
        if identifier:
            docker("container", "stop", identifier, check=False)
            docker("container", "rm", identifier, check=False)
            docker("volume", "rm", VOLUME, check=False)
        if process and process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        docker("buildx", "rm", builder, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--deadline", type=float, required=True, help="gate deadline as Unix time")
    args = parser.parse_args()
    run_documentation(args.stage, args.deadline)
    for executable, *arguments in (
        ("ruff", "format", "--check", "--no-cache", "."),
        ("ruff", "check", "--no-cache", "."),
        ("mypy", "--cache-dir", "/dev/null", "."),
    ):
        tool = args.tools / executable
        subprocess.run([str(tool), "--version"], check=True)
        print(f"{executable} {' '.join(arguments)}", flush=True)
        subprocess.run([str(tool), *arguments], cwd=args.stage, check=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
