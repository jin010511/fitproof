"""
The Clothsy client, tested against a fake transport.

The point of these tests is the behaviour the API documentation asks for and that a
naive client gets wrong: one idempotency key across retries, retry only what is
retryable, honour Retry-After, never poll forever, and never spend a credit on a
request the shopper did not consent to.
"""

from __future__ import annotations

import json

import pytest
import requests

from app.clothsy import ClothsyClient, ClothsyError


class FakeResponse:
    def __init__(self, status: int, body=None, headers=None, content: bytes = b""):
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self.content = content
        self.text = json.dumps(body) if body is not None else ""

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, timeout=None, headers=None, **kwargs):
        self.calls.append({"method": method, "url": url, "headers": headers or {}, "kwargs": kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get(self, url, timeout=None):
        self.calls.append({"method": "GET", "url": url})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def client(responses, **kwargs):
    session = FakeSession(responses)
    sleeps = []
    instance = ClothsyClient(
        api_key="clothsy_live_test",
        session=session,
        sleep=sleeps.append,
        clock=lambda: 0.0,
        **kwargs,
    )
    return instance, session, sleeps


def test_upload_sends_multipart_and_returns_the_id():
    instance, session, _ = client([FakeResponse(201, {"id": "img_1", "expiresAt": "2026-12-12T00:00:00Z"})])
    body = instance.upload_image(b"\xff\xd8photo", "image/jpeg", "shopper.jpg")
    assert body["id"] == "img_1"
    call = session.calls[0]
    assert call["url"].endswith("/images")
    assert call["headers"]["Authorization"] == "Bearer clothsy_live_test"
    assert "files" in call["kwargs"]


def test_consent_is_required_before_any_request_is_sent():
    instance, session, _ = client([])
    with pytest.raises(ClothsyError) as error:
        instance.create_tryon("img_1", "img_2", "Shirt", consent=False)
    assert error.value.code == "CONSENT_REQUIRED"
    assert session.calls == []


def test_create_sends_an_idempotency_key_and_reuses_it_on_retry():
    responses = [
        FakeResponse(429, {"code": "RATE_LIMITED", "error": "slow down"}, {"Retry-After": "1"}),
        FakeResponse(202, {"id": "try_1", "status": "pending"}),
    ]
    instance, session, sleeps = client(responses)
    body = instance.create_tryon("img_1", "img_2", "Oxford shirt", consent=True, idempotency_key="abc-123")
    assert body["id"] == "try_1"
    keys = [call["headers"].get("Idempotency-Key") for call in session.calls]
    assert keys == ["abc-123", "abc-123"]
    assert sleeps == [1.0], "Retry-After should be honoured"
    payload = json.loads(session.calls[0]["kwargs"]["data"])
    assert payload["consent"] is True
    assert payload["personImageId"] == "img_1"
    assert payload["garmentImageId"] == "img_2"


def test_invalid_key_is_not_retried():
    instance, session, _ = client([FakeResponse(401, {"code": "INVALID_API_KEY", "error": "bad key"})])
    with pytest.raises(ClothsyError) as error:
        instance.create_tryon("img_1", "img_2", "Shirt", idempotency_key="k")
    assert error.value.code == "INVALID_API_KEY"
    assert error.value.retryable is False
    assert len(session.calls) == 1


def test_insufficient_credits_is_not_retried():
    instance, session, _ = client([FakeResponse(402, {"code": "INSUFFICIENT_CREDITS", "error": "no credits"})])
    with pytest.raises(ClothsyError) as error:
        instance.create_tryon("img_1", "img_2", "Shirt", idempotency_key="k")
    assert error.value.code == "INSUFFICIENT_CREDITS"
    assert len(session.calls) == 1


def test_network_error_is_retried_then_raises():
    instance, session, sleeps = client(
        [
            requests.ConnectionError("boom"),
            requests.ConnectionError("boom again"),
            requests.ConnectionError("still boom"),
            requests.ConnectionError("give up"),
        ],
        max_retries=3,
    )
    with pytest.raises(ClothsyError) as error:
        instance.get_tryon("try_1")
    assert error.value.code == "NETWORK_ERROR"
    assert len(session.calls) == 4
    assert sleeps == [1, 2, 4]


def test_server_error_then_success():
    instance, session, _ = client(
        [
            FakeResponse(503, {"code": "UNAVAILABLE", "error": "later"}),
            FakeResponse(200, {"id": "try_1", "status": "pending"}),
        ]
    )
    body = instance.get_tryon("try_1")
    assert body["status"] == "pending"
    assert len(session.calls) == 2


def test_wait_for_success_returns_result_url():
    instance, session, sleeps = client(
        [
            FakeResponse(200, {"id": "try_1", "status": "pending"}),
            FakeResponse(200, {"id": "try_1", "status": "success", "resultUrl": "https://example/i.jpg"}),
        ]
    )
    result = instance.wait_for("try_1")
    assert result.status == "success"
    assert result.result_url == "https://example/i.jpg"
    assert result.polls == 2
    assert sleeps == [2.5]


def test_wait_for_failed_carries_the_message():
    instance, _, _ = client(
        [FakeResponse(200, {"id": "try_1", "status": "failed", "message": "credit returned"})]
    )
    result = instance.wait_for("try_1")
    assert result.status == "failed"
    assert "credit returned" in result.message


def test_wait_for_gives_up_instead_of_polling_forever():
    ticks = {"value": 0.0}

    def clock():
        ticks["value"] += 100.0
        return ticks["value"]

    session = FakeSession([FakeResponse(200, {"id": "try_1", "status": "pending"}) for _ in range(10)])
    instance = ClothsyClient(
        api_key="k", session=session, sleep=lambda seconds: None, clock=clock, poll_timeout=150
    )
    with pytest.raises(ClothsyError) as error:
        instance.wait_for("try_1")
    assert error.value.code == "POLL_TIMEOUT"


def test_download_failure_is_reported():
    instance, _, _ = client([FakeResponse(404, None)])
    with pytest.raises(ClothsyError) as error:
        instance.download("https://example/missing.jpg")
    assert error.value.code == "RESULT_DOWNLOAD_FAILED"


def test_download_returns_bytes():
    instance, _, _ = client([FakeResponse(200, None, content=b"jpegdata")])
    assert instance.download("https://example/i.jpg") == b"jpegdata"
