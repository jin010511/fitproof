"""Storage and the credit ledger."""

from __future__ import annotations

from app.store import Store


def record(store: Store, **overrides) -> dict:
    base = {
        "id": "try-1",
        "created_at": "2026-12-11T10:00:00+00:00",
        "garment_id": "northwind-oxford-shirt",
        "size": "M",
        "person_hash": "a" * 64,
        "cache_key": "b" * 64,
        "provider": "mock",
        "status": "success",
        "result_path": "try-1.jpg",
        "credits": 0,
        "latency_ms": 120,
        "note": None,
        "error_code": None,
    }
    base.update(overrides)
    store.insert_tryon(base)
    return base


def test_cache_lookup_only_returns_successes(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    record(store, id="failed", cache_key="c" * 64, status="failed", result_path=None)
    assert store.find_by_cache_key("c" * 64) is None

    record(store)
    found = store.find_by_cache_key("b" * 64)
    assert found and found["id"] == "try-1"
    assert found["size"] == "M"


def test_ledger_sums_only_what_was_spent(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    store.add_ledger("tryon", "shirt", 1, "live")
    store.add_ledger("cache_hit", "shirt", 0, "reused")
    store.add_ledger("mock", "shirt", 0, "local")
    assert store.credits_spent() == 1
    kinds = [row["kind"] for row in store.recent_ledger()]
    assert kinds[0] == "mock" and "cache_hit" in kinds


def test_looks_round_trip_with_fit_json(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    store.save_look(
        {
            "token": "abc123abc123",
            "title": "Oxford shirt, size M",
            "garment_id": "northwind-oxford-shirt",
            "size": "M",
            "tryon_id": "try-1",
            "fit": {"recommended": "M", "confidence": "high", "return_risk": "low", "notes": ["ok"]},
        }
    )
    look = store.get_look("abc123abc123")
    assert look["fit"]["recommended"] == "M"
    assert look["fit"]["notes"] == ["ok"]
    assert store.get_look("nope") is None
    assert len(store.recent_looks()) == 1


def test_deleted_tryon_can_be_overwritten_without_losing_the_row(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    record(store)
    store.insert_tryon(dict(record(store), status="deleted", result_path=None))
    row = store.get_tryon("try-1")
    assert row["status"] == "deleted"
    assert row["result_path"] is None
    assert store.count_tryons() == 0
