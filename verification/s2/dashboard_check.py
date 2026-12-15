"""Exercise the operations dashboard with Playwright Chromium and disposable HTTP state."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from api_check import ECOSYSTEMS, named, versioned
from http_check import Http, advisory, deployment, fleet


SUMMARY_TEST_IDS = {
    "day": "summary-day",
    "open_exposures": "summary-open-exposures",
    "overdue": "summary-overdue",
    "exploited_open": "summary-exploited-open",
    "risk": "summary-risk",
}
SCREENS = [(390, 844), (768, 900), (1440, 900)]
SIGNED_OUT_DATA = '[data-testid^="summary-"]:visible, [data-testid^="exposure-"]:visible'


def checked(reply, status):
    if reply.status != status:
        raise AssertionError(f"HTTP fixture expected status {status}, got {reply.status}")
    return reply.body


def seed(api):
    checked(api.post("/_test/reset", body=fleet([deployment("D:dash")])), 204)
    versions = {"crane": "1.02-0", "heron": "0!1.0", "plain": "1.2.3", "wren": "1.2.3+display.07"}
    scan = [versioned(ecosystem, version) for ecosystem, version in versions.items()]
    for package in scan:
        checked(api.post("/releases", "f0", {**package, "day": 0}), 201)
    checked(api.post("/deployments/D:dash/scans", "s0", {"day": 0, "packages": scan}), 200)
    for index in range(64):
        ecosystem = ECOSYSTEMS[index % len(ECOSYSTEMS)]
        severity = (95, 90, 40, 70)[index % len(ECOSYSTEMS)]
        body = {**advisory(f"A:{index:03}", severity=severity,
                          ranges=[{"introduced": None, "fixed": None}]), **named(ecosystem)}
        checked(api.post("/advisories", "f0", body), 201)
    checked(api.post("/advisories/A:000/exploited", "f0", {"day": 8}), 200)


def tab_to(page, target):
    for _ in range(32):
        if target.evaluate("(node) => node === document.activeElement"):
            return
        page.keyboard.press("Tab")
    raise AssertionError(f"Keyboard navigation did not reach {target}")


def act(page, method, target, value=None):
    if method == "mouse":
        if value is None:
            target.click()
        else:
            target.click()
            target.fill(value)
        return
    tab_to(page, target)
    if value is None:
        page.keyboard.press("Enter")
    else:
        page.keyboard.press("Control+a")
        page.keyboard.press("Backspace")
        page.keyboard.type(value)


def choose(page, method, selector, ecosystem):
    if method == "mouse":
        selector.select_option(value=ecosystem)
    else:
        tab_to(page, selector)
        indices = selector.locator("option").evaluate_all("(nodes) => nodes.map((node) => node.value)")
        page.keyboard.press("Home")
        for _ in range(indices.index(ecosystem)):
            page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
    expect(selector).to_have_value(ecosystem)


def hidden_fleet(page):
    expect(page.locator(SIGNED_OUT_DATA)).to_have_count(0)
    container = page.get_by_test_id("exposures")
    if container.count() and container.is_visible():
        expect(container.locator(":scope > *:visible")).to_have_count(0)


def render_check(page, api, ecosystem):
    summary = checked(api.get("/summary", "o0"), 200)
    for field, test_id in SUMMARY_TEST_IDS.items():
        node = page.get_by_test_id(test_id)
        expect(node).to_be_visible()
        expect(node).to_have_text(str(summary[field]))
        assert node.inner_text().strip() == str(summary[field]), test_id
    query = {"limit": 50}
    if ecosystem:
        query["ecosystem"] = ecosystem
    fleet_rows = checked(api.get("/exposures?" + urlencode(query), "o0"), 200)["exposures"]
    container = page.get_by_test_id("exposures")
    rows = container.locator(":scope > *")
    expect(rows).to_have_count(len(fleet_rows))
    for index, entry in enumerate(fleet_rows):
        name = f"exposure-{entry['deployment_id']}/{entry['advisory_id']}"
        row = rows.nth(index)
        expect(row).to_have_attribute("data-testid", name)
        state = "exploited" if entry["exploited"] else "overdue" if entry["overdue"] else "open"
        values = {"package": f"{entry['ecosystem']} {entry['package']}",
                  "version": entry["version"], "due": str(entry["fix_by"]), "state": state}
        for suffix, value in values.items():
            child = row.get_by_test_id(f"{name}-{suffix}")
            expect(child).to_be_visible()
            expect(child).to_have_text(value)
            assert child.inner_text().strip() == value, f"{name}-{suffix}"
    expect(page.get_by_test_id("dashboard-error")).to_be_hidden()
    return fleet_rows


def geometry(page):
    evidence = page.evaluate("""() => {
        const root = document.documentElement;
        const labels = [...document.querySelectorAll(
          '[data-testid^="summary-"], [data-testid$="-state"], [data-testid="dashboard-error"]')];
        const visible = labels.filter(node => node.getClientRects().length && node.textContent.trim()
                                               && getComputedStyle(node).visibility === "visible");
        return {
          pageWidth: root.scrollWidth,
          viewportWidth: innerWidth,
          labeledColors: [...new Set(visible.slice(0, 12).map(node => {
            let background = node;
            while (background.parentElement &&
                   getComputedStyle(background).backgroundColor === "rgba(0, 0, 0, 0)")
              background = background.parentElement;
            return getComputedStyle(node).color + " on " + getComputedStyle(background).backgroundColor;
          }))]
        };
    }""")
    if evidence["pageWidth"] > evidence["viewportWidth"] + 1:
        raise AssertionError(f"Dashboard has horizontal document overflow: {evidence}")
    return evidence


def scenario(browser, base, output, viewport, method):
    width, height = viewport
    context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
    page = context.new_page()
    page.set_default_timeout(4000)
    api = Http(base)
    cross_origin = []
    script_errors = []
    local_requests = set()
    origin = urlsplit(base)

    def observe(route):
        url = urlsplit(route.request.url)
        if (url.scheme, url.netloc) != (origin.scheme, origin.netloc):
            cross_origin.append(f"{url.scheme}://{url.netloc}")
            route.abort()
        else:
            local_requests.add(url.path)
            route.continue_()

    def capture(stage):
        path = output / f"{width}x{height}-{method}-{stage}.png"
        page.screenshot(path=path, animations="disabled")

    page.on("pageerror", lambda error: script_errors.append(type(error).__name__))
    page.route("**/*", observe)
    try:
        seed(api)
        response = page.goto(base.rstrip("/") + "/dashboard", wait_until="networkidle")
        assert response and response.status == 200, "dashboard must load before authentication"
        token_field = page.get_by_test_id("dashboard-token")
        open_button = page.get_by_test_id("dashboard-open")
        refresh = page.get_by_test_id("dashboard-refresh")
        selector = page.get_by_test_id("exposures-ecosystem")
        alert = page.get_by_test_id("dashboard-error")
        expect(token_field).to_be_visible()
        expect(open_button).to_be_visible()
        hidden_fleet(page)
        capture("initial")
        initial_geometry = geometry(page)

        act(page, method, token_field, "bad")
        act(page, method, open_button)
        expect(alert).to_be_visible()
        assert alert.inner_text().strip(), "invalid token state must give a message"
        hidden_fleet(page)
        capture("invalid")
        error_geometry = geometry(page)

        act(page, method, token_field, "o0")
        act(page, method, open_button)
        expect(selector).to_be_visible()
        choices = selector.locator("option").evaluate_all("(nodes) => nodes.map(node => node.value)")
        assert len(choices) == 5 and set(choices) == {"", *ECOSYSTEMS}, choices
        choose(page, method, selector, "")
        rows = render_check(page, api, "")
        assert len(rows) == 50
        assert {r["ecosystem"] for r in rows} == set(ECOSYSTEMS)
        assert any(r["overdue"] and r["exploited"] for r in rows)
        capture("fleet")
        fleet_geometry = geometry(page)

        for ecosystem in (*ECOSYSTEMS, "", "crane"):
            choose(page, method, selector, ecosystem)
            rows = render_check(page, api, ecosystem)
            assert len(rows) == (50 if not ecosystem else 16)

        extra = {**advisory("A:999", severity=90, day=9,
                           ranges=[{"introduced": None, "fixed": None}]), **named("crane")}
        checked(api.post("/advisories", "f0", extra), 201)
        act(page, method, refresh)
        expect(token_field).to_have_value("o0")
        expect(selector).to_have_value("crane")
        assert len(render_check(page, api, "crane")) == 17
        capture("refreshed-crane")

        act(page, method, token_field, "u0")
        act(page, method, open_button)
        expect(alert).to_be_visible()
        assert alert.inner_text().strip(), "known unauthorized caller must give a message"
        hidden_fleet(page)
        capture("forbidden-after-success")

        checked(api.post("/_test/reset", body=fleet([deployment("D:dash")])), 204)
        act(page, method, token_field, "o0")
        act(page, method, open_button)
        assert render_check(page, api, selector.input_value()) == []
        capture("authorized-empty")
        assert not cross_origin, f"Cross-origin requests: {cross_origin}"
        assert not script_errors, f"Browser JavaScript exceptions: {script_errors}"
        print(json.dumps({"status": "passed", "method": method, "viewport": viewport,
                          "geometry": [initial_geometry, error_geometry, fleet_geometry],
                          "local_paths": sorted(local_requests), "external_requests": 0}), flush=True)
    except Exception:
        capture("failure")
        raise
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--screenshots", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            for viewport in (SCREENS[:1] if args.smoke else SCREENS):
                for method in (("keyboard",) if args.smoke else ("keyboard", "mouse")):
                    scenario(browser, args.url, args.screenshots, viewport, method)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
