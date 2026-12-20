"""Build the report figures from raw dashboard screenshots + docs/img/capture_spec.json.

Input : docs/img/raw/<figure>.jpg   (screenshots of the live app, 1280 px wide; see scripts/capture_screens.py)
Spec  : docs/img/capture_spec.json  (live URL that reproduces the view, crop box, annotations)
Output: docs/img/report/<figure>.png (cropped, upscaled x2, annotated) - the images used by docs/final-report.md

Annotations are drawn only in empty areas (positions are in the spec), as an outlined shape plus a boxed label,
so they never hide data. Usage:  python scripts/annotate_screens.py
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "docs" / "img" / "raw", ROOT / "docs" / "img" / "report"
SCALE = 2
FONT_FILES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"]


def font(size: int):
    for f in FONT_FILES:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(name: str, fig: dict) -> Image.Image:
    im = Image.open(RAW / f"{name}.jpg").convert("RGB")
    x0, y0, x1, y1 = fig["crop"]
    im = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * SCALE, (y1 - y0) * SCALE), Image.LANCZOS)
    d, f = ImageDraw.Draw(im), font(12 * SCALE)
    for a in fig.get("annotations", []):
        b = [(v - (x0 if i % 2 == 0 else y0)) * SCALE for i, v in enumerate(a["box"])]
        for w, col in ((7, "white"), (3, "#1a1a1a")):
            (d.ellipse if a["shape"] == "ellipse" else d.rectangle)(b, outline=col, width=w)
        if a.get("label") and a.get("at"):
            tx, ty = (a["at"][0] - x0) * SCALE, (a["at"][1] - y0) * SCALE
            bb = d.textbbox((tx, ty), a["label"], font=f)
            d.rectangle([bb[0] - 6, bb[1] - 5, bb[2] + 6, bb[3] + 5], fill="white", outline="#1a1a1a", width=2)
            d.text((tx, ty), a["label"], fill="#1a1a1a", font=f)
    return im


def main() -> None:
    spec = json.loads((ROOT / "docs" / "img" / "capture_spec.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    figs = spec["figures"]
    for name, fig in figs.items():
        if name.endswith("_caption"):
            continue
        if not (RAW / f"{name}.jpg").exists():
            print(f"missing raw capture: {name}.jpg (see docs/screenshots.md)")
            continue
        im = render(name, fig)
        extra = fig.get("compose_with")
        if extra and (RAW / f"{extra}.jpg").exists():  # e.g. main view + sidebar caption side by side
            ex = render(extra, figs[extra])
            canvas = Image.new("RGB", (im.width + ex.width + 30, max(im.height, ex.height)), "white")
            canvas.paste(ex, (0, 0))
            canvas.paste(im, (ex.width + 30, 0))
            im = canvas
        im.save(OUT / f"{name}.png")
        print(f"{name}: {im.size[0]}x{im.size[1]}")


if __name__ == "__main__":
    main()
