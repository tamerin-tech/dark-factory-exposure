"""Run the literal Stage 2 Docker, sample and unit commands from a cold cache."""

import argparse
import datetime as dt
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from dashboard import (
    activate, capture, choose_ecosystem, enter_credential, no_fleet, no_overflow,
    rendered_rows, rendered_summary, s1,
)


CONTAINER = "exposure-stage-2"
VOLUME = "exposure-stage-2-data"
FROM = "/tmp/exposure-sample-access"
LOCAL = "exposure-sample-access"
START = (
    "docker build -t exposure:stage-2 . && docker run --name exposure-stage-2 "
    "--cpus 2 --memory 3g -p 8080:8080 -v exposure-stage-2-data:/data exposure:stage-2"
)
SAMPLE = "docker exec exposure-stage-2 python /app/sample.py"
COPY = "docker cp exposure-stage-2:/tmp/exposure-sample-access ./exposure-sample-access"
TEST = "docker run --rm exposure:stage-2 python -m unittest discover -s tests -v"


def docker(*args, check=True):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check)


def available():
    for kind, name in (("container", CONTAINER), ("volume", VOLUME)):
        availability = docker(kind, "inspect", name, check=False)
        if availability.returncode == 0 or "no such" not in availability.stderr.lower():
            raise RuntimeError(f"the documented {kind} is unavailable for a clean start")


def started_container(process, deadline):
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"documented Docker command exited {process.returncode} before health")
        state = docker("container", "inspect", "--format",
                       "{{.Id}} {{.State.Running}} {{.State.StartedAt}}", CONTAINER, check=False)
        if state.returncode == 0:
            identifier, running, started = state.stdout.strip().split()
            if running == "true":
                return identifier, dt.datetime.fromisoformat(started).timestamp()
        time.sleep(0.05)
    raise RuntimeError("documented start reached the stage deadline")


def sample_browser(base, destination, screenshot_directory):
    access = destination / LOCAL
    remote_mode = docker("exec", CONTAINER, "stat", "-c", "%a", FROM).stdout.strip()
    if remote_mode != "600" or stat.S_IMODE(access.stat().st_mode) != 0o600:
        raise RuntimeError("sample credential file permissions differ from 0600")
    credential = access.read_text().strip()
    if not credential:
        raise RuntimeError("the sample access file is empty")
    verifier = s1.StageCase()
    verifier.service = s1.Service(base)
    verifier.roles = {"ops": credential}
    records = verifier.get("/exposures", limit=50)["exposures"]
    ecosystems = {record["ecosystem"] for record in records}
    if len(ecosystems) < 3:
        raise RuntimeError("the documented sample has fewer than three exposure ecosystems")
    if not any(record["exploited"] for record in records) or not any(
        record["overdue"] and not record["exploited"] for record in records
    ) or not any(not any((record["exploited"], record["overdue"])) for record in records):
        raise RuntimeError("the documented sample does not show all three exposure states")
    screenshot_directory.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(5000)
            result = page.goto(base + "/dashboard")
            if result is None or result.status != 200:
                raise RuntimeError("documented dashboard URL did not return HTTP 200")
            no_fleet(page)
            enter_credential(page, credential, "keyboard")
            activate(page, "dashboard-open", "keyboard")
            rendered_summary(page, verifier)
            rendered_rows(page, verifier, "")
            no_overflow(page)
            capture(page, screenshot_directory, "1280x800-documented-sample", "fleet")
            choose_ecosystem(page, "crane", "keyboard")
            if rendered_rows(page, verifier, "crane"):
                raise RuntimeError("the documented crane sample is not empty")
            expect(page.get_by_test_id("exposures-ecosystem")).to_have_value("crane")
            capture(page, screenshot_directory, "1280x800-documented-sample", "empty")
        finally:
            browser.close()
    print(f"Sample browser confirmed {len(records)} rows across {len(ecosystems)} ecosystems, all three exposure states, and 0600 access files.", flush=True)
    return credential


def document(stage, scratch, screenshots, deadline):
    instructions = (stage / "RUN.md").read_text().splitlines()
    if not all(command in instructions for command in (START, SAMPLE, COPY, TEST)):
        raise RuntimeError("the documented commands differ from the pinned instructions")
    available()
    builder = f"exposure-examiner-s2-cold-{uuid4().hex[:12]}"
    process = None
    identifier = None
    try:
        docker("buildx", "create", "--name", builder, "--driver", "docker-container",
               "--driver-opt", "default-load=true")
        print(f"Fresh Docker BuildKit builder {builder}", flush=True)
        print(START, flush=True)
        process = subprocess.Popen(["env", f"BUILDX_BUILDER={builder}", "sh", "-c", START], cwd=stage)
        identifier, container_start = started_container(process, deadline)
        seconds_since_start = time.time() - container_start
        base = "http://127.0.0.1:8080"
        health = s1.ready(s1.Service(base), time.monotonic() - seconds_since_start)
        print(f"Documented start first healthy response: {health:.6f}s", flush=True)

        print(SAMPLE, flush=True)
        started = time.monotonic()
        loaded = subprocess.run(["sh", "-c", SAMPLE], cwd=stage, capture_output=True, text=True, check=False)
        if loaded.returncode != 0 or f"Open {base}/dashboard" not in loaded.stdout or FROM not in loaded.stdout:
            raise RuntimeError(f"documented sample command produced unexpected status or instructions ({loaded.returncode})")
        print(f"Documented sample command wall: {time.monotonic() - started:.6f}s", flush=True)
        print(COPY, flush=True)
        with tempfile.TemporaryDirectory(prefix="s2-sample-", dir=scratch) as directory:
            subprocess.run(["sh", "-c", COPY], cwd=directory, check=True)
            provided = sample_browser(base, Path(directory), screenshots)
            logs = docker("logs", identifier)
            if any(provided in item for item in (loaded.stdout, loaded.stderr, logs.stdout, logs.stderr)):
                raise RuntimeError("the documented sample or service printed its access credential")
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
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--screenshots", type=Path, required=True)
    parser.add_argument("--deadline", type=float, required=True)
    args = parser.parse_args()
    document(args.stage, args.scratch, args.screenshots, args.deadline)
    for tool, *arguments in (
        ("ruff", "format", "--check", "--no-cache", "."),
        ("ruff", "check", "--no-cache", "."),
        ("mypy", "--cache-dir", "/dev/null", "."),
        ("node", "--check", "dashboard.js"),
    ):
        executable = tool if tool == "node" else str(args.tools / tool)
        subprocess.run([executable, "--version"], check=True)
        print(f"{tool} {' '.join(arguments)}", flush=True)
        subprocess.run([executable, *arguments], cwd=args.stage, check=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from None
