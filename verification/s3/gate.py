"""Isolated Stage 3 contract, history browser and paired objective gate."""

import argparse
import importlib
from pathlib import Path
import sys
from time import monotonic

from cases import GROUPS, historical_read, seed_history, s1, s2
from browser_history import run_history_browser, sample
from capacity import dense, dependency_waves
import dashboard as stage2_browser
import plans
from run_gate import check_logs, docker, service, sim_bearers, startup
from transfer import import_stage1, import_stage2


PROFILES = ("standard", "shared", "staggered")


def hard_restart(name, port, http):
    docker("kill", "--signal", "KILL", name)
    status = docker("inspect", "--format", "{{.State.ExitCode}}", name).stdout.strip()
    s1.equal(status, "137", "hard restart uses SIGKILL")
    started = monotonic()
    docker("start", name)
    restored = startup(name, started, port=port)
    http.hostname, http.port = restored.hostname, restored.port


def run_contract(image, image1, image2, full, screenshots=None):
    failures = 0
    with service(image, "optimized") as (name, port, http):
        failures += s1.run_groups(http, s1.FULL if full else s1.SMOKE)
        failures += s1.run_groups(http, s2.GROUPS)
        failures += s1.run_groups(http, (*GROUPS, *plans.GROUPS))

        def restart():
            hard_restart(name, port, http)

        def baseline_at_capacity(snapshot, active):
            with service(image, "baseline") as (base_name, base_port, target):
                s1.good(
                    target.request("POST", s1.IMPORT, body=snapshot),
                    204,
                    "full-volume starting-policy import",
                )
                original = dependency_waves(target, active, "baseline")
                hard_restart(base_name, base_port, target)
                after = s2.raw(
                    target,
                    "POST",
                    s1.PLAN,
                    "ops",
                    {"day": 2, "slots": 30},
                    key="dense-dependency-plan",
                )
                s1.require(
                    original == after,
                    "baseline exact 9,000-upgrade response changed after restart",
                )
                check_logs(base_name)

        if full:
            for label, check in (
                ("Stage 2 grouped full-volume regression", s2.max_grouped_concurrency),
                (
                    "Stage 3 dense dependency and history capacity",
                    lambda target: dense(
                        target, restart=restart, compare_baseline=baseline_at_capacity
                    ),
                ),
                (
                    "native historical recovery",
                    lambda target: history_recovery(target, restart),
                ),
            ):
                try:
                    check(http)
                    print(f"PASS {label}", flush=True)
                except Exception as error:
                    print(s1.redacted(f"FAIL {label}: {error}"), flush=True)
                    failures += 1
        for stage, image_of_stage, check in (
            (1, image1, import_stage1),
            (2, image2, import_stage2),
        ):
            try:
                with service(image_of_stage, "optimized") as (source_name, _, source):
                    check(source, http, restart=restart if full else None)
                    check_logs(source_name)
            except Exception as error:
                print(
                    s1.redacted(f"FAIL direct Stage {stage} import: {error}"),
                    flush=True,
                )
                failures += 1
        if screenshots:
            endpoint = f"http://{http.hostname}:{http.port}"
            for label, checker in (
                ("carried-dashboard", stage2_browser.run_dashboard),
                ("historical-dashboard", run_history_browser),
            ):
                try:
                    checker(endpoint, screenshots / label)
                except Exception as error:
                    print(s1.redacted(f"FAIL {label}: {error}"), flush=True)
                    failures += 1
        check_logs(name)
    with service(image, "baseline") as (name, _, http):
        failures += s1.run_groups(http, plans.BASELINE)
        plans.cycles_and_groups(http, baseline=True)
        s2.grouped_baseline(http, check_baseline=True)
        check_logs(name)
        print(
            "PASS exact Stage 3 baseline with grouped and minimum-cardinality bundles",
            flush=True,
        )
    return int(bool(failures))


