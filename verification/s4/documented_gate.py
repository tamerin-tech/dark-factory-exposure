"""Run the literal Stage 4 build, sample and quality commands."""

import importlib.util
import stat
import sys
from pathlib import Path


PREVIOUS = Path(__file__).resolve().parents[1] / "s2"
sys.path.insert(0, str(PREVIOUS))
spec = importlib.util.spec_from_file_location(
    "s2_documented_gate", PREVIOUS / "documented_gate.py"
)
instructions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instructions)
instructions.__doc__ = __doc__
for field in ("CONTAINER", "VOLUME", "START", "SAMPLE", "COPY", "TEST"):
    setattr(
        instructions, field, getattr(instructions, field).replace("stage-2", "stage-4")
    )


def sample_changes(verifier, current, rows):
    checked = set()
    amended = accepted = False
    for day in range(current, max(-1, current - 180), -1):
        accepted |= any(row["accepted_until"] is not None for row in rows)
        for row in rows:
            identifier = row["advisory_id"]
            if amended or identifier in checked:
                continue
            checked.add(identifier)
            advisory = verifier.get(f"/advisories/{identifier}")["advisory"]
            amended = advisory["amended_day"] is not None
        if accepted and amended:
            break
        if day:
            rows = verifier.exposures(as_of=day - 1, limit=500)
    return amended, accepted


def sample_browser(base, destination, screenshots):
    access = destination / instructions.LOCAL
    remote_mode = instructions.docker(
        "exec", instructions.CONTAINER, "stat", "-c", "%a", instructions.FROM
    )
    if (
        remote_mode.stdout.strip() != "600"
        or stat.S_IMODE(access.stat().st_mode) != 0o600
    ):
        raise RuntimeError("the sample access file must be mode 0600")
    credential = access.read_text().strip()
    if not credential:
        raise RuntimeError("the sample access file is empty")
    verifier = instructions.s1.StageCase()
    verifier.service = instructions.s1.Service(base)
    verifier.roles = {"ops": credential}
    day = verifier.get("/summary")["day"]
    records = verifier.exposures(limit=500)
    amended, accepted = sample_changes(verifier, day, records)
    if not (amended and accepted):
        raise RuntimeError(
            "sample amendment and acceptance were not both observable through the API"
        )
    if records != verifier.exposures(as_of=day, known=day, limit=500):
        raise RuntimeError(
            "the sample's current and latest-known exposure reads differ"
        )

    screenshots.mkdir(parents=True, exist_ok=True)
    with instructions.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.set_default_timeout(5000)
            opened = page.goto(base + "/dashboard")
            if opened is None or opened.status != 200:
                raise RuntimeError(
                    "the documented dashboard URL did not return HTTP 200"
                )
            instructions.no_fleet(page)
            instructions.enter_credential(page, credential, "keyboard")
            instructions.activate(page, "dashboard-open", "keyboard")
            instructions.rendered_summary(page, verifier)
            instructions.rendered_rows(page, verifier, "")
            instructions.no_overflow(page)
            instructions.capture(
                page, screenshots, "1280x800-documented-sample", "fleet"
            )
            if records:
                ecosystem = records[0]["ecosystem"]
                instructions.choose_ecosystem(page, ecosystem, "keyboard")
                instructions.rendered_rows(page, verifier, ecosystem)
                instructions.capture(
                    page, screenshots, "1280x800-documented-sample", "filtered"
                )
        finally:
            browser.close()
    print(
        f"Sample dashboard showed {len(records)} exposures. Verified amendment and acceptance through HTTP.",
        flush=True,
    )
    return credential


instructions.sample_browser = sample_browser

if __name__ == "__main__":
    raise SystemExit(instructions.main())
