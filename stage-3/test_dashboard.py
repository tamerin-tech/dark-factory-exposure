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
        time.sleep(fixture.delay + fixture.slow_filters.get(ecosystem, 0.0))
        if fixture.failed:
            self.respond(503, b"{}", "application/json")
            return
        if path.path == "/summary":
            payload = fixture.summary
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


if __name__ == "__main__":
    unittest.main()
