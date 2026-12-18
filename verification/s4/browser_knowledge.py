"""Exercise accepted risk and historical knowledge through the operations UI."""

import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from probes import projection, s1, temporal_fixture
from browser_history import DAY_ACTION, current_view, day_control, verify_via
import dashboard as prior
from playwright.sync_api import expect, sync_playwright


def known_control(page):
    node = page.get_by_label(re.compile(r"known|knowledge", re.I)).and_(
        page.locator("input")
    )
    if node.count() == 0:
        node = page.locator('input[name="known"], input[data-testid*="known"]')
    expect(node.first).to_be_visible(timeout=prior.WAIT_MS)
    return node.first


def put_day(page, node, value):
    prior.keyboard_focus(page, node)
    page.keyboard.press("Control+a")
    page.keyboard.press("Backspace")
    if value is not None:
        page.keyboard.type(str(value))


def query_history(page, day, known):
    put_day(page, day_control(page), day)
    put_day(page, known_control(page), known)
    action = page.get_by_role("button", name=DAY_ACTION)
    if action.count() and action.first.is_visible() and action.first.is_enabled():
        prior.keyboard_activate(page, action.first)
    else:
        page.keyboard.press("Enter")


def verify_acceptance_rows(page, rows):
    for row in rows:
        until = row["accepted_until"]
        if until is None:
            continue
        prefix = f"exposure-{row['deployment_id']}/{row['advisory_id']}"
        shown = page.get_by_test_id(prefix)
        accepted = shown.locator('[data-testid*="accept"]')
        if accepted.count() == 0:
            accepted = shown.get_by_text(re.compile(rf"accept[^\n]*\b{until}\b", re.I))
        expect(accepted.first).to_be_visible(timeout=prior.WAIT_MS)
        expect(accepted.first).to_contain_text(re.compile(rf"\b{until}\b"))


def verify_view(page, events, day, known=None):
    rows, summary = projection(events, day, known)
    prior.compare_fleet(page, summary, rows)
    verify_via(page, rows)
    verify_acceptance_rows(page, rows)


def knowledge_flow(browser, url, events, folder, width, height, *, dark=False):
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
        verify_view(page, events, 26)
        prior.choose(page, "wren")
        query_history(page, 4, 4)
        verify_view(page, events, 4, 4)
        query_history(page, 4, 18)
        verify_view(page, events, 4, 18)
        prior.keyboard_activate(page, page.get_by_test_id("dashboard-refresh"))
        verify_view(page, events, 4, 18)
        expect(page.get_by_test_id("exposures-ecosystem")).to_have_value("wren")
        expect(known_control(page)).to_have_value("18")
        query_history(page, 18, 18)
        verify_view(page, events, 18, 18)
        suffix = "-dark" if dark else ""
        prior.screenshot(page, folder, f"accepted-history{suffix}")
        query_history(page, 18, 17)
        error = page.get_by_text(
            re.compile(
                r"(?:known|knowledge).*(?:must|least|after|between|invalid|unavailable)"
                r"|(?:invalid|unavailable).*(?:known|knowledge|day|history)",
                re.I,
            )
        )
        expect(error.first).to_be_visible(timeout=prior.WAIT_MS)
        verify_view(page, events, 18, 18)
        query_history(page, 18, 26)
        verify_view(page, events, 18, 26)

        held = []

        def route_history(route):
            args = parse_qs(urlsplit(route.request.url).query)
            if args.get("as_of") == ["4"] and args.get("known") == ["4"]:
                held.append(route)
            else:
                route.continue_()

        page.route("**/summary*", route_history)
        query_history(page, 4, 4)
        prior.wait_pending(page, held)
        prior.busy_sign(page)
        prior.screenshot(page, folder, f"known-loading{suffix}")
        query_history(page, 4, 18)
        verify_view(page, events, 4, 18)
        for route in held:
            route.continue_()
        page.unroute("**/summary*")
        page.wait_for_timeout(150)
        verify_view(page, events, 4, 18)
        current_view(page)
        verify_view(page, events, 26)

        requested = [
            (urlsplit(address).path, parse_qs(urlsplit(address).query))
            for address in urls
        ]
        for endpoint in (s1.EXPOSURES, s1.SUMMARY):
            s1.require(
                any(
                    path == endpoint
                    and args.get("as_of") == ["4"]
                    and args.get("known") == ["18"]
                    and (endpoint == s1.SUMMARY or args.get("ecosystem") == ["wren"])
                    for path, args in requested
                ),
                f"{endpoint} did not receive the known and as_of query",
            )
        s1.require(
            all(urlsplit(address).netloc == urlsplit(url).netloc for address in urls),
            "dashboard requested an asset from another host",
        )
        s1.require(
            all(s1.caller("ops") not in address for address in urls),
            "operator credential leaked into a URL",
        )
    finally:
        context.close()


