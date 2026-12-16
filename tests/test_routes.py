"""End-to-end routes through the Flask test client, with the mock renderer."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app import create_app

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DB_PATH": str(tmp_path / "app.sqlite3"),
            "RESULTS_DIR": str(tmp_path / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
            "CLOTHSY_API_KEY": "",
            "MAX_CREDITS": 100,
        }
    )
    application.config["TMP"] = str(tmp_path)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def photo() -> io.BytesIO:
    buffer = io.BytesIO()
    image = Image.new("RGB", (600, 900), (210, 200, 190))
    image.save(buffer, format="JPEG")
    buffer.seek(0)
    return buffer


def measurements() -> dict:
    return {"chest": "98", "waist": "82", "hip": "100", "inseam": "78", "preference": "regular"}


def test_home_lists_the_collection(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "The collection" in body
    assert "Oxford shirt" in body
    assert "Demo mode" in body


def test_garment_page_shows_the_size_chart(client):
    response = client.get("/garments/northwind-oxford-shirt")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Size chart" in body
    assert "Get the size verdict" in body


def test_unknown_garment_is_a_readable_404(client):
    response = client.get("/garments/does-not-exist")
    assert response.status_code == 404
    assert "Not found" in response.get_data(as_text=True)


def test_fit_post_returns_a_recommendation(client):
    response = client.post("/garments/northwind-oxford-shirt/fit", data=measurements())
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "The fit verdict" in body
    assert "Recommended" in body
    assert "Size S" in body or ">S<" in body


def test_fit_post_rejects_missing_measurements(client):
    response = client.post("/garments/northwind-oxford-shirt/fit", data={"waist": "82"})
    assert response.status_code == 400
    assert "Chest is needed" in response.get_data(as_text=True)


def test_try_on_requires_consent(client):
    response = client.post(
        "/try-on",
        data={"garment_id": "northwind-oxford-shirt", "size": "M", "photo": (photo(), "me.jpg")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "cannot run without your agreement" in response.get_data(as_text=True)


def test_try_on_requires_an_adult_confirmation(client):
    response = client.post(
        "/try-on",
        data={
            "garment_id": "northwind-oxford-shirt",
            "size": "M",
            "consent": "on",
            "photo": (photo(), "me.jpg"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "only available for adults" in response.get_data(as_text=True)


def test_full_try_on_flow_with_mock_renderer(client, app):
    response = client.post(
        "/try-on",
        data={
            "garment_id": "northwind-oxford-shirt",
            "size": "M",
            "consent": "on",
            "adult": "on",
            "chest": "98",
            "waist": "82",
            "preference": "regular",
            "photo": (photo(), "me.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    location = response.headers["Location"]
    assert "/try-on/" in location

    page = client.get(location)
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Demo composite" in html or "demo composite" in html
    assert "Does it fit?" in html

    tryon_id = location.rstrip("/").split("/")[-1]
    image = client.get(f"/result/{tryon_id}.jpg")
    assert image.status_code == 200
    assert image.mimetype == "image/jpeg"
    assert image.headers["Cache-Control"].startswith("no-store")


def test_second_identical_try_on_is_served_from_cache(client, app):
    payload = {
        "garment_id": "northwind-oxford-shirt",
        "size": "M",
        "consent": "on",
        "adult": "on",
        "photo": (photo(), "me.jpg"),
    }
    first = client.post("/try-on", data=dict(payload), content_type="multipart/form-data")
    second = client.post(
        "/try-on",
        data=dict(payload, photo=(photo(), "me.jpg")),
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert second.status_code == 200
    assert "already exists" in second.get_data(as_text=True)

    store = app.extensions["fitproof"].store
    kinds = [row["kind"] for row in store.recent_ledger()]
    assert "cache_hit" in kinds
    assert store.count_tryons() == 1
    assert store.credits_spent() == 0
    assert first.status_code == 302


def test_delete_removes_the_image(client, app):
    response = client.post(
        "/try-on",
        data={
            "garment_id": "atelier-nine-linen-dress",
            "size": "S",
            "consent": "on",
            "adult": "on",
            "photo": (photo(), "me.jpg"),
        },
        content_type="multipart/form-data",
    )
    tryon_id = response.headers["Location"].rstrip("/").split("/")[-1]
    assert client.get(f"/result/{tryon_id}.jpg").status_code == 200

    deleted = client.post(f"/try-on/{tryon_id}/delete", follow_redirects=True)
    assert "deleted from this app" in deleted.get_data(as_text=True)
    assert client.get(f"/result/{tryon_id}.jpg").status_code == 404
    assert client.get(f"/try-on/{tryon_id}").status_code == 404


def test_saving_a_look_produces_a_share_page(client):
    response = client.post(
        "/try-on",
        data={
            "garment_id": "northwind-oxford-shirt",
            "size": "S",
            "consent": "on",
            "adult": "on",
            "chest": "98",
            "waist": "82",
            "photo": (photo(), "me.jpg"),
        },
        content_type="multipart/form-data",
    )
    tryon_id = response.headers["Location"].rstrip("/").split("/")[-1]
    saved = client.post("/looks", data={"tryon_id": tryon_id, "title": "Interview shirt"})
    assert saved.status_code == 302
    look_page = client.get(saved.headers["Location"])
    assert look_page.status_code == 200
    html = look_page.get_data(as_text=True)
    assert "Interview shirt" in html
    assert "The verdict behind this look" in html


def test_credit_ledger_page_reports_the_budget(client, app):
    client.post(
        "/try-on",
        data={
            "garment_id": "northwind-oxford-shirt",
            "size": "M",
            "consent": "on",
            "adult": "on",
            "photo": (photo(), "me.jpg"),
        },
        content_type="multipart/form-data",
    )
    response = client.get("/admin/credits")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Credit ledger" in html
    assert "Credits spent" in html
    assert "mock" in html


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert body["live"] is False
    assert body["garments"] == 6


def test_privacy_page(client):
    response = client.get("/privacy")
    assert response.status_code == 200
    assert "Your photo" in response.get_data(as_text=True)


def test_live_mode_refuses_to_overspend(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DB_PATH": str(tmp_path / "app.sqlite3"),
            "RESULTS_DIR": str(tmp_path / "results"),
            "CATALOGUE_PATH": str(ROOT / "data" / "garments.json"),
            "CLOTHSY_API_KEY": "clothsy_live_test",
            "MAX_CREDITS": 0,
        }
    )
    with application.test_client() as live_client:
        response = live_client.post(
            "/try-on",
            data={
                "garment_id": "northwind-oxford-shirt",
                "size": "M",
                "consent": "on",
                "adult": "on",
                "photo": (photo(), "me.jpg"),
            },
            content_type="multipart/form-data",
        )
    assert response.status_code == 402
    assert "budget" in response.get_data(as_text=True)


def test_too_large_upload_is_explained(app):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DB_PATH": app.config["DB_PATH"],
            "RESULTS_DIR": app.config["RESULTS_DIR"],
            "CATALOGUE_PATH": app.config["CATALOGUE_PATH"],
            "MAX_CONTENT_LENGTH": 1024,
        }
    )
    with application.test_client() as small:
        response = small.post(
            "/try-on",
            data={"garment_id": "northwind-oxford-shirt", "size": "M", "photo": (photo(), "me.jpg")},
            content_type="multipart/form-data",
        )
    assert response.status_code == 413
    assert "too large" in response.get_data(as_text=True)


def test_garment_upload_uses_the_product_photo(app):
    """The try-on API gets the photograph, not the flat illustration (it rejects those)."""
    from app.catalogue import get
    from app.routes import _garment_for_api

    with app.app_context():
        garment = get(app.extensions["fitproof"].catalogue, "northwind-oxford-shirt")
        data, content_type, filename = _garment_for_api(garment)

    assert content_type == "image/jpeg"
    assert filename.endswith(".jpg")
    assert data[:2] == b"\xff\xd8"
    assert garment["photo"] != garment["image"]


def test_garment_upload_falls_back_to_the_illustration(app):
    from app.routes import _garment_for_api

    with app.app_context():
        data, content_type, filename = _garment_for_api(
            {"id": "x", "image": "garments/northwind-oxford-shirt.png"}
        )

    assert content_type == "image/png"
    assert filename.endswith(".png")
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
