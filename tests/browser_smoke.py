"""Run with Playwright after building dist, or pass a deployed URL."""
import csv
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

def check(url):
    with sync_playwright() as p:
        proxy = os.environ.get("TEST_PROXY")
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),
                                    proxy={"server": proxy} if proxy else None)
        page = browser.new_page(viewport={"width": 320, "height": 740}, ignore_https_errors=bool(proxy))
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url, wait_until="domcontentloaded")
        if page.locator('a[href="source-receipt.json"]').count():
            expect(page.locator("#acquisition")).to_contain_text("UTC · export dated", timeout=30000)
        page.locator("#organizations button").first.click()
        bar = page.locator("#history button").last
        year = bar.get_attribute("data-code")
        bar.click()
        expect(page.locator("#year")).to_have_value(year)
        assert all(date.startswith(year) for date in page.locator("#rows td:first-child").all_inner_texts())
        page.locator("summary", has_text="named institutions").click()
        page.locator("#institutions button").first.click()
        assert "institution=" in page.url
        with page.expect_download() as download:
            page.click("#export")
        with download.value.path().open(encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))[1:]
        assert rows and all(row[1].startswith(year) for row in rows)
        count = page.locator("#report-status").inner_text()
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#report-status")).to_have_text(count, timeout=30000)
        page.click("#clear-filters")
        assert "year=" not in page.url and "institution=" not in page.url
        page.click("#next")
        assert "page=2" in page.url
        first = page.locator("#rows tr").first.text_content()
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#rows tr").first).to_have_text(first, timeout=30000)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print(page.locator("#org-title").inner_text(), year, count, page.url)
        browser.close()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        check(sys.argv[1])
    else:
        root = Path(__file__).resolve().parents[1] / "dist"
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=root)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}/")
            finally:
                server.shutdown()
