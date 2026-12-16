#!/usr/bin/env python3
"""
Live verification: run one real Clothsy try-on through the app's own HTTP journey.

This is the script for the day the API key lands. It starts the real app with
CLOTHSY_API_KEY from the environment, walks the shopper journey over HTTP, and prints
what actually happened: the health payload, the result, the measured latency, and the
ledger rows. It spends one credit per finished try-on and nothing on a failure; the
content-hash cache means a repeat of the same photo, garment and size costs nothing.

    export CLOTHSY_API_KEY="clothsy_live_..."
    python3 tools/live_check.py --garment atelier-nine-linen-dress --size M

Add --photo to try a different person photo, and repeat --garment/--size pairs
(`--garment a --size M --garment b --size L`) to check several in one run.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import pathlib
import tempfile
import threading
import time

import requests
from werkzeug.serving import make_server

from app import create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PHOTO = ROOT / "app" / "static" / "demo" / "figure.png"
PORT = 5059


def main() -> int:
    parser = argparse.ArgumentParser(description="One live try-on through the real app.")
    parser.add_argument(
        "--garment",
        action="append",
        default=None,
        help="garment id; repeat with --size to check more than one",
    )
    parser.add_argument("--size", action="append", default=None, help="size label, in order")
    parser.add_argument("--photo", default=str(DEFAULT_PHOTO), help="person photo to upload")
    parser.add_argument(
        "--data-dir",
        default=None,
        help="where the SQLite file and results go (default: a temporary directory)",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="use data/ so the ledger and result images persist for the demo",
    )
    args = parser.parse_args()

    garments = args.garment or ["atelier-nine-linen-dress"]
    sizes = args.size or ["M"]
    if len(sizes) != len(garments):
        if len(sizes) == 1:
            sizes = sizes * len(garments)
        else:
            parser.error("give one --size per --garment")

    if args.data_dir:
        data_dir = pathlib.Path(args.data_dir)
    elif args.keep:
        data_dir = ROOT / "data"
    else:
        data_dir = pathlib.Path(tempfile.mkdtemp(prefix="fitproof-live-"))
    data_dir.mkdir(parents=True, exist_ok=True)

    photo_path = pathlib.Path(args.photo)
    if not photo_path.exists():
        parser.error(f"no photo at {photo_path}")

    app = create_app(
        {
            "DB_PATH": str(data_dir / "fitproof.sqlite3"),
            "RESULTS_DIR": str(data_dir / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
        }
    )
    if not app.config.get("CLOTHSY_API_KEY"):
        parser.error("CLOTHSY_API_KEY is not set, so this would only be a demo run.")

    server = make_server("127.0.0.1", PORT, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    session = requests.Session()
    failures = 0

    try:
        health = session.get(f"{base}/api/health", timeout=10).json()
        print("health:", json.dumps(health, sort_keys=True))
        if not health.get("live"):
            print("FAIL  /api/health says live=false while a key is configured")
            return 1

        photo = photo_path.read_bytes()
        for garment_id, size in zip(garments, sizes):
            print(f"\n--- {garment_id} size {size}")
            session.post(
                f"{base}/garments/{garment_id}/fit",
                data={"chest": "98", "waist": "82", "hip": "100", "preference": "regular"},
                timeout=10,
            )
            started = time.monotonic()
            response = session.post(
                f"{base}/try-on",
                data={
                    "garment_id": garment_id,
                    "size": size,
                    "consent": "on",
                    "adult": "on",
                    "chest": "98",
                    "waist": "82",
                    "hip": "100",
                    "preference": "regular",
                },
                files={"photo": (photo_path.name, photo, "image/png")},
                timeout=240,
                allow_redirects=True,
            )
            elapsed = time.monotonic() - started
            tryon_id = response.url.rstrip("/").split("/")[-1]
            print(f"HTTP {response.status_code} in {elapsed:.1f}s  -> {response.url}")

            image = session.get(f"{base}/result/{tryon_id}.jpg", timeout=30)
            ok_image = image.status_code == 200 and image.content[:2] == b"\xff\xd8"
            print(
                f"{'PASS' if ok_image else 'FAIL'}  result image "
                f"{'ok' if ok_image else 'missing'} ({len(image.content) // 1024} KB)"
            )
            if ok_image:
                print(f"       stored at {data_dir / 'results' / (tryon_id + '.jpg')}")
            if not ok_image:
                failures += 1
                excerpt = response.text
                for marker in ("Code:", "The try-on service said no", "did not finish"):
                    if marker in excerpt:
                        snippet = excerpt[excerpt.index(marker) : excerpt.index(marker) + 300]
                        print("       page says:", " ".join(snippet.split())[:300])
                        break

        ledger = session.get(f"{base}/admin/credits", timeout=10)
        print(f"\nledger page HTTP {ledger.status_code}")
        with sqlite3.connect(data_dir / "fitproof.sqlite3") as db:
            rows = db.execute(
                "SELECT at, kind, garment_id, credits, note FROM ledger ORDER BY id"
            ).fetchall()
        for row in rows:
            print(f"       {row[0]}  {row[1]:<9} {row[2] or '-':<28} {row[3]}  {row[4]}")

        health = session.get(f"{base}/api/health", timeout=10).json()
        print("health after:", json.dumps(health, sort_keys=True))
        print(f"data dir: {data_dir}")
    finally:
        server.shutdown()

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
