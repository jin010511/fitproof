"""
A small, honest client for the Clothsy AI try-on API.

Written against the published docs (https://clothsyai.fabricvton.com/docs/api,
read 2026-12-11):

    POST /api/v1/images         multipart, returns {id, expiresAt}       free
    POST /api/v1/tryons         JSON + Idempotency-Key, returns {id,…}    1 credit on success
    GET  /api/v1/tryons/{id}    poll every 2–3 s, status pending|success|failed

The behaviour the docs ask for, implemented rather than described:

* one Idempotency-Key per shopper click, reused on every retry, so a retry can never
  be charged twice;
* retry 429/500/502/503 and network errors with backoff, honour Retry-After;
* do not retry 400/401/402/403/413/422 unchanged;
* poll at most every 2.5 s and give up instead of polling forever;
* the key never leaves the server.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass

import requests

DEFAULT_BASE_URL = "https://api.clothsyai.fabricvton.com/api/v1"
RETRYABLE_STATUSES = {429, 500, 502, 503}
RETRYABLE_CODES = {"RATE_LIMITED", "INTERNAL_ERROR", "START_FAILED", "UNAVAILABLE"}
NON_RETRYABLE_CODES = {
    "MISSING_IDEMPOTENCY_KEY",
    "INVALID_IMAGE_URL",
    "IMAGE_DOWNLOAD_FAILED",
    "UNSUPPORTED_IMAGE",
    "INVALID_IMAGE_ID",
    "INVALID_API_KEY",
    "INSUFFICIENT_CREDITS",
    "CONSENT_REQUIRED",
    "IMAGE_TOO_LARGE",
    "PERSON_PHOTO_REJECTED",
    "IMAGE_REJECTED",
    "GARMENT_REJECTED",
}


@dataclass
class ClothsyError(Exception):
    code: str
    message: str
    status: int = 0
    retryable: bool = False

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.code}: {self.message}"


@dataclass
class TryOn:
    id: str
    status: str
    result_url: str | None = None
    message: str | None = None
    polls: int = 0
    latency_ms: int = 0


class ClothsyClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        session: requests.Session | None = None,
        timeout: float = 70.0,
        sleep=time.sleep,
        clock=time.monotonic,
        max_retries: int = 3,
        poll_interval: float = 2.5,
        poll_timeout: float = 180.0,
    ):
        if not api_key:
            raise ValueError("A Clothsy API key is required for the live provider.")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.sleep = sleep
        self.clock = clock
        self.max_retries = max_retries
        self.poll_interval = poll_interval
        self.poll_timeout = poll_timeout

    # -- transport ---------------------------------------------------------

    def _headers(self, extra: dict | None = None) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if extra:
            headers.update(extra)
        return headers

    def _parse_error(self, response) -> ClothsyError:
        code = "INTERNAL_ERROR"
        message = f"HTTP {response.status_code}"
        try:
            body = response.json()
            code = body.get("code", code)
            message = body.get("error", message)
        except (ValueError, AttributeError):
            text = getattr(response, "text", "") or ""
            if text:
                message = text[:200]
        retryable = response.status_code in RETRYABLE_STATUSES or code in RETRYABLE_CODES
        if code in NON_RETRYABLE_CODES:
            retryable = False
        return ClothsyError(code=code, message=message, status=response.status_code, retryable=retryable)

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{self.base_url}{path}"
        provided_headers = kwargs.pop("headers", None)
        last_error: ClothsyError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.request(
                    method,
                    url,
                    timeout=self.timeout,
                    headers=self._headers(provided_headers),
                    **kwargs,
                )
            except requests.RequestException as exc:
                last_error = ClothsyError(
                    code="NETWORK_ERROR", message=str(exc), status=0, retryable=True
                )
                if attempt >= self.max_retries:
                    raise last_error from exc
                self.sleep(min(2 ** attempt, 8))
                continue

            if response.status_code < 400:
                try:
                    return response.json()
                except ValueError as exc:
                    raise ClothsyError(
                        code="BAD_RESPONSE",
                        message="The try-on service returned a response that was not JSON.",
                        status=response.status_code,
                    ) from exc

            error = self._parse_error(response)
            last_error = error
            if not error.retryable or attempt >= self.max_retries:
                raise error
            wait = self._retry_after(response, attempt)
            self.sleep(wait)

        raise last_error or ClothsyError(code="UNKNOWN", message="The request failed.")

    def _retry_after(self, response, attempt: int) -> float:
        header = getattr(response, "headers", {}) or {}
        raw = header.get("Retry-After") if hasattr(header, "get") else None
        if raw:
            try:
                return min(float(raw), 30.0)
            except (TypeError, ValueError):
                pass
        return min(2 ** attempt, 8)

    # -- endpoints ---------------------------------------------------------

    def upload_image(self, data: bytes, content_type: str = "image/jpeg", filename: str = "photo.jpg") -> dict:
        files = {"file": (filename, data, content_type)}
        body = self._request("POST", "/images", files=files, data={})
        if "id" not in body:
            raise ClothsyError(code="BAD_RESPONSE", message="Upload returned no image id.")
        return body

    def create_tryon(
        self,
        person_image_id: str,
        garment_image_id: str,
        title: str,
        consent: bool = True,
        idempotency_key: str | None = None,
    ) -> dict:
        if consent is not True:
            raise ClothsyError(
                code="CONSENT_REQUIRED",
                message="The shopper has to agree before their photo is processed.",
                status=403,
            )
        key = idempotency_key or str(uuid.uuid4())
        payload = {
            "personImageId": person_image_id,
            "garmentImageId": garment_image_id,
            "title": title[:120],
            "consent": True,
        }
        body = self._request(
            "POST",
            "/tryons",
            headers={"Content-Type": "application/json", "Idempotency-Key": key},
            data=json.dumps(payload),
        )
        if "id" not in body:
            raise ClothsyError(code="BAD_RESPONSE", message="Try-on creation returned no id.")
        return body

    def get_tryon(self, tryon_id: str) -> dict:
        return self._request("GET", f"/tryons/{tryon_id}")

    def wait_for(self, tryon_id: str, on_poll=None) -> TryOn:
        started = self.clock()
        polls = 0
        while True:
            polls += 1
            body = self.get_tryon(tryon_id)
            status = body.get("status", "pending")
            if status == "success":
                return TryOn(
                    id=tryon_id,
                    status="success",
                    result_url=body.get("resultUrl"),
                    polls=polls,
                    latency_ms=int((self.clock() - started) * 1000),
                )
            if status == "failed":
                return TryOn(
                    id=tryon_id,
                    status="failed",
                    message=body.get("message") or "The try-on did not finish; the credit was returned.",
                    polls=polls,
                    latency_ms=int((self.clock() - started) * 1000),
                )
            if on_poll:
                on_poll(polls, status)
            if (self.clock() - started) >= self.poll_timeout:
                raise ClothsyError(
                    code="POLL_TIMEOUT",
                    message=(
                        f"The try-on was still {status} after {int(self.poll_timeout)} seconds. "
                        "It may finish later; try again in a minute."
                    ),
                    retryable=False,
                )
            self.sleep(self.poll_interval)

    def download(self, url: str) -> bytes:
        response = self.session.get(url, timeout=self.timeout)
        if response.status_code != 200:
            raise ClothsyError(
                code="RESULT_DOWNLOAD_FAILED",
                message=f"Could not copy the result image (HTTP {response.status_code}).",
                status=response.status_code,
            )
        return response.content
