"""Exercise the Stage 3 history controls and ancestry through keyboard-only Chromium."""

from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from cases import s1, s2, seed_history
import dashboard as prior


DAY_NAME = re.compile(
    r"as[ -]of|histor(?:y|ical) day|past day|snapshot day|fleet day", re.I
)
DAY_ACTION = re.compile(
    r"apply(?: date| day)?|read (?:this|selected) day|view (?:history|day)|go to day",
    re.I,
)


def day_control(page):
    inputs = page.get_by_label(DAY_NAME).and_(page.locator("input"))
    if inputs.count() == 0:
        inputs = page.locator(
            'input[name="as_of"], input[data-testid*="as-of"], input[data-testid*="history-day"]'
        )
    expect(inputs.first).to_be_visible(timeout=prior.WAIT_MS)
    return inputs.first


def update_day(page, value):
    control = day_control(page)
    prior.keyboard_focus(page, control)
    page.keyboard.press("Control+a")
    if value:
        page.keyboard.type(str(value))
    else:
        page.keyboard.press("Backspace")
    action = page.get_by_role("button", name=DAY_ACTION)
    if action.count() and action.first.is_visible() and action.first.is_enabled():
        prior.keyboard_activate(page, action.first)
    else:
        page.keyboard.press("Enter")
        refresh = page.get_by_test_id("dashboard-refresh")
        if refresh.is_visible() and refresh.is_enabled():
            prior.keyboard_activate(page, refresh)


def current_view(page):
    action = page.get_by_role(
        "button", name=re.compile(r"(current|latest)(?: data| view| day| fleet)?", re.I)
    )
    if action.count() and action.first.is_visible() and action.first.is_enabled():
        prior.keyboard_activate(page, action.first)
    else:
        update_day(page, "")


def oracle(http, day=None, *, ecosystem="heron"):
    filters = {} if day is None else {"as_of": day}
    site = s1.SUMMARY if day is None else s1.query(s1.SUMMARY, **filters)
    summary = s1.good(http.get(site, "ops"), 200, "browser historical summary oracle")
    rows = s2.exposures(http, ecosystem=ecosystem, **filters)
    return summary, rows


def verify_via(page, rows):
    for item in rows:
        row = page.get_by_test_id(
            f"exposure-{item['deployment_id']}/{item['advisory_id']}"
        )
        text = row.inner_text()
        for name in item["via"]:
            s1.require(
                re.search(rf"\b{re.escape(name)}\b", text),
                f"ancestry {name} absent from exposure row {item['deployment_id']}/{item['advisory_id']}",
            )
        if len(item["via"]) > 1:
            lhs, rhs = item["via"][:2]
            s1.require(
                text.index(lhs) < text.index(rhs),
                "displayed via has wrong package order",
            )


def matching_history(page, expected):
    prior.compare_fleet(page, *expected)
    verify_via(page, expected[1])


