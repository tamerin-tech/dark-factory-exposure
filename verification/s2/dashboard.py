"""Verify the public Stage 2 dashboard in a browser, with keyboard and pointer."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect, sync_playwright

from http_suite import alert, artifact, reading, s1


VIEWPORTS = ((1280, 800, "keyboard"), (768, 900, "keyboard"), (360, 800, "keyboard"),
             (1280, 800, "pointer"))
SUMMARY = {
    "summary-day": "day",
    "summary-open-exposures": "open_exposures",
    "summary-overdue": "overdue",
    "summary-exploited-open": "exploited_open",
    "summary-risk": "risk",
}


def fixture(url):
    service = s1.StageCase()
    service.service = s1.Service(url)
    service.roles = {role: s1.fresh() for role in ("ops", "feed", "scanner", "A", "B")}
    fleet = [s1.deployment(f"screen:{number:02}", "A" if number % 2 else "B")
             for number in range(18)]
    service.reset(service.reset_body(fleet))
    packages = [("plain", "example", "1.2.0"), ("heron", "example", "1.2"),
                ("wren", "example", "1.2.0-rc.1")]
    for ecosystem, package, version in packages:
        service.post("/releases", "feed", artifact(ecosystem, package, version), 201)
        severity = 40 if ecosystem == "plain" else 90
        body = alert(ecosystem, package, f"{ecosystem}-alert", introduced=version, severity=severity)
        service.post("/advisories", "feed", body, 201)
    for row in fleet:
        service.post(f"/deployments/{row['deployment_id']}/scans", "scanner", reading(0, *packages))
    service.post("/advisories/heron-alert/exploited", "feed", {"day": 1})
    service.post("/plans", "ops", {"day": 8, "slots": 0}, 201)
    return service


def plain_text(locator, value):
    expect(locator).to_be_visible()
    expect(locator).to_have_text(str(value))
    actual = locator.inner_text().strip()
    if actual != str(value):
        raise AssertionError("dashboard field does not use the required literal format")


def tab_to(page, test_id):
    target = page.get_by_test_id(test_id)
    expect(target).to_be_visible()
    for _ in range(40):
        if target.evaluate("(node) => node === document.activeElement"):
            return target
        page.keyboard.press("Tab")
    raise AssertionError(f"{test_id} cannot be reached with Tab")


def select_control(page, test_id, method):
    if method == "keyboard":
        return tab_to(page, test_id)
    target = page.get_by_test_id(test_id)
    target.click()
    return target


def enter_credential(page, value, method):
    control = select_control(page, "dashboard-token", method)
    if method == "keyboard":
        page.keyboard.press("ControlOrMeta+a")
        page.keyboard.insert_text(value)
    else:
        control.fill(value)


def activate(page, test_id, method):
    select_control(page, test_id, method)
    if method == "keyboard":
        page.keyboard.press("Enter")


def choose_ecosystem(page, value, method):
    control = page.get_by_test_id("exposures-ecosystem")
    if method == "pointer":
        control.select_option(value)
    else:
        tab_to(page, "exposures-ecosystem")
        options = control.locator("option").evaluate_all("(rows) => rows.map((row) => row.value)")
        page.keyboard.press("Home")
        for _ in range(options.index(value)):
            page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
    expect(control).to_have_value(value)


def configuration(page):
    selector = page.get_by_test_id("exposures-ecosystem")
    expect(selector).to_be_visible()
    if selector.evaluate("(node) => node.tagName") != "SELECT":
        raise AssertionError("ecosystem control must be a select")
    values = selector.locator("option").evaluate_all("(nodes) => nodes.map((node) => node.value)")
    if sorted(values) != ["", "crane", "heron", "plain", "wren"]:
        raise AssertionError("ecosystem option values do not match the contract")


def rendered_rows(page, service, value):
    params = {"limit": 50}
    if value:
        params["ecosystem"] = value
    items = service.get("/exposures", **params)["exposures"]
    rows = [f"exposure-{row['deployment_id']}/{row['advisory_id']}" for row in items]
    container = page.get_by_test_id("exposures")
    if items:
        expect(container).to_be_visible()
    else:
        expect(container).to_be_attached()
    expect(container.locator(":scope > *")).to_have_count(len(rows))
    page.wait_for_function(
        """(expected) => Array.from(document.querySelector('[data-testid="exposures"]').children)
              .map((node) => node.getAttribute('data-testid')).join('|') === expected.join('|')""",
        arg=rows,
    )
    for row_id, item in zip(rows, items, strict=True):
        expect(page.get_by_test_id(row_id)).to_be_visible()
        expected = {
            "package": f"{item['ecosystem']} {item['package']}",
            "version": item["version"],
            "due": item["fix_by"],
            "state": ("exploited" if item["exploited"] else "overdue" if item["overdue"] else "open"),
        }
        for suffix, value in expected.items():
            plain_text(page.get_by_test_id(f"{row_id}-{suffix}"), value)
    return len(rows)


def rendered_summary(page, service):
    data = service.get("/summary")
    for test_id, key in SUMMARY.items():
        plain_text(page.get_by_test_id(test_id), data[key])
    expect(page.get_by_test_id("dashboard-error")).to_be_hidden()


def no_fleet(page):
    expect(page.locator('[data-testid^="summary-"]:visible')).to_have_count(0)
    expect(page.locator('[data-testid^="exposure-"]:visible')).to_have_count(0)


def no_overflow(page):
    if not page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"):
        raise AssertionError("the dashboard has viewport-wide horizontal overflow")


def capture(page, directory, size, state):
    if not directory:
        return
    token = page.get_by_test_id("dashboard-token")
    masks = [token] if token.evaluate("(node) => Boolean(node.value)") else []
    page.screenshot(path=str(directory / f"{size}-{state}.png"), mask=masks, full_page=False)


def loading_indicator(page):
    page.wait_for_function(
        r"""() => {
            const visible = node => node.getClientRects().length > 0 &&
                getComputedStyle(node).visibility === 'visible';
            const labels = [...document.querySelectorAll('[role=progressbar], progress, [role=status], [aria-live], [data-testid*="load"]')];
            return labels.some(node => visible(node) &&
                (node.matches('progress, [role=progressbar]') ||
                 /loading|refreshing/i.test(node.innerText || node.getAttribute('aria-label') || '') ||
                 /load/.test(node.getAttribute('data-testid') || ''))) ||
                 /\b(loading|refreshing)\b/i.test(document.body.innerText);
        }"""
    )


def wait_for_delayed(page, delayed):
    for _ in range(100):
        if delayed:
            return
        page.wait_for_timeout(10)
    raise AssertionError("the browser did not request protected fleet data")


def scenario(browser, base, width, height, method, screenshots):
    service = fixture(base)
    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()
    page.set_default_timeout(5000)
    page.set_default_navigation_timeout(5000)
    attempted_external = []
    delayed = []
    holding = set()
    origin = urlsplit(base).netloc

    def guard(route):
        address = urlsplit(route.request.url)
        if address.netloc != origin:
            attempted_external.append(True)
            route.abort()
        elif address.path in holding:
            delayed.append(route)
        else:
            route.continue_()

    context.route("**/*", guard)
    size = f"{width}x{height}-{method}"
    try:
        response = page.goto(base.rstrip("/") + "/dashboard")
        if response is None or response.status != 200:
            raise AssertionError("the unauthenticated dashboard did not return HTTP 200")
        token = page.get_by_test_id("dashboard-token")
        expect(token).to_be_visible()
        if token.evaluate("(node) => node.tagName") != "INPUT":
            raise AssertionError("the dashboard token control must be an input")
        no_fleet(page)
        expect(page.get_by_test_id("dashboard-error")).to_be_hidden()
        no_overflow(page)
        capture(page, screenshots, size, "initial")
        if method == "keyboard":
            tab_to(page, "dashboard-token")
            if not token.evaluate("(node) => node.matches(':focus-visible')"):
                raise AssertionError("the token input has no keyboard focus state")
            capture(page, screenshots, size, "keyboard-focus")

        enter_credential(page, service.roles["ops"], method)
        holding = {"/summary", "/exposures"}
        activate(page, "dashboard-open", method)
        loading_indicator(page)
        no_fleet(page)
        capture(page, screenshots, size, "loading")
        wait_for_delayed(page, delayed)
        holding.clear()
        for route in delayed:
            route.continue_()
        delayed.clear()
        rendered_summary(page, service)
        configuration(page)
        if page.get_by_test_id("exposures-ecosystem").input_value() != "":
            choose_ecosystem(page, "", method)
        if rendered_rows(page, service, "") != 50:
            raise AssertionError("fixture must exercise the first-50 display")
        no_overflow(page)
        capture(page, screenshots, size, "fleet")
        if screenshots and width < 681:
            page.get_by_test_id("exposures").locator(":scope > *").first.scroll_into_view_if_needed()
            capture(page, screenshots, size, "fleet-rows")

        choose_ecosystem(page, "heron", method)
        rendered_rows(page, service, "heron")
        capture(page, screenshots, size, "filtered")
        choose_ecosystem(page, "crane", method)
        if rendered_rows(page, service, "crane"):
            raise AssertionError("the crane filter should be empty in this fixture")
        capture(page, screenshots, size, "empty")

        for ecosystem in ("plain", "wren", "heron"):
            choose_ecosystem(page, ecosystem, method)
            rendered_rows(page, service, ecosystem)
        service.post("/advisories", "feed", alert("heron", "example", "A-refresh", day=9), 201)
        activate(page, "dashboard-refresh", method)
        expect(page.get_by_test_id("exposures-ecosystem")).to_have_value("heron")
        rendered_summary(page, service)
        rendered_rows(page, service, "heron")
        capture(page, screenshots, size, "refreshed")

        holding.add("/exposures")
        previous = service.get("/exposures", limit=50, ecosystem="heron")
        activate(page, "dashboard-refresh", method)
        wait_for_delayed(page, delayed)
        holding.clear()
        selector = page.get_by_test_id("exposures-ecosystem")
        can_switch_while_pending = selector.is_enabled()
        if can_switch_while_pending:
            choose_ecosystem(page, "wren", method)
            rendered_rows(page, service, "wren")
        for route in delayed:
            try:
                route.fulfill(status=200, json=previous)
            except PlaywrightError:
                # A controller may cancel an obsolete request instead of consuming its answer.
                pass
        delayed.clear()
        if not can_switch_while_pending:
            expect(selector).to_be_enabled()
            choose_ecosystem(page, "wren", method)
        page.wait_for_timeout(100)
        expect(selector).to_have_value("wren")
        rendered_rows(page, service, "wren")

        for label, value in (("missing", ""), ("unauthenticated", s1.fresh()),
                             ("forbidden", service.roles["A"])):
            enter_credential(page, value, method)
            activate(page, "dashboard-open", method)
            error = page.get_by_test_id("dashboard-error")
            expect(error).to_be_visible()
            if not error.inner_text().strip():
                raise AssertionError("token error is visible without a message")
            if value and value in error.inner_text():
                raise AssertionError("token error echoes the credential")
            no_fleet(page)
            capture(page, screenshots, size, label)
        enter_credential(page, service.roles["ops"], method)
        activate(page, "dashboard-open", method)
        rendered_summary(page, service)

        large_day = 10**32 + 17
        service.post("/advisories", "feed",
                     alert("heron", "example", "A-exact", day=large_day, severity=91), 201)
        choose_ecosystem(page, "heron", method)
        activate(page, "dashboard-refresh", method)
        rendered_summary(page, service)
        rendered_rows(page, service, "heron")
        no_overflow(page)
        capture(page, screenshots, size, "exact-integers")
        if screenshots and width < 681:
            page.get_by_test_id("exposures").locator(":scope > *").first.scroll_into_view_if_needed()
            capture(page, screenshots, size, "exact-integer-rows")
        if attempted_external:
            raise AssertionError("the dashboard attempted to load a resource from another host")
        print(f"Dashboard {size} passed", flush=True)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--screenshot-dir", type=Path)
    parser.add_argument("--browser", help="Chromium executable path if supplied separately")
    parser.add_argument("--smoke", action="store_true", help="run the desktop keyboard checks")
    args = parser.parse_args()
    if args.screenshot_dir:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser)
        try:
            for width, height, method in (VIEWPORTS[:1] if args.smoke else VIEWPORTS):
                scenario(browser, args.url, width, height, method, args.screenshot_dir)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
