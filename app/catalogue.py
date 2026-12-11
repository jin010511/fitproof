"""Garment catalogue: loading, validation and small helpers."""

from __future__ import annotations

import json
from pathlib import Path

VALID_TYPES = {"top", "bottom", "dress"}
VALID_LANDMARKS = {"chest", "waist", "hip", "inseam", "length"}


class CatalogueError(ValueError):
    pass


def load_catalogue(path: str | Path) -> dict:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    garments = data.get("garments") or []
    if not garments:
        raise CatalogueError(f"{path} contains no garments")

    seen = set()
    for garment in garments:
        for field in ("id", "name", "brand", "type", "sizes", "landmarks", "image"):
            if field not in garment:
                raise CatalogueError(f"garment {garment.get('id', '?')} is missing {field}")
        if garment["id"] in seen:
            raise CatalogueError(f"duplicate garment id {garment['id']}")
        seen.add(garment["id"])
        if garment["type"] not in VALID_TYPES:
            raise CatalogueError(f"{garment['id']}: unknown type {garment['type']}")
        unknown = set(garment["landmarks"]) - VALID_LANDMARKS
        if unknown:
            raise CatalogueError(f"{garment['id']}: unknown landmarks {sorted(unknown)}")
        if not garment["sizes"]:
            raise CatalogueError(f"{garment['id']}: no sizes")
        for size in garment["sizes"]:
            if "label" not in size:
                raise CatalogueError(f"{garment['id']}: size without a label")
            for landmark in garment["landmarks"]:
                if landmark not in size:
                    raise CatalogueError(
                        f"{garment['id']} size {size['label']}: missing {landmark}"
                    )

    return {
        "version": data.get("version", 1),
        "fit_targets": data.get("fit_targets") or {},
        "garments": garments,
        "by_id": {garment["id"]: garment for garment in garments},
    }


def get(catalogue: dict, garment_id: str) -> dict | None:
    return catalogue["by_id"].get(garment_id)


def types_label(garment_type: str) -> str:
    return {"top": "Top", "bottom": "Bottom", "dress": "Dress"}.get(garment_type, garment_type.title())