def wait_routed(page, queued, day):
    limit = prior.WAIT_MS
    for _ in range(limit // 10):
        if any(expected == day for expected, _ in queued):
            return
        page.wait_for_timeout(10)
    raise AssertionError(f"dashboard never requested historical summary day {day}")


def history_flow(browser, url, http, folder, width, height, *, dark=False):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        color_scheme="dark" if dark else "light",
        reduced_motion="reduce" if dark else "no-preference",
    )
    try:
        page = context.new_page()
        urls = []
        page.on("request", lambda request: urls.append(request.url))
        page.goto(f"{url}/dashboard", wait_until="load")
        prior.no_fleet(page)
        prior.enter_credential(page, s1.caller("ops"))
        prior.keyboard_activate(page, page.get_by_test_id("dashboard-open"))
        current = oracle(http)
        prior.choose(page, "heron")
        matching_history(page, current)

        label = "-dark" if dark else ""
        historical = oracle(http, 1)
        update_day(page, "1")
        matching_history(page, historical)
        prior.screenshot(page, folder, f"history{label}")
        prior.keyboard_activate(page, page.get_by_test_id("dashboard-refresh"))
        matching_history(page, historical)
        expect(page.get_by_test_id("exposures-ecosystem")).to_have_value("heron")

        update_day(page, "99")
        problem = page.get_by_text(
            re.compile(
                r"(invalid|unavailable|could not|must|choose|use|between|highest).*(day|date|fleet)"
                r"|(day|date).*(invalid|unavailable|out of range|at most|between|must)",
                re.I,
            )
        )
        expect(problem.first).to_be_visible(timeout=prior.WAIT_MS)
        prior.screenshot(page, folder, f"invalid-history{label}")
        update_day(page, "2")
        matching_history(page, oracle(http, 2))

        held = []

        def route_history(route):
            as_of = parse_qs(urlsplit(route.request.url).query).get("as_of")
            if as_of == ["1"]:
                held.append(("1", route))
            else:
                route.continue_()

        page.route("**/summary*", route_history)
        update_day(page, "1")
        wait_routed(page, held, "1")
        prior.busy_sign(page)
        prior.screenshot(page, folder, f"history-loading{label}")
        update_day(page, "5")
        matching_history(page, oracle(http, 5))
        for _, route in held:
            route.continue_()
        page.unroute("**/summary*")
        page.wait_for_timeout(150)
        matching_history(page, oracle(http, 5))
        current_view(page)
        matching_history(page, current)
        prior.screenshot(page, folder, f"current-restored{label}")

        host = urlsplit(url).netloc
        sources = {
            urlsplit(address).netloc
            for address in urls
            if address.startswith(("http:", "https:"))
        }
        s1.equal(sources, {host}, "history view loads only same-origin resources")
        observed = {
            (
                urlsplit(address).path,
                args.get("as_of", [""])[0],
                args.get("ecosystem", [""])[0],
            )
            for address in urls
            for args in (parse_qs(urlsplit(address).query),)
        }
        s1.require(
            ("/summary", "1", "") in observed
            and ("/exposures", "1", "heron") in observed,
            "historical query does not combine the requested day and ecosystem",
        )
        s1.require(
            all(s1.caller("ops") not in address for address in urls),
            "credential leaked into historical URL",
        )
    finally:
        context.close()


def run_history_browser(url, folder):
    http = s1.Http(url)
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for width, height in prior.WINDOWS:
                seed_history(http)
                history_flow(browser, url, http, folder, width, height)
                print(
                    f"PASS keyboard history and ancestry {width}×{height}", flush=True
                )
            seed_history(http)
            history_flow(browser, url, http, folder, *prior.WINDOWS[-1], dark=True)
            print("PASS history dark mode and reduced motion", flush=True)
        finally:
            browser.close()


def sample(command, cwd: Path):
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=30, check=False
    )
    s1.equal(result.returncode, 0, "documented sample command")
    url = re.search(
        r"http://(?:127\.0\.0\.1|localhost):[0-9]+/dashboard\b", result.stdout
    )
    secret = re.search(
        r"(?im)^\s*.*ops\s+(?:token|credential)(?:[ \t]+|[ \t]*[:=][ \t]*)(\S+)[ \t]*$",
        result.stdout,
    )
    s1.require(
        url is not None and secret is not None,
        "sample output needs the local dashboard and ops credential",
    )
    credential = secret.group(1).strip("\"'")
    s1.KNOWN_BEARERS.add(credential)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            page.goto(url.group(0), wait_until="load")
            prior.no_fleet(page)
            prior.enter_credential(page, credential)
            prior.keyboard_activate(page, page.get_by_test_id("dashboard-open"))
            day = page.get_by_test_id("summary-day")
            expect(day).to_be_visible(timeout=prior.WAIT_MS)
            today = int(day.text_content())
            s1.require(today > 0, "sample omitted any historical reporting day")
            exposures = page.get_by_test_id("exposures")
            expect(exposures.locator(":scope > *").first).to_be_visible(
                timeout=prior.WAIT_MS
            )
            s1.require(
                re.search(r"\bvia\b", exposures.inner_text(), re.I),
                "demo rows do not explain ancestry",
            )
            update_day(page, str(today - 1))
            expect(day).to_have_text(str(today - 1), timeout=prior.WAIT_MS)
            current_view(page)
            expect(day).to_have_text(str(today), timeout=prior.WAIT_MS)
        finally:
            browser.close()
    print(
        "PASS literal sample command demonstrated ancestry and historical/current navigation",
        flush=True,
    )