def check_knowledge_browser(url, folder):
    http = s1.Http(url)
    folder.mkdir(parents=True, exist_ok=True)
    events = temporal_fixture(http)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for width, height in prior.WINDOWS:
                knowledge_flow(browser, url, events, folder, width, height)
                print(
                    f"PASS keyboard known and accepted risk at {width}×{height}",
                    flush=True,
                )
            knowledge_flow(browser, url, events, folder, *prior.WINDOWS[-1], dark=True)
            print("PASS knowledge dark mode and reduced motion", flush=True)
        finally:
            browser.close()


def literal_sample(command, cwd):
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=30, check=False
    )
    s1.equal(result.returncode, 0, "documented sample command exit")
    dashboard = re.search(
        r"http://(?:127\.0\.0\.1|localhost):[0-9]+/dashboard\b", result.stdout
    )
    login = re.search(
        r"(?im)^.*ops\s+(?:token|credential)(?:[ \t]*[:=][ \t]*|[ \t]+)([^\s]+)[ \t]*$",
        result.stdout,
    )
    s1.require(
        dashboard is not None and login is not None,
        "sample must print a dashboard URL and labelled ops credential",
    )
    credential = login.group(1).strip("\"'")
    s1.KNOWN_BEARERS.add(credential)
    url = dashboard.group(0)
    origin = url.removesuffix("/dashboard")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            addresses = []
            page.on("request", lambda request: addresses.append(request.url))
            page.goto(url)
            prior.no_fleet(page)
            prior.enter_credential(page, credential)
            prior.keyboard_activate(page, page.get_by_test_id("dashboard-open"))
            day = page.get_by_test_id("summary-day")
            expect(day).to_be_visible(timeout=prior.WAIT_MS)
            today = int(day.text_content())
            s1.require(today > 0, "sample needs an earlier knowledge window")

            def fetch(path):
                return page.request.get(
                    origin + path, headers={"Authorization": f"Bearer {credential}"}
                )

            rows = fetch(s1.query(s1.EXPOSURES, limit=50)).json()["exposures"]
            s1.require(
                any(row["accepted_until"] is not None for row in rows),
                "sample first page must demonstrate accepted risk",
            )
            verify_acceptance_rows(page, rows)

            example = None
            for as_of in range(max(0, today - 20), today):
                old_path = s1.query(s1.EXPOSURES, as_of=as_of, known=as_of, limit=50)
                new_path = s1.query(s1.EXPOSURES, as_of=as_of, known=today, limit=50)
                old, new = fetch(old_path), fetch(new_path)
                if old.ok and new.ok and old.json() != new.json():
                    example = as_of, old.json()["exposures"], new.json()["exposures"]
                    break
            s1.require(
                example is not None,
                "sample must give different earlier and current knowledge of a day",
            )
            as_of, old_rows, new_rows = example
            for known, shown in ((as_of, old_rows), (today, new_rows)):
                summary = fetch(s1.query(s1.SUMMARY, as_of=as_of, known=known)).json()
                query_history(page, as_of, known)
                prior.compare_fleet(page, summary, shown, exact_counts=False)
                verify_acceptance_rows(page, shown)
            current_view(page)
            expect(day).to_have_text(str(today), timeout=prior.WAIT_MS)
            s1.require(
                all(credential not in address for address in addresses),
                "sample URL leaks the credential",
            )
        finally:
            browser.close()
    print(
        "PASS literal sample command showed accepted risk and revised historical knowledge",
        flush=True,
    )
