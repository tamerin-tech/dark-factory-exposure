"""Playwright acceptance checks for the Stage 2 dashboard and sample-data entry point."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from api import (
    ECOSYSTEMS,
    disclose,
    exposures,
    installed,
    publication,
    publish,
    scan,
    s1,
)


SUMMARY_IDS = {
    "day": "summary-day",
    "open_exposures": "summary-open-exposures",
    "overdue": "summary-overdue",
    "exploited_open": "summary-exploited-open",
    "risk": "summary-risk",
}
WINDOWS = ((390, 844), (768, 1024), (1440, 900))
WAIT_MS = 3000
BUSY = re.compile(
    r"\b(load(?:ing)?|read(?:ing)?|refresh(?:ing)?|fetch(?:ing)?|updating)\b", re.I
)
STALE = re.compile(r"out of date|out-of-date|stale|last successful", re.I)


def prepare(http):
    """Generate three exposure states, all ecosystems and a deliberately shortened first page."""
    http.reset()
    versions = {
        "plain": "1.2.0",
        "heron": "0!1.2.0rc1",
        "wren": "1.2.0-rc.2+fixture",
        "crane": "2:0.9~rc1-1",
    }
    packages = []
    for ecosystem, version in versions.items():
        publish(http, ecosystem, version)
        packages.append(installed("lib-test", version, ecosystem))
    scan(http, "D1", packages)
    for index in range(58):
        eco = ECOSYSTEMS[index % len(ECOSYSTEMS)]
        severity = 90 if index in (0, 1) else 70
        disclose(http, publication(f"A{index:03d}", eco, None, None, severity=severity))
    s1.good(
        http.post("/advisories/A000/exploited", "feed", {"day": 1}),
        200,
        "browser fixture exploitation flag",
    )
    s1.good(
        http.post(s1.PLAN, "ops", {"day": 8, "slots": 0}), 201, "browser fixture day"
    )


def keyboard_focus(page, locator, *, limit=80):
    expect(locator).to_be_visible(timeout=WAIT_MS)
    for _ in range(limit):
        if locator.evaluate("(el) => el === document.activeElement"):
            return
        page.keyboard.press("Tab")
    raise AssertionError("interactive dashboard control could not be reached with Tab")


def keyboard_activate(page, locator):
    keyboard_focus(page, locator)
    page.keyboard.press("Enter")


def enter_credential(page, value):
    control = page.get_by_test_id("dashboard-token")
    keyboard_focus(page, control)
    page.keyboard.press("Control+a")
    if value:
        page.keyboard.type(value)
    else:
        page.keyboard.press("Backspace")
    s1.require(control.input_value() == value, "keyboard editing the credential failed")


def choose(page, value):
    control = page.get_by_test_id("exposures-ecosystem")
    positions = control.locator("option").evaluate_all(
        "(options) => options.map((option) => option.value)"
    )
    s1.equal(len(positions), 5, "exact filter option count")
    s1.equal(set(positions), {"", *ECOSYSTEMS}, "exact filter option values")
    keyboard_focus(page, control)
    page.keyboard.press("Home")
    for _ in range(positions.index(value)):
        page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(control).to_have_value(value, timeout=WAIT_MS)


def no_fleet(page):
    visible = page.locator(
        '[data-testid^="summary-"]:visible, [data-testid^="exposure-"]:visible'
    )
    expect(visible).to_have_count(0, timeout=WAIT_MS)


def visible_text(locator):
    return [row.inner_text() for row in locator.all() if row.is_visible()]


def busy_sign(page):
    controls = [
        page.get_by_test_id("dashboard-open"),
        page.get_by_test_id("dashboard-refresh"),
    ]
    status = visible_text(page.get_by_role("status")) + visible_text(
        page.get_by_role("alert")
    )
    status += [
        control.inner_text()
        for control in controls
        if control.is_visible() and not control.is_enabled()
    ]
    explicitly_busy = page.locator('[aria-busy="true"]:visible').count() > 0
    loading_text = any(
        BUSY.search(text) and text.lower().strip() != "refresh" for text in status
    )
    visible_busy_text = any(
        BUSY.search(text) and text.lower().strip() not in {"refresh", "read", "load"}
        for text in visible_text(page.get_by_text(BUSY, exact=False))
    )
    s1.require(
        loading_text or (explicitly_busy and visible_busy_text),
        "pending dashboard request has no visible loading indication",
    )


def short_list_count(page, shown, total):
    content = page.locator("body").inner_text()
    expected = re.compile(rf"\b{shown}\s*(?:\b(?:of|out of)\b|/)\s*{total}\b", re.I)
    s1.require(
        expected.search(content) is not None,
        "shortened list omits the shown and total counts",
    )


def expected_fleet(http, ecosystem):
    summary = s1.good(http.get(s1.SUMMARY, "ops"), 200, "browser summary oracle")
    params = {"ecosystem": ecosystem} if ecosystem else {}
    return summary, exposures(http, limit=500, **params)


def compare_fleet(page, summary, all_rows, *, exact_counts=True):
    rows = all_rows[:50]
    for key, selector in SUMMARY_IDS.items():
        node = page.get_by_test_id(selector)
        expect(node).to_be_visible(timeout=WAIT_MS)
        expect(node).to_have_text(str(summary[key]), timeout=WAIT_MS)
        s1.equal(
            node.text_content(), str(summary[key]), f"{selector} plain decimal text"
        )
    parent = page.get_by_test_id("exposures")
    children = parent.locator(":scope > *")
    expect(children).to_have_count(len(rows), timeout=WAIT_MS)
    selected = [
        f"exposure-{item['deployment_id']}/{item['advisory_id']}" for item in rows
    ]
    if selected:
        expect(children.nth(0)).to_have_attribute(
            "data-testid", selected[0], timeout=WAIT_MS
        )
    s1.equal(
        children.evaluate_all("(rows) => rows.map((row) => row.dataset.testid)"),
        selected,
        "dashboard exposure row order",
    )
    for node_id, item in zip(selected, rows):
        state = (
            "exploited"
            if item["exploited"]
            else "overdue"
            if item["overdue"]
            else "open"
        )
        for part, value in (
            ("package", f"{item['ecosystem']} {item['package']}"),
            ("version", item["version"]),
            ("due", str(item["fix_by"])),
            ("state", state),
        ):
            field = page.get_by_test_id(f"{node_id}-{part}")
            expect(field).to_be_visible(timeout=WAIT_MS)
            s1.equal(field.text_content(), value, f"dashboard field {node_id}-{part}")
    if exact_counts and len(all_rows) > len(rows):
        short_list_count(page, len(rows), len(all_rows))


def wait_pending(page, held):
    deadline = monotonic() + WAIT_MS / 1000
    while not held and monotonic() < deadline:
        page.wait_for_timeout(10)
    s1.require(held, "dashboard did not send the expected API request")


def screenshot(page, folder, name):
    width = page.viewport_size["width"]
    overflow = page.evaluate(
        "() => document.documentElement.scrollWidth > window.innerWidth"
    )
    s1.require(not overflow, f"horizontal page overflow at {width}px in {name}")
    page.screenshot(
        path=str(folder / f"{width}-{name}.png"), animations="disabled", full_page=False
    )


def park_summary(page):
    held = []
    page.route("**/summary", lambda route: held.append(route))
    return held


def finish_summary(page, held, *, fail=False):
    wait_pending(page, held)
    if fail:
        held.pop(0).fulfill(
            status=503,
            content_type="application/json",
            body='{"error":{"code":"unavailable","message":"Try again"}}',
        )
    else:
        held.pop(0).continue_()
    page.unroute("**/summary")


def check_note(page):
    sentence = re.compile(r"fleet|exposure|advisory|deploy|risk", re.I)
    instructional = re.compile(r"token|credential|enter|open|read", re.I)
    for node in page.locator("p, [role=note]").all():
        if node.is_visible():
            text = node.inner_text()
            if sentence.search(text) and instructional.search(text):
                return
    raise AssertionError(
        "initial dashboard lacks a note that explains its purpose and next action"
    )


def fetch_again(http, day):
    s1.good(
        http.post(s1.PLAN, "ops", {"day": day, "slots": 0}),
        201,
        "advance summary before dashboard refresh",
    )


def check_race(page, first, second, expected):
    """Hold the old filter response and let the new filter response finish first."""
    held = []
    pattern = "**/exposures*"

    def intercept(route):
        args = parse_qs(urlsplit(route.request.url).query, keep_blank_values=True)
        if args.get("ecosystem") == [first]:
            held.append(route)
        else:
            route.continue_()

    page.route(pattern, intercept)
    choose(page, first)
    wait_pending(page, held)
    choose(page, second)
    compare_fleet(page, *expected)
    held.pop(0).continue_()
    page.unroute(pattern)
    page.wait_for_timeout(150)
    compare_fleet(page, *expected)


def dashboard_states(browser, url, http, folder, width, height, *, dark=False):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        color_scheme="dark" if dark else "light",
        reduced_motion="reduce" if dark else "no-preference",
    )
    try:
        page = context.new_page()
        request_urls = []
        console = []
        page.on("request", lambda request: request_urls.append(request.url))
        page.on("console", lambda message: console.append(message.text))
        role = s1.caller("ops")
        nonops = s1.caller("team1")
        page.goto(f"{url}/dashboard", wait_until="load")
        open_button = page.get_by_test_id("dashboard-open")
        refresh = page.get_by_test_id("dashboard-refresh")
        token = page.get_by_test_id("dashboard-token")
        error = page.get_by_test_id("dashboard-error")
        label = "-dark-reduced" if dark else ""
        no_fleet(page)
        check_note(page)
        expect(token).to_have_attribute("type", "password", timeout=WAIT_MS)
        keyboard_focus(page, token)
        screenshot(page, folder, f"initial{label}")
        enter_credential(page, nonops)
        keyboard_activate(page, open_button)
        expect(error).to_be_visible(timeout=WAIT_MS)
        s1.require(
            error.inner_text().strip(), "invalid token has no explanatory message"
        )
        no_fleet(page)
        screenshot(page, folder, f"invalid{label}")
        enter_credential(page, s1.caller("unknown"))
        keyboard_activate(page, open_button)
        expect(error).to_be_visible(timeout=WAIT_MS)
        no_fleet(page)

        enter_credential(page, role)
        show = page.get_by_role("button", name=re.compile(r"^show(?:\s|$)", re.I))
        hide = page.get_by_role("button", name=re.compile(r"^hide(?:\s|$)", re.I))
        keyboard_activate(page, show)
        expect(token).to_have_attribute("type", "text", timeout=WAIT_MS)
        keyboard_activate(page, hide)
        expect(token).to_have_attribute("type", "password", timeout=WAIT_MS)
        held = park_summary(page)
        keyboard_activate(page, open_button)
        wait_pending(page, held)
        busy_sign(page)
        no_fleet(page)
        screenshot(page, folder, f"loading{label}")
        finish_summary(page, held)
        compare_fleet(page, *expected_fleet(http, ""))
        expect(error).to_be_hidden(timeout=WAIT_MS)
        screenshot(page, folder, f"fleet{label}")

        for ecosystem in (*ECOSYSTEMS, ""):
            choose(page, ecosystem)
            pair = expected_fleet(http, ecosystem)
            compare_fleet(page, *pair)
        choose(page, "crane")
        old = expected_fleet(http, "crane")
        compare_fleet(page, *old)
        day = old[0]["day"] + 1
        fetch_again(http, day)
        held = park_summary(page)
        keyboard_activate(page, refresh)
        wait_pending(page, held)
        compare_fleet(page, *old)
        busy_sign(page)
        screenshot(page, folder, f"refreshing{label}")
        finish_summary(page, held, fail=True)
        expect(page.get_by_text(STALE, exact=False).first).to_be_visible(
            timeout=WAIT_MS
        )
        compare_fleet(page, *old)
        screenshot(page, folder, f"stale{label}")
        retry = page.get_by_role("button", name=re.compile(r"retry|try again", re.I))
        keyboard_activate(
            page, retry.first if retry.count() and retry.first.is_visible() else refresh
        )
        compare_fleet(page, *expected_fleet(http, "crane"))
        expect(page.get_by_test_id("exposures-ecosystem")).to_have_value(
            "crane", timeout=WAIT_MS
        )
        s1.require(token.input_value() == role, "refresh changed the credential")

        check_race(page, "heron", "wren", expected_fleet(http, "wren"))
        screenshot(page, folder, f"recovered{label}")
        http.reset()
        keyboard_activate(page, refresh)
        compare_fleet(page, *expected_fleet(http, "wren"))
        screenshot(page, folder, f"empty{label}")
        host = urlsplit(url).netloc
        request_hosts = {
            urlsplit(address).netloc
            for address in request_urls
            if address.startswith(("http:", "https:"))
        }
        s1.equal(request_hosts, {host}, "dashboard fetches only same-origin hosts")
        s1.require(
            all(
                not any(
                    value in address for value in (role, nonops, s1.caller("unknown"))
                )
                for address in request_urls
            ),
            "credential present in browser URL",
        )
        s1.require(
            all(
                not any(
                    value in message for value in (role, nonops, s1.caller("unknown"))
                )
                for message in console
            ),
            "credential printed in browser console",
        )
    finally:
        context.close()


def run_dashboard(url, screenshots):
    http = s1.Http(url)
    screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for width, height in WINDOWS:
                prepare(http)
                dashboard_states(browser, url, http, screenshots, width, height)
                print(
                    f"PASS keyboard and responsive dashboard {width}×{height} light",
                    flush=True,
                )
            prepare(http)
            dashboard_states(browser, url, http, screenshots, *WINDOWS[-1], dark=True)
            print(
                "PASS keyboard and dashboard dark mode with reduced motion", flush=True
            )
        finally:
            browser.close()


def check_sample(command, cwd):
    """Run the documented sample command and use its output without retaining the credential."""
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=30, check=False
    )
    s1.equal(result.returncode, 0, "documented sample command exit")
    output = result.stdout
    url_match = re.search(
        r"http://(?:127\.0\.0\.1|localhost):[0-9]+/dashboard\b", output
    )
    s1.require(url_match is not None, "sample output has no dashboard URL")
    candidates = re.findall(
        r"(?im)^.*(?:token|credential)(?:[ \t]*[:=][ \t]*|[ \t]+)([^\s]+)[ \t]*$",
        output,
    )
    s1.require(candidates, "sample output has no labelled ops credential")
    credential = candidates[-1].strip("\"'")
    s1.KNOWN_BEARERS.add(credential)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            page.goto(url_match.group(0), wait_until="load")
            no_fleet(page)
            enter_credential(page, credential)
            keyboard_activate(page, page.get_by_test_id("dashboard-open"))
            expect(page.get_by_test_id("summary-open-exposures")).to_be_visible(
                timeout=WAIT_MS
            )
            expect(page.get_by_test_id("dashboard-error")).to_be_hidden(timeout=WAIT_MS)
            rows = page.get_by_test_id("exposures").locator(":scope > *")
            expect(rows.first).to_be_visible(timeout=WAIT_MS)
            s1.require(
                rows.count() == 50,
                "sample data should demonstrate a shortened exposure list",
            )
            states = page.locator(
                '[data-testid^="exposure-"][data-testid$="-state"]'
            ).all_text_contents()
            s1.equal(
                set(states),
                {"open", "overdue", "exploited"},
                "sample opens all exposure states",
            )
            for eco in ECOSYSTEMS:
                choose(page, eco)
                page.wait_for_function(
                    """(ecosystem) => {
                        const fields = Array.from(document.querySelectorAll(
                            '[data-testid="exposures"] [data-testid$="-package"]'
                        ));
                        return fields.length > 0 && fields.every(
                            field => field.textContent.startsWith(ecosystem + ' ')
                        );
                    }""",
                    arg=eco,
                    timeout=WAIT_MS,
                )
                packages = rows.locator('[data-testid$="-package"]').all_text_contents()
                s1.require(
                    packages and all(name.startswith(f"{eco} ") for name in packages),
                    "sample demonstrates each ecosystem filter",
                )
        finally:
            browser.close()
    print(
        "PASS one documented sample command opened all ecosystems and exposure states",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("screenshots", type=Path)
    args = parser.parse_args()
    run_dashboard(args.url, args.screenshots)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(s1.redacted(f"FAIL dashboard: {error}"), flush=True)
        sys.exit(1)
