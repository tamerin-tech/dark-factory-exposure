"""Host or isolated Stage 2 independent checks, transfer, browser and paired scores."""

import argparse
import importlib
from pathlib import Path
import sys
from time import monotonic

from api import (
    FREEZE,
    GROUPS,
    YANK,
    disclose,
    exact_grouped_plan,
    grouped_baseline,
    installed,
    max_grouped_concurrency,
    migrate,
    plan,
    publication,
    publish,
    raw,
    release,
    s1,
    scan,
)
from dashboard import check_sample, run_dashboard
from run_gate import check_logs, docker, service, sim_bearers, startup


def restart_proof(name, port, http):
    http.reset()
    for version in ("1", "2.0", "3.0.0"):
        publish(http, "heron", version)
    disclose(http, publication("A", "heron", None, "2.0"))
    for deployment in ("D1", "D2"):
        scan(http, deployment, [installed("lib-test", "1.0", "heron")])
    freeze_body = {"deployment_id": "D1", "from": 1, "until": 3, "day": 0}
    yank_body = release("lib-test", "0!2.0.0", "heron")
    unknown_body = release("lib-test", "4.0", "heron")
    cases = (
        (FREEZE, "team1", freeze_body, "accepted-freeze", 201),
        (YANK, "feed", yank_body, "accepted-yank", 200),
        (YANK, "feed", unknown_body, "refused-yank", 409),
    )
    captured = []
    for path, who, body, key, expected in cases:
        before = raw(http, "POST", path, who, body, key=key)
        s1.equal(before[0], expected, f"stage 2 prior {path} status")
        captured.append((path, who, body, key, before))
    expected = [{"deployment_id": "D2", **installed("lib-test", "3.0.0", "heron")}]
    s1.named(plan(http, 1, 1), expected, "pre-crash yank and freeze effects")
    docker("kill", "--signal", "KILL", name)
    exit_code = docker(
        "inspect", "--format", "{{.State.ExitCode}}", name
    ).stdout.strip()
    s1.equal(exit_code, "137", "hard Docker kill exit")
    started = monotonic()
    docker("start", name)
    restored = startup(name, started, port=port)
    for path, who, body, key, before in captured:
        after = raw(restored, "POST", path, who, body, key=key)
        s1.require(after == before, f"restart altered raw {path} response")
    s1.named(plan(restored, 2, 1), expected, "post-crash yank and freeze effects")
    print(
        "PASS Stage 2 same-disk hard restart and byte-exact new-route replays",
        flush=True,
    )


def run_contract(image, previous, full, screenshots):
    errors = 0
    with service(image, "optimized") as (name, port, http):
        prior = s1.FULL if full else s1.SMOKE
        errors += s1.run_groups(http, prior)
        errors += s1.run_groups(http, GROUPS)
        if full:

            def restart_at_capacity():
                docker("kill", "--signal", "KILL", name)
                result = docker(
                    "inspect", "--format", "{{.State.ExitCode}}", name
                ).stdout.strip()
                s1.equal(result, "137", "full-volume hard-kill exit")
                started = monotonic()
                docker("start", name)
                up = startup(name, started, port=port)
                http.hostname, http.port = up.hostname, up.port

            def baseline_at_capacity(snapshot):
                with service(image, "baseline") as (baseline_name, _, target):
                    s1.good(
                        target.request("POST", s1.IMPORT, body=snapshot),
                        204,
                        "full-volume import for baseline",
                    )
                    exact_grouped_plan(target)
                    check_logs(baseline_name)

            try:
                max_grouped_concurrency(
                    http, restart=restart_at_capacity, baseline=baseline_at_capacity
                )
                print(
                    "PASS full-volume grouped validation, races, import and restart",
                    flush=True,
                )
            except Exception as error:
                print(
                    s1.redacted(f"FAIL full-volume grouped validation: {error}"),
                    flush=True,
                )
                errors += 1
            try:
                restart_proof(name, port, http)
            except Exception as error:
                print(s1.redacted(f"FAIL hard restart: {error}"), flush=True)
                errors += 1
        try:
            with service(previous, "optimized") as (original, _, stage1):
                migrate(stage1, http)
                check_logs(original)
            print("PASS migration from the accepted Stage 1 service", flush=True)
        except Exception as error:
            print(s1.redacted(f"FAIL migration: {error}"), flush=True)
            errors += 1
        if screenshots:
            try:
                run_dashboard(f"http://{http.hostname}:{http.port}", screenshots)
            except Exception as error:
                print(s1.redacted(f"FAIL dashboard: {error}"), flush=True)
                errors += 1
        check_logs(name)
    with service(image, "baseline") as (name, _, http):
        grouped_baseline(http, check_baseline=True)
        check_logs(name)
    print("PASS Stage 2 baseline HTTP choices and grouped reuse", flush=True)
    return int(bool(errors))


