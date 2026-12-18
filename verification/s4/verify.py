"""Independent Stage 4 contract, recovery, browser and scoring runner."""

import argparse
from datetime import datetime, timezone
import importlib
import json
from pathlib import Path
import random
import re
import sys
from time import monotonic

from probes import GROUPS as STAGE4_GROUPS, accepted_plans, s1, s2
from browser_knowledge import check_knowledge_browser, literal_sample
from browser_history import run_history_browser
from capacity import dependency_waves
from cases import GROUPS as STAGE3_GROUPS
import dashboard as stage2_browser
import plans
from load_wave import mature_revision, populate
from recovery import direct_stage3, native, restore, snapshot
from run_gate import check_logs, docker, service, sim_bearers, startup
from transfer import import_stage1, import_stage2


PROFILES = ("standard", "shared", "staggered", "interrupted")
SIZES = ("default", "default", "largest")


def hard_restart(name, port, http):
    docker("kill", "--signal", "KILL", name)
    status = docker("inspect", "--format", "{{.State.ExitCode}}", name).stdout.strip()
    s1.equal(status, "137", "hard restart uses SIGKILL")
    started = monotonic()
    docker("start", name)
    restored = startup(name, started, port=port)
    http.hostname, http.port = restored.hostname, restored.port


def probe(label, check):
    started = monotonic()
    try:
        check()
    except Exception as exc:
        print(s1.redacted(f"FAIL {label}: {exc}"), flush=True)
        return 1
    print(f"PASS {label} in {monotonic() - started:.3f}s", flush=True)
    return 0


def full_service_checks(image):
    def isolated(label, check):
        def run():
            with service(image, "optimized") as (name, port, http):
                check(http, lambda: hard_restart(name, port, http))
                print(
                    f"{label}: peak ordinary request {http.slowest:.4f}s; "
                    f"peak reset or import {http.slowest_transfer:.4f}s",
                    flush=True,
                )
                check_logs(name)

        return probe(label, run)

    failures = isolated(
        "Stage 1 plain maximum capacity", lambda http, _: s1.capacity(http)
    )
    failures += isolated(
        "Stage 2 grouped maximum capacity",
        lambda http, _: s2.max_grouped_concurrency(http),
    )
    failures += isolated("revised knowledge and byte-exact native recovery", native)

    with service(image, "optimized") as (name, port, http):
        try:
            active = populate(http)
            archive = snapshot(http)
        except Exception as exc:
            print(s1.redacted(f"FAIL populate full Stage 4 fleet: {exc}"), flush=True)
            return failures + 1

        def check_policy(policy, client, identity, service_port):
            result = probe(
                f"{policy} 50-way dense plans",
                lambda: dependency_waves(client, active, policy),
            )
            result += probe(
                f"{policy} full-fleet revised history",
                lambda: mature_revision(
                    client, active, lambda: hard_restart(identity, service_port, client)
                ),
            )
            result += probe(
                f"{policy} full-fleet log hygiene", lambda: check_logs(identity)
            )
            return result

        with service(image, "baseline") as (base, base_port, target):
            import_failure = probe(
                "full-fleet baseline snapshot import", lambda: restore(target, archive)
            )
            failures += import_failure or check_policy(
                "baseline", target, base, base_port
            )
        failures += check_policy("optimized", http, name, port)
    return failures


def carried(stage1, stage2, stage3, image, full, screenshots=None):
    failures = 0
    with service(image, "optimized") as (name, port, http):

        def restart():
            hard_restart(name, port, http)

        inherited = tuple(
            group
            for group in (s1.FULL if full else s1.SMOKE)
            if group not in (s1.state_transfer, s1.capacity)
        )
        failures += s1.run_groups(http, inherited)
        failures += s1.run_groups(http, (*s2.GROUPS, *STAGE3_GROUPS, *plans.GROUPS))
        failures += s1.run_groups(http, STAGE4_GROUPS)

        for label, source_image, check in (
            ("direct Stage 1 transfer", stage1, import_stage1),
            ("direct Stage 2 transfer", stage2, import_stage2),
            ("direct Stage 3 transfer", stage3, direct_stage3),
        ):

            def transfer():
                with service(source_image, "optimized") as (source, _, legacy):
                    check(legacy, http, restart=restart if full else None)
                    check_logs(source)

            failures += probe(label, transfer)

        if screenshots is not None:
            endpoint = f"http://{http.hostname}:{http.port}"
            for key, browser in (
                ("carried-dashboard", stage2_browser.run_dashboard),
                ("historical-dashboard", run_history_browser),
                ("knowledge-dashboard", check_knowledge_browser),
            ):
                failures += probe(key, lambda: browser(endpoint, screenshots / key))
        failures += probe("optimized runtime log hygiene", lambda: check_logs(name))

    with service(image, "baseline") as (name, _, http):
        failures += s1.run_groups(http, (*plans.BASELINE, accepted_plans))
        failures += probe(
            "carried baseline cycles and groups",
            lambda: plans.cycles_and_groups(http, baseline=True),
        )
        failures += probe(
            "carried grouped starting policy",
            lambda: s2.grouped_baseline(http, check_baseline=True),
        )
        failures += probe("baseline runtime log hygiene", lambda: check_logs(name))
    if full:
        failures += full_service_checks(image)
    return int(bool(failures))


