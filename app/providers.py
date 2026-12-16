"""
Two renderers behind one interface.

`ClothsyProvider` is the real thing: it uploads the shopper photo and the garment,
starts a try-on, polls it, and copies the result to local storage so it survives the
24-hour result URL. It spends one credit per finished try-on.

`MockProvider` is what runs when no API key is configured. It pastes the garment
illustration over the photo with Pillow and prints a visible "demo composite" banner
on the image. It exists so the app can be developed, tested and demonstrated before
the key arrives, and it is impossible to mistake for a real try-on: the banner is
baked into the pixels, and the UI labels it as well.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

from .clothsy import ClothsyClient, ClothsyError


@dataclass
class RenderResult:
    image: bytes
    provider: str
    credits: int
    latency_ms: int
    tryon_id: str | None = None
    note: str | None = None


class MockProvider:
    name = "mock"
    label = "Demo composite — not a Clothsy try-on"

    def render(self, person_jpeg: bytes, garment: dict, size: str, garment_png: bytes) -> RenderResult:
        import io

        started = time.monotonic()
        person = Image.open(io.BytesIO(person_jpeg)).convert("RGBA")
        overlay = Image.open(io.BytesIO(garment_png)).convert("RGBA")

        target_width = int(person.width * 0.56)
        ratio = target_width / overlay.width
        overlay = overlay.resize((target_width, int(overlay.height * ratio)), Image.LANCZOS)

        x = (person.width - overlay.width) // 2
        y = int(person.height * 0.20)
        person.alpha_composite(overlay, (x, y))

        draw = ImageDraw.Draw(person)
        font = ImageFont.load_default()
        banner = f"DEMO COMPOSITE — {garment['name']} / {size} — not a Clothsy try-on"
        draw.rectangle(
            [(0, person.height - 34), (person.width, person.height)],
            fill=(20, 20, 24, 210),
        )
        draw.text((12, person.height - 24), banner, fill=(255, 255, 255, 255), font=font)
        draw.text(
            (12, 12),
            "Set CLOTHSY_API_KEY for a real try-on",
            fill=(255, 255, 255, 255),
            font=font,
        )

        buffer = io.BytesIO()
        person.convert("RGB").save(buffer, format="JPEG", quality=88, optimize=True)
        return RenderResult(
            image=buffer.getvalue(),
            provider=self.name,
            credits=0,
            latency_ms=int((time.monotonic() - started) * 1000),
            note="Rendered locally without the try-on API. Configure CLOTHSY_API_KEY for a real result.",
        )


class ClothsyProvider:
    name = "clothsy"
    label = "Clothsy AI try-on"

    def __init__(self, client: ClothsyClient):
        self.client = client

    def render(
        self,
        person_jpeg: bytes,
        garment: dict,
        size: str,
        garment_image: bytes,
        garment_mime: str = "image/jpeg",
        garment_filename: str = "garment.jpg",
        idempotency_key: str | None = None,
    ) -> RenderResult:
        started = time.monotonic()
        try:
            person = self.client.upload_image(person_jpeg, "image/jpeg", "shopper.jpg")
            garment_upload = self.client.upload_image(garment_image, garment_mime, garment_filename)
            title = f"{garment['name']} · {garment['brand']} · size {size}"
            created = self.client.create_tryon(
                person_image_id=person["id"],
                garment_image_id=garment_upload["id"],
                title=title,
                consent=True,
                idempotency_key=idempotency_key,
            )
            finished = self.client.wait_for(created["id"])
        except ClothsyError:
            raise

        if finished.status != "success" or not finished.result_url:
            return RenderResult(
                image=b"",
                provider=self.name,
                credits=0,
                latency_ms=int((time.monotonic() - started) * 1000),
                tryon_id=finished.id,
                note=finished.message or "The try-on did not finish; the credit was returned.",
            )

        image = self.client.download(finished.result_url)
        return RenderResult(
            image=image,
            provider=self.name,
            credits=1,
            latency_ms=int((time.monotonic() - started) * 1000),
            tryon_id=finished.id,
            note=None,
        )


def build_provider(config) -> tuple:
    """Return (provider, label, live: bool)."""
    key = config.get("CLOTHSY_API_KEY")
    if key:
        client = ClothsyClient(
            api_key=key,
            base_url=config.get("CLOTHSY_BASE_URL") or "https://api.clothsyai.fabricvton.com/api/v1",
            timeout=float(config.get("CLOTHSY_TIMEOUT") or 70),
            poll_interval=float(config.get("CLOTHSY_POLL_INTERVAL") or 2.5),
            poll_timeout=float(config.get("CLOTHSY_POLL_TIMEOUT") or 180),
        )
        return ClothsyProvider(client), ClothsyProvider.label, True
    return MockProvider(), MockProvider.label, False
