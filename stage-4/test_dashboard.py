"""Dashboard contract and browser behavior over same-origin HTTP."""

import importlib
import importlib.util
import json
import secrets
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlsplit


ASSETS = {
    "/dashboard": ("dashboard.html", "text/html"),
    "/dashboard.css": ("dashboard.css", "text/css"),
    "/dashboard.js": ("dashboard.js", "text/javascript"),
}
DAY = 9_007_199_254_740_993


class Fixture:
    def __init__(self):
        self.credential = secrets.token_urlsafe(24)
        self.delay = 0.0
        self.slow_filters: dict[str, float] = {}
        self.slow_dates: dict[str, float] = {}
        self.slow_knowledge: dict[str, float] = {}
        self.failed = False
        self.rejected = False
        self.requests: list[tuple[str, dict[str, list[str]]]] = []
        self.summary = {
            "day": DAY,
            "open_exposures": 65,
            "overdue": 22,
            "exploited_open": 22,
            "risk": 1234567890123456789012345,
        }
        self.rows = [
            {
                "deployment_id": f"d-{index:02}",
                "advisory_id": f"A-{index % 5}",
                "ecosystem": "crane"
                if index < 58
                else ("plain", "wren", "heron")[index % 3],
                "package": "image-codec",
                "version": "2:0.9~rc1-1" if index < 58 else "1.0.0",
                "opened_day": DAY - 10,
                "fix_by": DAY - 2 if index % 3 != 2 else DAY + 4,
                "overdue": index % 3 != 2,
                "exploited": index % 3 == 0,
                "via": ["current-root"] if index != 1 else [],
                "accepted_until": None,
            }
            for index in range(65)
        ]


class FixtureServer(ThreadingHTTPServer):
    def __init__(self, fixture):
        super().__init__(("127.0.0.1", 0), Handler)
        self.fixture = fixture


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        path = urlsplit(self.path)
        server = self.server
        assert isinstance(server, FixtureServer)
        fixture = server.fixture
        if path.path in ASSETS:
            filename, mime = ASSETS[path.path]
            self.respond(200, Path(__file__).with_name(filename).read_bytes(), mime)
            return
        if path.path not in {"/summary", "/exposures"}:
            self.respond(404, b"{}", "application/json")
            return
        query = parse_qs(path.query)
        fixture.requests.append((path.path, query))
        if (
            fixture.rejected
            or self.headers.get("Authorization") != f"Bearer {fixture.credential}"
        ):
            self.respond(403, b"{}", "application/json")
            return
        ecosystem = query.get("ecosystem", [""])[0]
        as_of = query.get("as_of", [""])[0]
        known = query.get("known", [""])[0]
        if as_of and (not as_of.isdecimal() or not DAY - 10 <= int(as_of) <= DAY):
            self.respond(422, b"{}", "application/json")
            return
        if known and (
            not as_of or not known.isdecimal() or not int(as_of) <= int(known) <= DAY
        ):
            self.respond(422, b"{}", "application/json")
            return
        time.sleep(
            fixture.delay
            + fixture.slow_filters.get(ecosystem, 0.0)
            + fixture.slow_dates.get(as_of, 0.0)
            + fixture.slow_knowledge.get(known, 0.0)
        )
        if fixture.failed:
            self.respond(503, b"{}", "application/json")
            return
        if path.path == "/summary":
            payload = (
                {**fixture.summary, "day": int(as_of), "risk": 44}
                if as_of
                else fixture.summary
            )
        else:
            rows = [
                row
                for row in fixture.rows
                if not ecosystem or row["ecosystem"] == ecosystem
            ]
            if "after" in query:
                cursor = tuple(query["after"][0].split("/"))
                rows = [
                    row
                    for row in rows
                    if (row["deployment_id"], row["advisory_id"]) > cursor
                ]
            if as_of:
                rows = [
                    {
                        **row,
                        "via": ["as-known-root"]
                        if known
                        else ["earlier-root", "worker"],
                        "exploited": False,
                        "overdue": int(as_of) > row["fix_by"],
                    }
                    for row in rows
                ]
                if known:
                    rows = [
                        {**row, "accepted_until": DAY + 10, "overdue": False}
                        if row["deployment_id"] == "d-00"
                        else row
                        for row in rows
                    ]
            limit = int(query.get("limit", ["100"])[0])
            payload = {"exposures": rows[:limit], "has_more": len(rows) > limit}
        self.respond(200, json.dumps(payload).encode(), "application/json")

    def respond(self, status, body, mime):
        try:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # The browser can cancel a superseded fetch.


