"""Build the AEM logo assets from the authoritative template raster.

The brand mark lives in ``template_base.png`` (bottom-centre, blue icon + white
wordmark on dark navy). This script cuts it out, reconstructs per-pixel alpha,
and writes two ready-to-paste RGBA assets:

  assets/aem-logo-light.png  - for dark backgrounds (white wordmark)
  assets/aem-logo-dark.png   - for light backgrounds (navy wordmark)

Run: py "instagram auto/aem-card-service/build_logo_assets.py"
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "template_base.png"
ASSETS = HERE.parent / "assets"

# Bounding box of the mark inside template_base.png (measured, inclusive).
BOX = (459, 972, 621, 1040)

BACKGROUND = np.array([3, 26, 58], dtype=float)   # dark navy template backdrop
ICON_BLUE = np.array([5, 140, 194], dtype=float)  # brand icon blue
WORD_WHITE = np.array([255, 255, 255], dtype=float)
WORD_DARK = np.array([10, 71, 119], dtype=float)  # palette navy


def _unblend(pixels: np.ndarray, fg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Project each pixel onto the bg->fg segment: returns (alpha, residual)."""
    direction = fg - BACKGROUND
    denom = float(direction @ direction)
    alpha = ((pixels - BACKGROUND) @ direction) / denom
    alpha = np.clip(alpha, 0.0, 1.0)
    reconstructed = BACKGROUND + alpha[..., None] * direction
    residual = np.linalg.norm(pixels - reconstructed, axis=-1)
    return alpha, residual


def extract() -> Image.Image:
    rgb = np.array(Image.open(TEMPLATE).convert("RGB").crop(BOX), dtype=float)

    a_blue, r_blue = _unblend(rgb, ICON_BLUE)
    a_white, r_white = _unblend(rgb, WORD_WHITE)

    # Each pixel belongs to whichever unblend explains it with less residual.
    use_white = r_white < r_blue
    alpha = np.where(use_white, a_white, a_blue)

    rgba = np.zeros((*alpha.shape, 4), dtype=np.uint8)
    rgba[..., :3] = np.where(use_white[..., None], WORD_WHITE, ICON_BLUE).astype(np.uint8)
    rgba[..., 3] = np.round(alpha * 255).astype(np.uint8)

    # Drop haze that is just compression noise around the mark.
    rgba[..., 3][rgba[..., 3] < 12] = 0

    image = Image.fromarray(rgba, "RGBA")
    bbox = image.getbbox()
    return image.crop(bbox) if bbox else image


def recolor(image: Image.Image, source: np.ndarray, target: np.ndarray) -> Image.Image:
    data = np.array(image, dtype=np.uint8)
    rgb = data[..., :3].astype(float)
    near = np.linalg.norm(rgb - source, axis=-1) < 40
    data[..., :3][near] = target.astype(np.uint8)
    return Image.fromarray(data, "RGBA")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    mark = extract()
    mark.save(ASSETS / "aem-logo-light.png")

    dark = recolor(mark, WORD_WHITE, WORD_DARK)
    dark.save(ASSETS / "aem-logo-dark.png")

    print(f"light: {mark.size}  dark: {dark.size}")
    print(f"wrote {ASSETS}")


if __name__ == "__main__":
    main()
