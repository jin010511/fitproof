"""
FitProof — see it on you, and know whether it fits.

The application factory wires four things together: the catalogue, the store (SQLite
plus the credit ledger), the renderer (Clothsy live, or a clearly labelled local
mock), and the Flask routes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from flask import Flask

from .catalogue import load_catalogue
from .providers import build_provider
from .store import Store

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass
class Services:
    catalogue: dict
    store: Store
    provider: object
    provider_label: str
    live: bool
    results_dir: Path
    assets_dir: Path


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")

    data_dir = Path(os.environ.get("FITPROOF_DATA_DIR", BASE_DIR / "data"))
    results_dir = Path(os.environ.get("FITPROOF_RESULTS_DIR", data_dir / "results"))

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-secret-change-me"),
        MAX_CONTENT_LENGTH=int(os.environ.get("MAX_UPLOAD_BYTES", 6 * 1024 * 1024)),
        DATA_DIR=str(data_dir),
        DB_PATH=os.environ.get("FITPROOF_DB", str(data_dir / "fitproof.sqlite3")),
        RESULTS_DIR=str(results_dir),
        CATALOGUE_PATH=os.environ.get("FITPROOF_CATALOGUE", str(data_dir / "garments.json")),
        MAX_CREDITS=int(os.environ.get("MAX_CREDITS", "100")),
        CLOTHSY_API_KEY=os.environ.get("CLOTHSY_API_KEY", ""),
        CLOTHSY_BASE_URL=os.environ.get("CLOTHSY_BASE_URL", "https://api.clothsyai.fabricvton.com/api/v1"),
        CLOTHSY_POLL_INTERVAL=float(os.environ.get("CLOTHSY_POLL_INTERVAL", "2.5")),
        CLOTHSY_POLL_TIMEOUT=float(os.environ.get("CLOTHSY_POLL_TIMEOUT", "180")),
        RETENTION_DAYS=int(os.environ.get("PHOTO_RETENTION_DAYS", "30")),
        ALLOW_MOCK=os.environ.get("FITPROOF_ALLOW_MOCK", "1") == "1",
    )
    if overrides:
        app.config.update(overrides)

    results_dir.mkdir(parents=True, exist_ok=True)

    catalogue = load_catalogue(app.config["CATALOGUE_PATH"])
    store = Store(app.config["DB_PATH"])
    provider, provider_label, live = build_provider(app.config)

    app.extensions["fitproof"] = Services(
        catalogue=catalogue,
        store=store,
        provider=provider,
        provider_label=provider_label,
        live=live,
        results_dir=results_dir,
        assets_dir=BASE_DIR / "static",
    )

    from .routes import bp

    app.register_blueprint(bp)
    return app


def services(app) -> Services:
    return app.extensions["fitproof"]