class AssetsTest(unittest.TestCase):
    def test_dashboard_is_standalone(self):
        source = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
        self.assertIn('href="/dashboard.css"', source)
        self.assertIn('src="/dashboard.js"', source)
        self.assertIn('id="dashboard" aria-busy="false" hidden', source)
        self.assertIn('data-testid="dashboard-token" type="password"', source)
        for target in ("plain", "wren", "heron", "crane"):
            self.assertIn(f'<option value="{target}">', source)
        for filename, _ in ASSETS.values():
            self.assertTrue(Path(__file__).with_name(filename).is_file())


@unittest.skipUnless(
    importlib.util.find_spec("playwright"), "browser tests need Playwright"
)
class DashboardBrowserTest(unittest.TestCase):
    engine: ClassVar[Any]
    browser: ClassVar[Any]
    expect: ClassVar[Any]

    @classmethod
    def setUpClass(cls):
        browser_api = importlib.import_module("playwright.sync_api")
        cls.engine = browser_api.sync_playwright().start()
        cls.browser = cls.engine.chromium.launch()
        cls.expect = staticmethod(browser_api.expect)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.engine.stop()

    def setUp(self):
        self.fixture = Fixture()
        self.server = FixtureServer(self.fixture)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.page = self.browser.new_page()
        self.page.set_default_timeout(3000)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.page.close)

    def ready(self):
        self.expect(self.page.get_by_test_id("summary-day")).to_have_text(str(DAY))

    def open_fleet(self):
        self.page.goto(self.origin + "/dashboard")
        self.page.get_by_test_id("dashboard-token").fill(self.fixture.credential)
        self.page.get_by_test_id("dashboard-open").click()
        self.ready()

    def test_keyboard_auth_loading_and_exact_text(self):
        page = self.page
        self.fixture.delay = 0.2
        page.goto(self.origin + "/dashboard")
        self.expect(page.get_by_test_id("summary-day")).to_be_hidden()
        self.expect(page.get_by_test_id("dashboard-error")).to_be_hidden()
        page.keyboard.press("Tab")
        entry = page.get_by_test_id("dashboard-token")
        self.expect(entry).to_be_focused()
        self.expect(entry).to_have_attribute("type", "password")
        self.assertNotEqual(
            entry.evaluate("(input) => getComputedStyle(input).outlineStyle"), "none"
        )
        page.keyboard.type(secrets.token_urlsafe(24))
        page.keyboard.press("Enter")
        self.expect(page.get_by_test_id("dashboard-error")).to_be_visible()
        self.expect(page.get_by_test_id("summary-day")).to_be_hidden()
        self.expect(entry).to_be_focused()
        page.keyboard.press("Control+a")
        page.keyboard.type(self.fixture.credential)
        page.keyboard.press("Tab")
        self.expect(page.get_by_role("button", name="Show ops token")).to_be_focused()
        page.keyboard.press("Space")
        self.expect(entry).to_have_attribute("type", "text")
        page.keyboard.press("Space")
        self.expect(entry).to_have_attribute("type", "password")
        page.keyboard.press("Tab")
        self.expect(page.get_by_test_id("dashboard-open")).to_be_focused()
        page.keyboard.press("Enter")
        self.expect(page.locator("#loading-status")).to_be_visible()
        self.expect(page.get_by_test_id("summary-day")).to_be_hidden()
        self.ready()
        self.expect(page.get_by_test_id("summary-risk")).to_have_text(
            str(self.fixture.summary["risk"])
        )
        self.expect(
            page.get_by_test_id("exposures").locator(":scope > li")
        ).to_have_count(50)
        self.expect(page.locator("#list-caption")).to_contain_text("Showing 50 of 65")
        self.expect(page.get_by_test_id("exposure-d-00/A-0-package")).to_have_text(
            "crane image-codec"
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0-version")).to_have_text(
            "2:0.9~rc1-1"
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0-due")).to_have_text(
            str(DAY - 2)
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0-state")).to_have_text(
            "exploited"
        )
        self.expect(page.get_by_test_id("exposure-d-01/A-1-state")).to_have_text(
            "overdue"
        )
        self.expect(page.get_by_test_id("exposure-d-02/A-2-state")).to_have_text("open")
        self.expect(page.get_by_test_id("exposure-d-00/A-0")).to_contain_text(
            "2 days overdue"
        )
        self.assertEqual(page.url, self.origin + "/dashboard")

    def test_filtered_counts_refresh_and_stale_response(self):
        page = self.page
        self.open_fleet()
        self.fixture.slow_filters["wren"] = 0.45
        select = page.get_by_test_id("exposures-ecosystem")
        select.select_option("wren")
        self.expect(page.locator("#loading-status")).to_be_visible()
        self.expect(page.get_by_test_id("summary-day")).to_be_visible()
        select.select_option("crane")
        self.expect(page.locator("#list-caption")).to_have_text(
            "Showing 50 of 58 · Crane"
        )
        page.wait_for_timeout(500)
        self.expect(select).to_have_value("crane")
        self.expect(page.locator("#list-caption")).to_have_text(
            "Showing 50 of 58 · Crane"
        )
        self.assertIn(
            (
                "/exposures",
                {"ecosystem": ["crane"], "limit": ["500"], "after": ["d-49/A-4"]},
            ),
            self.fixture.requests,
        )
        self.fixture.failed = True
        page.get_by_test_id("dashboard-refresh").click()
        self.expect(page.locator("#request-error")).to_be_visible()
        self.expect(page.locator("#snapshot-status")).to_contain_text("Out of date")
        self.expect(page.get_by_test_id("summary-day")).to_be_visible()
        self.fixture.failed = False
        self.fixture.summary["risk"] = 19
        page.get_by_role("button", name="Retry").click()
        self.expect(page.get_by_test_id("summary-risk")).to_have_text("19")
        self.expect(page.locator("#request-error")).to_be_hidden()
        self.expect(select).to_have_value("crane")
        self.fixture.rejected = True
        page.get_by_test_id("dashboard-refresh").click()
        self.expect(page.get_by_test_id("dashboard-error")).to_be_visible()
        self.expect(page.get_by_test_id("summary-day")).to_be_hidden()

    def test_mobile_dark_reduced_motion_and_same_origin(self):
        page = self.page
        seen = []
        page.on("request", lambda request: seen.append(request.url))
        page.set_viewport_size({"width": 360, "height": 800})
        page.emulate_media(color_scheme="dark", reduced_motion="reduce")
        self.open_fleet()
        dark = page.locator("body").evaluate(
            "(node) => getComputedStyle(node).backgroundColor"
        )
        self.assertTrue(
            page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0")).to_be_visible()
        self.assertEqual(
            page.locator(".loading-indicator").evaluate(
                "(node) => getComputedStyle(node).animationName"
            ),
            "none",
        )
        page.emulate_media(color_scheme="light")
        light = page.locator("body").evaluate(
            "(node) => getComputedStyle(node).backgroundColor"
        )
        self.assertNotEqual(dark, light)
        self.assertTrue(seen)
        self.assertTrue(all(url.startswith(self.origin + "/") for url in seen))

    def test_history_keeps_the_day_on_every_page_and_refresh(self):
        page = self.page
        self.open_fleet()
        date = str(DAY - 5)
        field = page.get_by_test_id("dashboard-as-of")
        self.fixture.slow_dates[date] = 0.2
        self.expect(page.get_by_test_id("exposure-d-01/A-1-via")).to_have_text(
            "No top-level package"
        )
        page.get_by_test_id("exposures-ecosystem").select_option("crane")
        self.expect(page.locator("#list-caption")).to_contain_text("Crane")
        field.fill(date)
        field.press("Enter")
        self.expect(page.locator("#loading-status")).to_be_visible()
        self.expect(page.get_by_test_id("summary-day")).to_have_text(str(DAY))
        self.expect(page.get_by_test_id("summary-day")).to_have_text(date)
        self.expect(page.get_by_test_id("dashboard-view-day")).to_have_text(
            f"End of day {date}"
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0-via")).to_have_text(
            "earlier-root, worker"
        )
        self.expect(page.get_by_test_id("exposure-d-00/A-0-state")).to_have_text("open")
        self.expect(page.locator("#list-caption")).to_have_text(
            "Showing 50 of 58 · Crane"
        )
        self.assertIn(("/summary", {"as_of": [date]}), self.fixture.requests)
        self.assertIn(
            (
                "/exposures",
                {
                    "ecosystem": ["crane"],
                    "limit": ["500"],
                    "after": ["d-49/A-4"],
                    "as_of": [date],
                },
            ),
            self.fixture.requests,
        )
        self.fixture.failed = True
        page.get_by_test_id("dashboard-refresh").click()
        self.expect(page.locator("#snapshot-status")).to_contain_text("Out of date")
        self.fixture.failed = False
        page.get_by_role("button", name="Retry").click()
        self.expect(page.locator("#request-error")).to_be_hidden()
        self.expect(page.get_by_test_id("summary-day")).to_have_text(date)
        page.get_by_test_id("dashboard-current-day").click()
        self.ready()
        self.expect(page.get_by_test_id("dashboard-view-day")).to_have_text(
            "Current fleet"
        )
        self.expect(page.get_by_test_id("exposures-ecosystem")).to_have_value("crane")

    def test_history_rejects_invalid_days_and_discards_superseded_results(self):
        page = self.page
        self.open_fleet()
        field = page.get_by_test_id("dashboard-as-of")
        error = page.get_by_test_id("dashboard-history-error")
        field.fill("-1")
        field.press("Enter")
        self.expect(error).to_contain_text("nonnegative")
        self.expect(field).to_have_attribute("aria-invalid", "true")
        self.ready()
        field.fill(str(DAY + 1))
        field.press("Enter")
        self.expect(error).to_contain_text("outside the available history")
        self.expect(field).to_be_focused()
        self.ready()
        slow, fast = str(DAY - 8), str(DAY - 5)
        self.fixture.slow_dates[slow] = 0.45
        field.fill(slow)
        field.press("Enter")
        self.expect(page.locator("#loading-status")).to_be_visible()
        field.fill(fast)
        field.press("Enter")
        self.expect(page.get_by_test_id("summary-day")).to_have_text(fast)
        page.wait_for_timeout(500)
        self.expect(page.get_by_test_id("summary-day")).to_have_text(fast)
        self.expect(error).to_be_hidden()

    def test_known_day_and_acceptance_survive_paging_refresh_and_retry(self):
        page = self.page
        self.open_fleet()
        as_of = str(DAY - 1)
        known = str(DAY)
        history_field = page.get_by_test_id("dashboard-as-of")
        knowledge_field = page.get_by_test_id("dashboard-known")
        error = page.get_by_test_id("dashboard-history-error")
        page.get_by_test_id("exposures-ecosystem").select_option("crane")
        history_field.fill(as_of)
        knowledge_field.fill(str(DAY - 2))
        knowledge_field.press("Enter")
        self.expect(error).to_contain_text("on or after")
        self.expect(knowledge_field).to_be_focused()
        knowledge_field.fill(str(DAY + 1))
        knowledge_field.press("Enter")
        self.expect(error).to_contain_text("outside the available history")
        self.expect(knowledge_field).to_have_attribute("aria-invalid", "true")

        self.fixture.slow_knowledge[as_of] = 0.35
        knowledge_field.fill(as_of)
        knowledge_field.press("Enter")
        self.expect(page.locator("#loading-status")).to_be_visible()
        knowledge_field.fill(known)
        knowledge_field.press("Enter")
        knowledge_label = page.get_by_test_id("dashboard-view-known")
        self.expect(knowledge_label).to_have_text(f"Known through day {known}")
        self.expect(page.locator("#list-caption")).to_have_text(
            "Showing 50 of 58 · Crane"
        )
        row = page.get_by_test_id("exposure-d-00/A-0")
        self.expect(row).to_contain_text("Fix-by day has passed")
        self.expect(
            page.get_by_test_id("exposure-d-00/A-0-accepted-until")
        ).to_have_text(str(DAY + 10))
        self.expect(page.get_by_test_id("exposure-d-00/A-0-state")).to_have_text("open")
        self.assertIn(
            ("/summary", {"as_of": [as_of], "known": [known]}), self.fixture.requests
        )
        self.assertIn(
            (
                "/exposures",
                {
                    "ecosystem": ["crane"],
                    "limit": ["500"],
                    "after": ["d-49/A-4"],
                    "as_of": [as_of],
                    "known": [known],
                },
            ),
            self.fixture.requests,
        )
        self.fixture.failed = True
        page.get_by_test_id("dashboard-refresh").click()
        self.expect(page.locator("#snapshot-status")).to_contain_text("Out of date")
        self.expect(knowledge_label).to_have_text(f"Known through day {known}")
        self.fixture.failed = False
        page.get_by_role("button", name="Retry").click()
        self.expect(page.locator("#request-error")).to_be_hidden()
        self.expect(knowledge_label).to_have_text(f"Known through day {known}")
        page.get_by_test_id("dashboard-current-day").click()
        self.ready()
        self.expect(knowledge_field).to_have_value("")
        self.expect(knowledge_label).to_be_hidden()


if __name__ == "__main__":
    unittest.main()
