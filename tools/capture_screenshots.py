#!/usr/bin/env python3
"""
Render the app and capture the screenshots the Devpost submission needs.

Runs the real Flask app on a local port, drives it with a headless browser, and
writes PNGs to screenshots/. The demo run uses the repository's own assets (synthetic
figures, fictional garments), so the images contain no personal data and no
third-party trademarks.

    pip install playwright && playwright install chromium
    python3 tools/capture_screenshots.py                 # demo mode, temp data dir
    python3 tools/capture_screenshots.py --live --photo app/static/demo/model.png

With --live the app runs with CLOTHSY_API_KEY from the environment and the persistent
data/ directory, so the try-on screenshot shows a real Clothsy result and the ledger
screenshot shows the real credits. Repeating the same photo, garment and size is served
from the content-hash cache, so capturing the screenshots cost nothing extra.
"""

from __future__ import annotations

import argparse
import pathlib
import tempfile
import threading

from werkzeug.serving import make_server

from app import create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
PORT = 5057


def main() -> int:
    parser = argparse.ArgumentParser(description="Capture the five submission screenshots.")
    parser.add_argument("--live", action="store_true", help="use CLOTHSY_API_KEY and data/")
    parser.add_argument(
        "--photo",
        default=None,
        help="person photo for the try-on screenshot (default: the synthetic figure)",
    )
    parser.add_argument("--garment", default="northwind-oxford-shirt")
    parser.add_argument("--size", default="M")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    photo = pathlib.Path(args.photo) if args.photo else ROOT / "app" / "static" / "demo" / "figure.png"

    if args.live:
        data_dir = ROOT / "data"
        overrides = {}
    else:
        data_dir = pathlib.Path(tempfile.mkdtemp(prefix="fitproof-shots-"))
        overrides = {"CLOTHSY_API_KEY": ""}

    app = create_app(
        {
            "SECRET_KEY": "screenshots",
            "DB_PATH": str(data_dir / "fitproof.sqlite3"),
            "RESULTS_DIR": str(data_dir / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
            **overrides,
        }
    )
    if args.live and not app.config.get("CLOTHSY_API_KEY"):
        parser.error("--live needs CLOTHSY_API_KEY in the environment")

    server = make_server("127.0.0.1", args.port, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{args.port}"

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1024}, device_scale_factor=1)

            page.goto(base, wait_until="networkidle")
            page.screenshot(path=out / "01-collection.png", full_page=True)

            page.goto(f"{base}/garments/{args.garment}", wait_until="networkidle")
            page.fill('input[name="chest"]', "98")
            page.fill('input[name="waist"]', "82")
            page.click('button:has-text("Get the size verdict")')
            page.wait_for_load_state("networkidle")
            page.screenshot(path=out / "02-fit-verdict.png", full_page=True)

            page.set_input_files('input[name="photo"]', str(photo))
            page.check('input[name="adult"]')
            page.check('input[name="consent"]')
            page.click('button:has-text("Run the try-on")')
            page.wait_for_url("**/try-on/**", timeout=240000)
            page.wait_for_load_state("networkidle")
            page.screenshot(path=out / "03-try-on.png", full_page=True)

            page.fill('input[name="title"]', "Oxford shirt for the interview")
            page.click('button:has-text("Save to the lookbook")')
            page.wait_for_load_state("networkidle")
            page.screenshot(path=out / "04-look.png", full_page=True)

            page.goto(f"{base}/admin/credits", wait_until="networkidle")
            page.screenshot(path=out / "05-credit-ledger.png", full_page=True)

            browser.close()
    finally:
        server.shutdown()

    for shot in sorted(out.glob("*.png")):
        print(f"{shot.relative_to(pathlib.Path.cwd())}  {shot.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
