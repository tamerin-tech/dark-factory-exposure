#!/usr/bin/env python3
"""Screenshots of the Exposure dashboard in every state the stage-2 spec names, at three widths.

usage: shots.py <service url> <ops token> <output folder> [--mask]
With --mask the token box is switched to a password field once the fleet shows, so the token is
not readable in the pictures (the value itself is not touched).
Needs Playwright with Chromium (the kit's runner image has both). The service must already hold
data (see evidence/see_it_with_data.py). Read-only: it only opens /dashboard and clicks.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

url, token, out = sys.argv[1].rstrip("/"), sys.argv[2], Path(sys.argv[3])
MASK = "--mask" in sys.argv
out.mkdir(parents=True, exist_ok=True)
WIDTHS = {"phone": (390, 844), "tablet": (768, 900), "desktop": (1440, 900)}


def test_id(page, name):
    return page.locator(f'[data-testid="{name}"]')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    for label, (width, height) in WIDTHS.items():
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(url + "/dashboard")
        page.screenshot(path=out / f"{label}-1-initial.png")
        test_id(page, "dashboard-token").fill("not-the-token")
        test_id(page, "dashboard-open").click()
        test_id(page, "dashboard-error").wait_for(state="visible")
        page.screenshot(path=out / f"{label}-2-wrong-token.png")
        test_id(page, "dashboard-token").fill(token)
        test_id(page, "dashboard-open").click()
        test_id(page, "summary-day").wait_for(state="visible")
        page.locator('[data-testid="summary-day"]:not(:empty)').wait_for()
        if MASK:
            test_id(page, "dashboard-token").evaluate("el => { el.type = 'password'; }")
        page.screenshot(path=out / f"{label}-3-fleet.png")
        page.screenshot(path=out / f"{label}-3-fleet-full.png", full_page=True)
        for ecosystem in ("wren", "heron", "crane", "plain"):
            test_id(page, "exposures-ecosystem").select_option(ecosystem)
            page.locator("#fleet:not([aria-busy])").wait_for()
            page.wait_for_timeout(150)
            if ecosystem == "heron":
                page.screenshot(path=out / f"{label}-4-filter-heron.png")
        test_id(page, "dashboard-refresh").click()
        page.locator("#fleet:not([aria-busy])").wait_for()
        page.wait_for_timeout(150)
        page.screenshot(path=out / f"{label}-5-refreshed-plain.png")
        # keyboard only: tab to the token field, type, Enter
        page.goto(url + "/dashboard")
        for _ in range(5):
            page.keyboard.press("Tab")
            if page.locator('[data-testid="dashboard-token"]:focus').count():
                break
        page.keyboard.type(token)
        page.keyboard.press("Enter")
        test_id(page, "summary-day").wait_for(state="visible")
        page.keyboard.press("Tab")
        if MASK:
            test_id(page, "dashboard-token").evaluate("el => { el.type = 'password'; }")
        page.screenshot(path=out / f"{label}-6-keyboard-focus.png")
        summary = {name: test_id(page, f"summary-{name}").text_content() for name in
                   ("day", "open-exposures", "overdue", "exploited-open", "risk")}
        rows = test_id(page, "exposures").locator("tr").count()
        print(label, summary, "rows", rows, flush=True)
        page.close()
    browser.close()
