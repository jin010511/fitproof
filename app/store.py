"""
SQLite storage and the credit ledger.

Three jobs:

1. Remember every try-on, so a repeated request for the same photo, garment and
   size is served from disk instead of being charged again.
2. Keep a ledger of what was actually spent — one row per finished live try-on, a
   row for every cache hit, and a row for every mock render. The admin page reads
   this, so the app can never claim a credit was spent when it was not.
3. Save looks, which is what the "wardrobe" half of the app is built on.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS tryons (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    garment_id TEXT NOT NULL,
    size TEXT NOT NULL,
    person_hash TEXT NOT NULL,
    cache_key TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,
    status TEXT NOT NULL,
    result_path TEXT,
    credits INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    note TEXT,
    error_code TEXT
);
CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    garment_id TEXT,
    credits INTEGER NOT NULL DEFAULT 0,
    note TEXT
);
CREATE TABLE IF NOT EXISTS looks (
    token TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    title TEXT NOT NULL,
    garment_id TEXT NOT NULL,
    size TEXT NOT NULL,
    tryon_id TEXT NOT NULL,
    fit_json TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.executescript(SCHEMA)
            self._connection.commit()

    # -- try-ons -----------------------------------------------------------

    def find_by_cache_key(self, cache_key: str):
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM tryons WHERE cache_key = ? AND status = 'success'", (cache_key,)
            ).fetchone()
        return dict(row) if row else None

    def insert_tryon(self, record: dict) -> None:
        columns = (
            "id",
            "created_at",
            "garment_id",
            "size",
            "person_hash",
            "cache_key",
            "provider",
            "status",
            "result_path",
            "credits",
            "latency_ms",
            "note",
            "error_code",
        )
        values = [record.get(column) for column in columns]
        with self._lock:
            self._connection.execute(
                f"INSERT OR REPLACE INTO tryons ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
                values,
            )
            self._connection.commit()

    def get_tryon(self, tryon_id: str):
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM tryons WHERE id = ?", (tryon_id,)
            ).fetchone()
        return dict(row) if row else None

    def count_tryons(self) -> int:
        with self._lock:
            return self._connection.execute(
                "SELECT COUNT(*) FROM tryons WHERE status = 'success'"
            ).fetchone()[0]

    # -- ledger ------------------------------------------------------------

    def add_ledger(self, kind: str, garment_id: str | None, credits: int, note: str = "") -> None:
        with self._lock:
            self._connection.execute(
                "INSERT INTO ledger (at, kind, garment_id, credits, note) VALUES (?, ?, ?, ?, ?)",
                (now_iso(), kind, garment_id, credits, note),
            )
            self._connection.commit()

    def credits_spent(self) -> int:
        with self._lock:
            row = self._connection.execute(
                "SELECT COALESCE(SUM(credits), 0) FROM ledger"
            ).fetchone()
        return int(row[0])

    def recent_ledger(self, limit: int = 50) -> list[dict]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM ledger ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    # -- looks -------------------------------------------------------------

    def save_look(self, look: dict) -> None:
        with self._lock:
            self._connection.execute(
                "INSERT OR REPLACE INTO looks (token, created_at, title, garment_id, size, tryon_id, fit_json)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    look["token"],
                    look.get("created_at") or now_iso(),
                    look["title"],
                    look["garment_id"],
                    look["size"],
                    look["tryon_id"],
                    json.dumps(look.get("fit"), ensure_ascii=False) if look.get("fit") else None,
                ),
            )
            self._connection.commit()

    def get_look(self, token: str):
        with self._lock:
            row = self._connection.execute("SELECT * FROM looks WHERE token = ?", (token,)).fetchone()
        if not row:
            return None
        look = dict(row)
        look["fit"] = json.loads(look["fit_json"]) if look.get("fit_json") else None
        return look

    def recent_looks(self, limit: int = 12) -> list[dict]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM looks ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]
