#!/usr/bin/env python3
"""
Record the demo video: the real app, driven in a browser, with a narration timeline.

It runs the app with CLOTHSY_API_KEY from the environment, records a 1920x1080 browser
video of the shopper journey, and writes `marks.json` next to the video: for each
narration line, the second in the recording where it should start. The narration audio
and the final mp4 are assembled by `tools/assemble_demo_video.py` (ffmpeg).

    export CLOTHSY_API_KEY="clothsy_live_..."
    python3 tools/record_demo_video.py --photo app/static/demo/model.png \
        --size XL --out-dir ../fitproof-video/take1

The size is the one the video tries on. A size that the data directory has already
rendered is served from the cache and costs nothing; a new one spends one credit.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import threading
import time

from werkzeug.serving import make_server

from app import create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 5070
VIEWPORT = {"width": 1920, "height": 1080}

API_SLIDE = """
<!doctype html>
<html><head><meta charset="utf-8"><style>
  body { margin:0; height:100vh; background:#12141a; color:#f4f1ec;
         font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
         display:flex; flex-direction:column; justify-content:center; padding:0 110px; }
  .kicker { letter-spacing:.18em; text-transform:uppercase; font-size:15px; color:#a9b4c2; }
  h1 { font-size:52px; margin:14px 0 34px; font-weight:600; }
  ol { counter-reset: step; list-style:none; padding:0; margin:0; }
  li { counter-increment: step; position:relative; padding:20px 0 20px 78px;
       border-top:1px solid #2b3038; font-size:25px; color:#dfe4ea; }
  li:last-child { border-bottom:1px solid #2b3038; }
  li::before { content: counter(step); position:absolute; left:0; top:16px;
       width:44px; height:44px; border-radius:50%; background:#f4f1ec; color:#12141a;
       display:flex; align-items:center; justify-content:center; font-size:21px; font-weight:700; }
  code { color:#9fd3b6; font-family: "SFMono-Regular", Menlo, monospace; font-size:22px; }
  .foot { margin-top:34px; font-size:19px; color:#a9b4c2; }
</style></head><body>
  <div class="kicker">FitProof · how the Clothsy AI API is used</div>
  <h1>Four calls, one credit</h1>
  <ol>
    <li><code>POST /api/v1/images</code> — the shopper photo, re-encoded to strip metadata</li>
    <li><code>POST /api/v1/images</code> — the garment product photo</li>
    <li><code>POST /api/v1/tryons</code> — consent plus an idempotency key, reused on every retry</li>
    <li><code>GET /api/v1/tryons/{id}</code> — polled every 2.5 s, result copied before its URL expires</li>
  </ol>
  <div class="foot">app/clothsy.py · app/providers.py — retries reuse the key, so a retry is never charged twice.</div>
</body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Record the FitProof demo video.")
    parser.add_argument("--photo", default=str(ROOT / "app" / "static" / "demo" / "model.png"))
    parser.add_argument("--garment", default="northwind-oxford-shirt")
    parser.add_argument("--size", default="XL")
    parser.add_argument("--out-dir", default=str(ROOT / "media" / "take"))
    parser.add_argument("--timings", required=True, help="JSON file of narration durations")
    args = parser.parse_args()

    timings = json.loads(pathlib.Path(args.timings).read_text())
    cuts = {key: float(value) for key, value in timings.items()}

    from playwright.sync_api import sync_playwright

    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    video_dir = out_dir / "raw"
    video_dir.mkdir(exist_ok=True)

    app = create_app(
        {
            "DB_PATH": str(ROOT / "data" / "fitproof.sqlite3"),
            "RESULTS_DIR": str(ROOT / "data" / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
        }
    )
    if not app.config.get("CLOTHSY_API_KEY"):
        parser.error("CLOTHSY_API_KEY is not set in the environment")

    server = make_server("127.0.0.1", PORT, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"

    marks: list[dict] = []
    started = {"t": 0.0}

    def mark(label: str) -> None:
        marks.append({"label": label, "at": round(time.monotonic() - started["t"], 3)})
        print(f"mark {label} at {marks[-1]['at']}s")

    def hold(seconds: float) -> None:
        page.wait_for_timeout(int(seconds * 1000))

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(
                viewport=VIEWPORT,
                record_video_dir=str(video_dir),
                record_video_size=VIEWPORT,
            )
            page = context.new_page()
            started["t"] = time.monotonic()

            page.goto(base, wait_until="networkidle")
            page.wait_for_timeout(1200)
            mark("n1")
            hold(cuts["1"])

            page.goto(f"{base}/garments/{args.garment}", wait_until="networkidle")
            page.wait_for_timeout(600)
            page.fill('input[name="chest"]', "98")
            page.fill('input[name="waist"]', "82")
            page.wait_for_timeout(700)
            page.click('button:has-text("Get the size verdict")')
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(400)
            mark("n2")
            hold(cuts["2"])

            page.locator('h3:has-text("See it on you")').scroll_into_view_if_needed()
            page.wait_for_timeout(500)
            page.set_input_files('input[name="photo"]', args.photo)
            page.wait_for_timeout(500)
            page.check('input[name="adult"]')
            page.wait_for_timeout(350)
            page.check('input[name="consent"]')
            page.wait_for_timeout(400)
            page.select_option('select[name="size"]', args.size)
            page.wait_for_timeout(500)
            mark("n3")
            hold(cuts["3"])

            mark("click")
            page.click('button:has-text("Run the try-on")')
            page.wait_for_url("**/try-on/**", timeout=240000)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(900)
            mark("n4")
            hold(cuts["4"])

            page.locator('input[name="title"]').scroll_into_view_if_needed()
            page.fill('input[name="title"]', "Oxford shirt, one size up")
            page.wait_for_timeout(600)
            page.click('button:has-text("Save to the lookbook")')
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(900)
            mark("n5")
            hold(cuts["5"])

            page.goto(f"{base}/admin/credits", wait_until="networkidle")
            page.wait_for_timeout(900)
            mark("n6")
            hold(cuts["6"])

            page.set_content(API_SLIDE)
            page.wait_for_timeout(700)
            mark("n7")
            hold(cuts["7"])

            page.goto(base, wait_until="networkidle")
            page.wait_for_timeout(900)
            mark("n8")
            hold(cuts["8"])

            video = page.video
            context.close()
            browser.close()
            saved = video.path()

        target = video_dir / "path.txt"
        target.write_text(str(saved))
        (out_dir / "marks.json").write_text(json.dumps(marks, indent=2))
        print(f"video: {saved}")
        print(f"marks: {out_dir / 'marks.json'}")
    finally:
        server.shutdown()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
