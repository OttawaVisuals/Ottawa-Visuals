#!/usr/bin/env python3
"""Make the small images the pages load from the full-size files in originals/.

    python assets/resize_images.py

Widths are about three times the largest size each image is shown at, so they
stay sharp on high-density screens. Page links use the small files only. To add
artwork, put the full-size file in originals/ and run this again. Needs Pillow.
"""
from pathlib import Path

from PIL import Image

ASSETS = Path(__file__).resolve().parent
ORIGINALS = ASSETS / "originals"
WEALTH = ASSETS.parent / "Wealth" / "assets"

# originals subfolder -> (served folder, width in pixels)
FOLDERS = {
    "report-art": (ASSETS / "report-art", 640),  # shown up to 204 px wide
    "wealth": (WEALTH, 128),                     # section icons, up to 36 px
    "img": (ASSETS / "img", 192),                # header logo and tab icon
}
WIDTHS = {"households-assets.webp": 1120}        # wealth page header, up to 392 px


def main():
    before = after = 0
    for name, (out, width) in FOLDERS.items():
        for src in sorted((ORIGINALS / name).iterdir()):
            im = Image.open(src).convert("RGBA")
            w = min(WIDTHS.get(src.name, width), im.width)
            im = im.resize((w, round(im.height * w / im.width)), Image.Resampling.LANCZOS)
            dst = out / src.name
            if src.suffix == ".webp":
                im.save(dst, quality=90, alpha_quality=100, method=6)
            else:
                im.save(dst, optimize=True)
            before += src.stat().st_size
            after += dst.stat().st_size
            print(f"{src.stat().st_size / 1024:6.0f} KB -> {dst.stat().st_size / 1024:5.1f} KB  {dst.name}  {im.size}")
    print(f"total {before / 1e6:.2f} MB -> {after / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
