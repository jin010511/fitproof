#!/usr/bin/env python3
"""
Real-HTTP smoke test: start the app, walk the shopper journey with requests.

The pytest suite uses Flask's test client, which never opens a socket. This script
does the same journey over HTTP against a real server, so a broken WSGI setup, a
static file path, or a response header problem shows up before the demo does.

    PYTHONPATH=. python3 tools/smoke_test.py
"""

from __future__ import annotations

import io
import pathlib
import tempfile
import threading

import requests
from PIL import Image
from werkzeug.serving import make_server

from app import create_app

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 5058


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}{(' — ' + detail) if detail else ''}")
    if not condition:
        raise SystemExit(1)


def main() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="fitproof-smoke-"))
    app = create_app(
        {
            "DB_PATH": str(tmp / "smoke.sqlite3"),
            "RESULTS_DIR": str(tmp / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
            "CLOTHSY_API_KEY": "",
        }
    )
    server = make_server("127.0.0.1", PORT, app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    session = requests.Session()

    try:
        home = session.get(base, timeout=10)
        check("GET /", home.status_code == 200 and "Oxford shirt" in home.text)

        garment = session.get(f"{base}/garments/atelier-nine-linen-dress", timeout=10)
        check("GET /garments/<id>", garment.status_code == 200 and "Size chart" in garment.text)

        fit = session.post(
            f"{base}/garments/atelier-nine-linen-dress/fit",
            data={"chest": "98", "waist": "82", "hip": "100", "preference": "regular"},
            timeout=10,
        )
        check("POST fit", fit.status_code == 200 and "Recommended" in fit.text, "verdict page")

        figure = (ROOT / "app" / "static" / "demo" / "figure.png").read_bytes()
        fields = {
            "garment_id": "atelier-nine-linen-dress",
            "size": "M",
            "consent": "on",
            "adult": "on",
            "chest": "98",
            "waist": "82",
            "hip": "100",
        }
        tryon = session.post(
            f"{base}/try-on",
            data=fields,
            files={"photo": ("figure.png", figure, "image/png")},
            timeout=60,
            allow_redirects=True,
        )
        check("POST /try-on", tryon.status_code == 200 and "Does it fit?" in tryon.text)
        check("mock banner is in the page", "Demo composite" in tryon.text or "demo composite" in tryon.text)

        match = tryon.url.rstrip("/").split("/")[-1]
        image = session.get(f"{base}/result/{match}.jpg", timeout=10)
        check("GET result image", image.status_code == 200 and image.content[:2] == b"\xff\xd8")
        reopened = Image.open(io.BytesIO(image.content))
        check("result is a real image", reopened.width > 100 and reopened.height > 100,
              f"{reopened.width}×{reopened.height}")

        cached = session.post(
            f"{base}/try-on",
            data={key: value for key, value in fields.items() if key not in {"chest", "waist", "hip"}},
            files={"photo": ("figure.png", figure, "image/png")},
            timeout=60,
            allow_redirects=True,
        )
        check("repeat try-on is cached", "already exists" in cached.text)

        look = session.post(f"{base}/looks", data={"tryon_id": match, "title": "Smoke look"}, timeout=10)
        check("POST /looks", look.status_code == 200 and "Smoke look" in look.text)

        ledger = session.get(f"{base}/admin/credits", timeout=10)
        check("GET /admin/credits", ledger.status_code == 200 and "Credits spent" in ledger.text)

        health = session.get(f"{base}/api/health", timeout=10).json()
        check("GET /api/health", health["ok"] and health["garments"] == 6, str(health))

        missing = session.get(f"{base}/garments/nope", timeout=10)
        check("404 is readable", missing.status_code == 404 and "Not found" in missing.text)

        deleted = session.post(f"{base}/try-on/{match}/delete", timeout=10)
        check("delete", deleted.status_code == 200 and "deleted" in deleted.text)
        check("deleted image is gone", session.get(f"{base}/result/{match}.jpg", timeout=10).status_code == 404)
    finally:
        server.shutdown()

    print("\nSmoke test finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