def history_recovery(http, restart):
    expected = seed_history(http)
    attempt = s1.release("advance", "1.0.0", day=10)
    before = s2.raw(http, "POST", s1.RELEASE, "feed", attempt, key="future-refusal")
    s1.equal(before[0], 409, "original historical refusal")
    restart()
    historical_read(http, expected)
    after = s2.raw(http, "POST", s1.RELEASE, "feed", attempt, key="future-refusal")
    s1.require(after == before, "native historical refusal changed after hard restart")


def audited_quarter(world, quarter, http):
    class TimedHttp(world.Http):
        def reset(self, body):
            started = monotonic()
            super().reset(body)
            s1.require(monotonic() - started <= 5, "simulator reset exceeded 5s")

    client = TimedHttp(f"http://{http.hostname}:{http.port}", limit=0.5)
    started = monotonic()
    try:
        trial = world.World(quarter, client, 3)
        result = trial.play()
        world.audit(trial)
        s1.require(client.slowest <= 0.5, "world_3 exceeded ordinary response margin")
        return (
            result.loss,
            result.days,
            client.calls,
            client.slowest,
            monotonic() - started,
        )
    finally:
        client.close()


def score(image, module_dir, profile, size, seeds):
    sys.path.insert(0, str(module_dir.resolve(strict=True)))
    world = importlib.import_module("world_3")
    scorer = importlib.import_module("held")
    settings = world.largest(profile) if size == "largest" else {}
    start_total = 0
    candidate_total = 0
    print(
        "profile size seed baseline_loss optimized_loss score days "
        "baseline_calls optimized_calls baseline_peak_s optimized_peak_s baseline_wall_s optimized_wall_s",
        flush=True,
    )
    for seed in seeds:
        quarter = world.make_quarter(seed, profile=profile, **settings)
        s1.KNOWN_BEARERS.update(sim_bearers(quarter))
        with service(image, "baseline") as (name, _, http):
            first = audited_quarter(world, quarter, http)
            check_logs(name)
        with service(image, "optimized") as (name, _, http):
            second = audited_quarter(world, quarter, http)
            check_logs(name)
        baseline_loss, days, base_calls, base_peak, base_wall = first
        optimized_loss, optimized_days, opt_calls, opt_peak, opt_wall = second
        s1.equal(optimized_days, days, "paired audit lengths")
        s1.require(
            baseline_loss > 0, "official scoring requires positive baseline loss"
        )
        print(
            f"{profile} {size} {seed} {baseline_loss} {optimized_loss} "
            f"{scorer.quarter_score(optimized_loss, baseline_loss):.1f} {days} "
            f"{base_calls} {opt_calls} {base_peak:.4f} {opt_peak:.4f} {base_wall:.2f} {opt_wall:.2f}",
            flush=True,
        )
        start_total += baseline_loss
        candidate_total += optimized_loss
    s1.require(
        candidate_total <= start_total,
        f"{profile} {size} paired loss exceeds starting policy",
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for mode in ("smoke", "full"):
        command = modes.add_parser(mode)
        for image in ("image", "stage1_image", "stage2_image"):
            command.add_argument(image)
        command.add_argument("--screenshots", type=Path)
    benchmark = modes.add_parser("score")
    benchmark.add_argument("image")
    benchmark.add_argument("--simulator-dir", type=Path, required=True)
    benchmark.add_argument("--profile", choices=PROFILES, required=True)
    benchmark.add_argument("--workload", choices=("default", "largest"), required=True)
    benchmark.add_argument("--seed", action="append", type=int, required=True)
    demo = modes.add_parser("sample")
    demo.add_argument("--cwd", type=Path, required=True)
    demo.add_argument("--container")
    demo.add_argument("sample_command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "score":
        return score(
            args.image, args.simulator_dir, args.profile, args.workload, args.seed
        )
    if args.mode == "sample":
        command = args.sample_command
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            parser.error("sample requires the literal documented command")
        sample(command, args.cwd)
        if args.container:
            check_logs(args.container)
        return 0
    return run_contract(
        args.image,
        args.stage1_image,
        args.stage2_image,
        args.mode == "full",
        args.screenshots,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(s1.redacted(f"FAIL Stage 3 gate: {error}"), flush=True)
        raise SystemExit(1) from None
