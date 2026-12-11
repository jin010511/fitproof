#!/usr/bin/env python3
"""
Render the app and capture the screenshots the Devpost submission needs.

Runs the real Flask app on a local port, drives it with a headless browser, and
writes PNGs to screenshots/. Everything is generated from the repository's own demo
assets (a synthetic figure, fictional garments), so the images contain no personal
data and no third-party trademarks.

    pip install playwright && playwright install chromium
    python3 tools/capture_screenshots.py
"""

from __future__ import annotations

import pathlib
import tempfile
import threading

from werkzeug.serving import make_server

from app import create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
PORT = 5057


def main() -> int:
    from playwright.sync_api import sync_playwright

    OUT.mkdir(exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="fitproof-shots-"))
    app = create_app(
        {
            "SECRET_KEY": "screenshots",
            "DB_PATH": str(tmp / "shots.sqlite3"),
            "RESULTS_DIR": str(tmp / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
            "CLOTHSY_API_KEY": "",
        }
    )

    server = make_server("127.0.0.1", PORT, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{PORT}"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1024}, device_scale_factor=1)

            page.goto(base, wait_until="networkidle")
            page.screenshot(path=OUT / "01-collection.png", full_page=True)

            page.goto(f"{base}/garments/northwind-oxford-shirt", wait_until="networkidle")
            page.fill('input[name="chest"]', "98")
            page.fill('input[name="waist"]', "82")
            page.click('button:has-text("Get the size verdict")')
            page.wait_for_load_state("networkidle")
            page.screenshot(path=OUT / "02-fit-verdict.png", full_page=True)

            page.set_input_files('input[name="photo"]', str(ROOT / "app" / "static" / "demo" / "figure.png"))
            page.check('input[name="adult"]')
            page.check('input[name="consent"]')
            page.click('button:has-text("Run the try-on")')
            page.wait_for_url("**/try-on/**", timeout=60000)
            page.wait_for_load_state("networkidle")
            page.screenshot(path=OUT / "03-try-on.png", full_page=True)

            page.fill('input[name="title"]', "Oxford shirt for the interview")
            page.click('button:has-text("Save to the lookbook")')
            page.wait_for_load_state("networkidle")
            page.screenshot(path=OUT / "04-look.png", full_page=True)

            page.goto(f"{base}/admin/credits", wait_until="networkidle")
            page.screenshot(path=OUT / "05-credit-ledger.png", full_page=True)

            browser.close()
    finally:
        server.shutdown()

    for shot in sorted(OUT.glob("*.png")):
        print(f"{shot.relative_to(ROOT)}  {shot.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
