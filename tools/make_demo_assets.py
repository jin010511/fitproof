#!/usr/bin/env python3
"""
Draw the demo assets: six garment illustrations and one synthetic figure.

Why draw them instead of downloading photos: the hackathon rules forbid third-party
trademarks, and every image in the repository has to be one the entrant may use. These
are flat vector-style illustrations of fictional garments, generated from the same
colour and silhouette data the catalogue uses.

Run: python3 tools/make_demo_assets.py
Output: app/static/garments/*.png, app/static/demo/figure.png
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "garments.json"
OUT = ROOT / "app" / "static"

WIDTH, HEIGHT = 700, 900
INK = (60, 64, 70)


def shade(colour: str, factor: float) -> tuple[int, int, int]:
    colour = colour.lstrip("#")
    rgb = tuple(int(colour[i : i + 2], 16) for i in (0, 2, 4))
    if factor >= 0:
        return tuple(int(channel + (255 - channel) * factor) for channel in rgb)
    return tuple(int(channel * (1 + factor)) for channel in rgb)


def draw_top(draw: ImageDraw.ImageDraw, colour: str, cropped: bool = False) -> None:
    body = shade(colour, 0)
    edge = shade(colour, -0.25)
    top_y = 210 if cropped else 190
    bottom_y = 640 if cropped else 700
    draw.polygon([(250, top_y), (450, top_y), (470, bottom_y), (230, bottom_y)], fill=body, outline=edge)
    # sleeves
    draw.polygon([(250, top_y), (170, 260), (196, 300), (250, top_y + 60)], fill=shade(colour, 0.04), outline=edge)
    draw.polygon([(450, top_y), (530, 260), (504, 300), (450, top_y + 60)], fill=shade(colour, 0.04), outline=edge)
    # collar
    draw.polygon([(320, top_y), (350, top_y + 46), (380, top_y)], fill=shade(colour, -0.12), outline=edge)
    # placket and buttons
    draw.line([(350, top_y + 46), (350, bottom_y - 10)], fill=edge, width=3)
    for y in range(top_y + 90, bottom_y - 40, 70):
        draw.ellipse([(343, y), (357, y + 14)], fill=shade(colour, -0.35))
    # hem
    draw.line([(232, bottom_y), (468, bottom_y)], fill=edge, width=4)


def draw_bottom(draw: ImageDraw.ImageDraw, colour: str) -> None:
    body = shade(colour, 0)
    edge = shade(colour, -0.25)
    # waistband
    draw.rounded_rectangle([252, 200, 448, 240], radius=8, fill=shade(colour, -0.08), outline=edge)
    # body
    draw.polygon([(252, 240), (448, 240), (452, 420), (248, 420)], fill=body, outline=edge)
    # legs
    draw.polygon([(248, 420), (342, 420), (334, 790), (252, 790)], fill=body, outline=edge)
    draw.polygon([(358, 420), (452, 420), (448, 790), (366, 790)], fill=body, outline=edge)
    # creases
    draw.line([(300, 250), (296, 780)], fill=shade(colour, 0.10), width=2)
    draw.line([(404, 250), (408, 780)], fill=shade(colour, 0.10), width=2)
    draw.line([(252, 240), (448, 240)], fill=edge, width=3)


def draw_dress(draw: ImageDraw.ImageDraw, colour: str) -> None:
    body = shade(colour, 0)
    edge = shade(colour, -0.25)
    draw.polygon([(268, 190), (432, 190), (446, 340), (254, 340)], fill=body, outline=edge)
    draw.polygon([(254, 340), (446, 340), (540, 760), (160, 760)], fill=body, outline=edge)
    # straps and neckline
    draw.line([(292, 190), (292, 236)], fill=edge, width=5)
    draw.line([(408, 190), (408, 236)], fill=edge, width=5)
    draw.arc([(300, 210), (400, 280)], start=0, end=180, fill=edge, width=4)
    # waist seam and pleats
    draw.line([(254, 340), (446, 340)], fill=edge, width=4)
    for x in range(200, 540, 60):
        draw.line([(350 + (x - 350) * 0.2, 344), (x, 756)], fill=shade(colour, 0.12), width=2)


def garment_image(garment: dict) -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    colour = garment.get("colour", "#cccccc")
    if garment["type"] == "top":
        draw_top(draw, colour, cropped="cropped" in garment["name"].lower())
    elif garment["type"] == "bottom":
        draw_bottom(draw, colour)
    else:
        draw_dress(draw, colour)
    return image


def figure_image() -> Image.Image:
    """A neutral synthetic figure, used for mock renders and screenshots."""
    image = Image.new("RGB", (WIDTH, HEIGHT), (246, 244, 239))
    draw = ImageDraw.Draw(image)
    skin = (214, 198, 184)
    cloth = (226, 221, 213)
    edge = (196, 190, 181)
    # head and neck
    draw.ellipse([(300, 96), (400, 196)], fill=skin)
    draw.rectangle([(332, 190), (368, 230)], fill=skin)
    # torso
    draw.polygon([(272, 230), (428, 230), (444, 470), (256, 470)], fill=cloth, outline=edge)
    # arms
    draw.polygon([(272, 240), (232, 300), (216, 560), (250, 566), (262, 310)], fill=skin)
    draw.polygon([(428, 240), (468, 300), (484, 560), (450, 566), (438, 310)], fill=skin)
    # legs
    draw.polygon([(258, 470), (342, 470), (336, 830), (268, 830)], fill=shade("#3f4650", 0))
    draw.polygon([(358, 470), (442, 470), (432, 830), (364, 830)], fill=shade("#3f4650", 0))
    draw.text((24, 24), "SYNTHETIC FIGURE — demo asset", fill=(150, 146, 138))
    return image


def main() -> int:
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    garments_dir = OUT / "garments"
    demo_dir = OUT / "demo"
    garments_dir.mkdir(parents=True, exist_ok=True)
    demo_dir.mkdir(parents=True, exist_ok=True)

    written = []
    for garment in catalogue["garments"]:
        target = OUT / garment["image"]
        target.parent.mkdir(parents=True, exist_ok=True)
        garment_image(garment).save(target, format="PNG")
        written.append(target)

    figure = demo_dir / "figure.png"
    figure_image().save(figure, format="PNG")
    written.append(figure)

    for path in written:
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
