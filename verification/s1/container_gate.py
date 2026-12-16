"""Start disposable Docker instances of the named Stage 1 directory and run HTTP checks."""

import argparse
import contextlib
import http.client
import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

from http_suite import Service


CONTAINER_PORT = 18371
HERE = Path(__file__).resolve().parent


def docker(*arguments, capture=True, check=True):
    return subprocess.run(["docker", *arguments], text=True, capture_output=capture, check=check)


def select_host_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextlib.contextmanager
def isolated_network(name):
    docker("network", "create", "--internal", name)
    try:
        internal = docker("network", "inspect", "--format", "{{.Internal}}", name).stdout.strip()
        if internal != "true":
            raise RuntimeError("Docker network is not internal")
        yield
    finally:
        docker("network", "rm", name, check=False)


def health_url(name, host_port, started):
    host = f"http://127.0.0.1:{host_port}"
    address = docker(
        "inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", name
    ).stdout.strip()
    urls = [host]
    if address:
        urls.append(f"http://{address}:{CONTAINER_PORT}")
    while time.monotonic() - started < 30:
        for url in urls:
            try:
                if Service(url).request("GET", "/health")[0] == 200:
                    return url
            except (AssertionError, http.client.HTTPException):
                continue
        time.sleep(0.05)
    raise RuntimeError("first healthy response exceeded 30s")


def check_logs(name):
    logs = docker("logs", name)
    output = logs.stdout + logs.stderr
    if re.search(r"(?i)\bauthorization\b.{0,50}\bbearer\b|\b[0-9a-fA-F]{32,}\b", output):
        raise RuntimeError(f"{name} logged a possible credential")


@contextlib.contextmanager
def service(name, image, network, policy, probe):
    host_port = select_host_port()
    arguments = [
        "run", "--detach", "--name", name, "--network", network,
        "--cpus", "2", "--memory", "3g", "--env", f"PORT={CONTAINER_PORT}",
        "--publish", f"127.0.0.1:{host_port}:{CONTAINER_PORT}",
    ]
    if policy == "baseline":
        arguments.extend(("--env", "EXPOSURE_POLICY=baseline"))
    started = time.monotonic()
    docker(*arguments, image)
    try:
        url = health_url(name, host_port, started)
        elapsed = time.monotonic() - started
        setup = docker("inspect", "--format",
                       "{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.NetworkMode}}",
                       name).stdout.strip().split()
        if setup != ["2000000000", "3221225472", network]:
            raise RuntimeError("Docker CPU, memory or network configuration differs")
        default_routes = None
        if probe:
            script = (
                "from pathlib import Path; "
                "lines = Path('/proc/net/route').read_text().splitlines()[1:]; "
                "print(sum(row.split()[1] == '00000000' for row in lines))"
            )
            default_routes = docker("exec", name, probe, "-c", script).stdout.strip()
            if default_routes != "0":
                raise RuntimeError(f"{name} has an IPv4 default route on the isolated network")
        print(json.dumps({
            "service": name, "url": url, "role": policy, "first_health_seconds": round(elapsed, 6),
            "internal_network": True, "ipv4_default_routes": default_routes,
            "cpu": 2, "memory_bytes": 3221225472,
        }, sort_keys=True), flush=True)
        yield url
        check_logs(name)
    finally:
        docker("rm", "--force", name, check=False)


def command(name, arguments, *, directory=None):
    print(f"Run {name}", flush=True)
    started = time.monotonic()
    result = subprocess.run([sys.executable, "-B", *arguments], cwd=directory, check=False)
    print(f"{name} exit {result.returncode}, wall {time.monotonic() - started:.3f}s", flush=True)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-directory", required=True, type=Path)
    parser.add_argument("--tier", type=int, choices=(1, 2), required=True)
    parser.add_argument("--probe-python", help="container Python executable for route verification")
    parser.add_argument("--simulator-directory", type=Path)
    parser.add_argument("--seed", type=int, action="append", default=[])
    parser.add_argument("--maximum-seed", type=int)
    parser.add_argument("--simulator-wall-budget", type=float)
    parser.add_argument("--image", help="existing image to test instead of building the stage directory")
    args = parser.parse_args()
    if args.tier == 2 and (args.simulator_directory is None or len(args.seed) != 2
                           or args.maximum_seed is None):
        parser.error("tier 2 requires simulator directory, two default seeds and a maximum seed")
    run_name = f"exposure-s1-examiner-{uuid4().hex[:12]}"
    network = f"{run_name}-internal"
    image = args.image or f"{run_name}:verified"
    build_started = time.monotonic()
    if not args.image:
        flags = ("--pull", "--no-cache") if args.tier == 2 else ()
        docker("build", *flags, "--tag", image, str(args.stage_directory), capture=False)
        print(f"Docker build wall {time.monotonic() - build_started:.3f}s", flush=True)
    try:
        with contextlib.ExitStack() as stack:
            stack.enter_context(isolated_network(network))
            candidate_name = f"{run_name}-candidate"
            candidate = stack.enter_context(service(
                candidate_name, image, network, "candidate", args.probe_python
            ))
            suite = [str(HERE / "http_suite.py"), candidate, "--container", candidate_name]
            if args.tier == 1:
                return command("Stage 1 HTTP suite and smoke battery", [*suite, "--group", "smoke"])
            receiver = stack.enter_context(service(
                f"{run_name}-receiver", image, network, "receiver", args.probe_python
            ))
            baseline = stack.enter_context(service(
                f"{run_name}-baseline", image, network, "baseline", args.probe_python
            ))
            quarter_arguments = [
                str(HERE / "quarter.py"), "--simulator-directory", str(args.simulator_directory),
                "--candidate", candidate, "--baseline", baseline,
                "--seed", str(args.seed[0]), "--seed", str(args.seed[1]),
                "--maximum-seed", str(args.maximum_seed),
            ]
            if args.simulator_wall_budget is not None:
                quarter_arguments.extend(("--wall-budget", str(args.simulator_wall_budget)))
            results = [
                command("Stage 1 HTTP suite and full battery",
                        [*suite, "--group", "full", "--import-url", receiver]),
                command("Stage 1 baseline contract",
                        [str(HERE / "http_suite.py"), baseline, "--baseline"]),
                command("Stage 1 paired workload audits", quarter_arguments,
                        directory=args.simulator_directory),
            ]
            return int(any(results))
    finally:
        if not args.image:
            docker("image", "rm", image, check=False)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