def draw_seeds(output, pin):
    s1.require(re.fullmatch(r"[0-9a-f]{40}", pin), "pin must be a full SHA")
    seeds = iter(
        random.SystemRandom().sample(range(1, 2**31), len(PROFILES) * len(SIZES))
    )
    manifest = {
        "pin": pin,
        "drawn_at": datetime.now(timezone.utc).isoformat(),
        "pairs": [
            {"profile": profile, "size": size, "seed": next(seeds)}
            for profile in PROFILES
            for size in SIZES
        ],
    }
    with output.open("x") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")
    print(
        f"PASS recorded {len(manifest['pairs'])} independent seeds for pin {pin}",
        flush=True,
    )
    return 0


def audited_quarter(world, quarter, http):
    class TimedHttp(world.Http):
        def reset(self, body):
            started = monotonic()
            super().reset(body)
            s1.require(monotonic() - started <= 5, "simulator reset exceeded 5s")

    client = TimedHttp(f"http://{http.hostname}:{http.port}", limit=0.5)
    started = monotonic()
    try:
        trial = world.World(quarter, client, 4)
        result = trial.play()
        world.audit(trial)
        s1.require(client.slowest <= 0.5, "simulator exceeded ordinary response margin")
        return (
            result.loss,
            result.days,
            client.calls,
            client.slowest,
            monotonic() - started,
        )
    finally:
        client.close()


def score(image, materials, manifest_path, only_profile):
    sys.path.insert(0, str(materials.resolve(strict=True)))
    world = importlib.import_module("world_4")
    held = importlib.import_module("held")
    s1.equal(world.PROFILES, PROFILES, "supplied simulator profiles")
    manifest = json.loads(manifest_path.read_text())
    pairs = manifest["pairs"]
    wanted = [(profile, size) for profile in PROFILES for size in SIZES]
    s1.equal(
        [(row["profile"], row["size"]) for row in pairs],
        wanted,
        "manifest covers each pair",
    )
    s1.equal(
        len({row["seed"] for row in pairs}),
        len(wanted),
        "manifest uses distinct inputs",
    )
    print(f"SCORE PIN {manifest['pin']} SEEDS DRAWN {manifest['drawn_at']}", flush=True)
    print(
        "profile size seed baseline_loss optimized_loss score days baseline_calls optimized_calls baseline_peak_s optimized_peak_s baseline_wall_s optimized_wall_s",
        flush=True,
    )
    failures = 0
    for row in pairs:
        profile, size, seed = row["profile"], row["size"], row["seed"]
        if only_profile and profile != only_profile:
            continue

        def paired_run():
            sizes = (
                world.largest("shared" if profile == "interrupted" else profile)
                if size == "largest"
                else {}
            )
            quarter = world.make_quarter(seed, profile=profile, **sizes)
            s1.KNOWN_BEARERS.update(sim_bearers(quarter))
            results = []
            for policy in ("baseline", "optimized"):
                with service(image, policy) as (name, _, http):
                    results.append(audited_quarter(world, quarter, http))
                    check_logs(name)
            start_loss, days, start_calls, start_peak, start_wall = results[0]
            opt_loss, opt_days, opt_calls, opt_peak, opt_wall = results[1]
            s1.equal(opt_days, days, "paired quarter lengths")
            s1.require(
                start_loss > 0, "official score requires a positive starting loss"
            )
            points = held.quarter_score(opt_loss, start_loss)
            print(
                f"{profile} {size} {seed} {start_loss} {opt_loss} {points:.1f} {days} "
                f"{start_calls} {opt_calls} {start_peak:.4f} {opt_peak:.4f} {start_wall:.2f} {opt_wall:.2f}",
                flush=True,
            )
            s1.require(
                opt_loss <= start_loss,
                f"optimized loss exceeds baseline on {profile} {size} seed {seed}",
            )

        failures += probe(f"paired {profile} {size} seed {seed}", paired_run)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("smoke", "full"):
        command = commands.add_parser(mode)
        for image in ("image", "stage1_image", "stage2_image", "stage3_image"):
            command.add_argument(image)
        command.add_argument("--screenshots", type=Path)
    draw = commands.add_parser("draw-seeds")
    draw.add_argument("manifest", type=Path)
    draw.add_argument("--pin", required=True)
    benchmark = commands.add_parser("score")
    benchmark.add_argument("image")
    benchmark.add_argument("--simulator-dir", required=True, type=Path)
    benchmark.add_argument("--manifest", required=True, type=Path)
    benchmark.add_argument("--profile", choices=PROFILES)
    sample = commands.add_parser("sample")
    sample.add_argument("--cwd", type=Path, required=True)
    sample.add_argument("--container", required=True)
    sample.add_argument("sample_command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.mode == "draw-seeds":
        return draw_seeds(args.manifest, args.pin)
    if args.mode == "score":
        return score(args.image, args.simulator_dir, args.manifest, args.profile)
    if args.mode == "sample":
        command = args.sample_command
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            parser.error("sample requires the literal documented command")
        literal_sample(command, args.cwd)
        check_logs(args.container)
        return 0
    return carried(
        args.stage1_image,
        args.stage2_image,
        args.stage3_image,
        args.image,
        args.mode == "full",
        args.screenshots,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(s1.redacted(f"FAIL Stage 4 verification: {exc}"), flush=True)
        raise SystemExit(1) from None