def quarter_result(simulator, quarter, http):
    class TimedHttp(simulator.Http):
        def reset(self, body):
            started = monotonic()
            super().reset(body)
            s1.require(
                monotonic() - started <= 5, "stage 2 simulator reset exceeded 5s"
            )

    started = monotonic()
    client = TimedHttp(f"http://{http.hostname}:{http.port}", limit=0.5)
    try:
        world = simulator.World(quarter, client, 2)
        result = world.play()
        simulator.audit(world)
        s1.require(client.slowest <= 0.5, "stage 2 simulator request exceeded 0.5s")
        return (
            result.loss,
            result.days,
            client.calls,
            client.slowest,
            monotonic() - started,
        )
    finally:
        client.close()


def run_scores(image, simulator_dir, workload, seeds):
    sys.path.insert(0, str(simulator_dir.resolve(strict=True)))
    world = importlib.import_module("world_2")
    scorer = importlib.import_module("held")
    sizes = world.largest() if workload == "largest" else {}
    baseline_total = 0
    candidate_total = 0
    print(
        "size seed baseline_loss candidate_loss score days baseline_calls candidate_calls baseline_peak_s candidate_peak_s baseline_wall_s candidate_wall_s",
        flush=True,
    )
    for seed in seeds:
        quarter = world.make_quarter(seed, **sizes)
        s1.KNOWN_BEARERS.update(sim_bearers(quarter))
        with service(image, "baseline") as (name, _, http):
            baseline, days, base_calls, base_peak, base_time = quarter_result(
                world, quarter, http
            )
            check_logs(name)
        with service(image, "optimized") as (name, _, http):
            candidate, later, cand_calls, cand_peak, cand_time = quarter_result(
                world, quarter, http
            )
            check_logs(name)
        s1.equal(later, days, "paired quarter length")
        s1.require(baseline > 0, "baseline zero loss cannot be scored")
        score = scorer.quarter_score(candidate, baseline)
        baseline_total += baseline
        candidate_total += candidate
        print(
            f"{workload} {seed} {baseline} {candidate} {score:.1f} {days} "
            f"{base_calls} {cand_calls} {base_peak:.4f} {cand_peak:.4f} "
            f"{base_time:.2f} {cand_time:.2f}",
            flush=True,
        )
    s1.require(
        candidate_total <= baseline_total,
        "paired total candidate loss exceeded baseline",
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("smoke", "full"):
        group = commands.add_parser(mode)
        group.add_argument("image")
        group.add_argument("stage1_image")
        group.add_argument("--screenshots", type=Path)
    score = commands.add_parser("score")
    score.add_argument("image")
    score.add_argument("--simulator-dir", type=Path, required=True)
    score.add_argument("--workload", choices=("default", "largest"), required=True)
    score.add_argument("--seed", type=int, action="append", required=True)
    sample = commands.add_parser("sample")
    sample.add_argument("--cwd", type=Path, required=True)
    sample.add_argument("--container")
    sample.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "score":
        return run_scores(args.image, args.simulator_dir, args.workload, args.seed)
    if args.mode == "sample":
        command = (
            args.command[1:]
            if args.command and args.command[0] == "--"
            else args.command
        )
        if not command:
            parser.error("sample mode requires the documented command")
        check_sample(command, args.cwd)
        if args.container:
            check_logs(args.container)
        return 0
    return run_contract(
        args.image, args.stage1_image, args.mode == "full", args.screenshots
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(s1.redacted(f"FAIL Stage 2 gate: {error}"), flush=True)
        sys.exit(1)
