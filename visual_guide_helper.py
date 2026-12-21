"""Local helper for the 022 visual guideline post-processing step.

The helper is intentionally dependency-light and offline: it validates the
metadata contract for an AI-generated Alibaba Wan image, records the
1280x720 -> 1050x613 crop/resize mapping, and checks the approved palette.
No network calls, uploads, or publishing are performed.
"""

from __future__ import annotations

from typing import Any

VISUAL_GUIDE_SIZE = (1050, 613)
SOURCE_SIZE = (1280, 720)
APPROVED_PALETTE = {
    "#0A4777",  # Navy
    "#41A1C8",  # Blue
    "#22B7BB",  # Green
    "#031A3A",  # Dark Navy
    "#F1F8F8",  # Light Grey
    "#FFFFFF",  # White
    "#202020",  # Black
}


def crop_and_resize_plan(source_width: int = SOURCE_SIZE[0], source_height: int = SOURCE_SIZE[1]) -> dict[str, Any]:
    """Return the deterministic crop/resize plan for the visual guideline."""
    target_width, target_height = VISUAL_GUIDE_SIZE
    scale = target_height / source_height
    scaled_width = round(source_width * scale)
    crop_x = max(0, (scaled_width - target_width) // 2)
    return {
        "source_size": f"{source_width}×{source_height}",
        "final_size": f"{target_width}×{target_height}",
        "scale": scale,
        "scaled_width": scaled_width,
        "crop_x": crop_x,
        "crop_y": 0,
    }


def validate_generated_image(metadata: dict[str, Any]) -> dict[str, Any]:
    """Validate AI-generated image metadata against the visual guideline contract."""
    reasons: list[str] = []
    image_url = str(metadata.get("image_url") or metadata.get("final_image_url") or "").strip()
    final_width = int(metadata.get("final_width") or VISUAL_GUIDE_SIZE[0])
    final_height = int(metadata.get("final_height") or VISUAL_GUIDE_SIZE[1])
    palette = [str(value).upper() for value in (metadata.get("palette") or [])]
    logo_variant = str(metadata.get("logo_variant") or "").lower()
    background = str(metadata.get("background") or "light").lower()

    if not image_url:
        reasons.append("missing_image_url")
    if (final_width, final_height) != VISUAL_GUIDE_SIZE:
        reasons.append("invalid_final_size")
    if any(color not in APPROVED_PALETTE for color in palette):
        reasons.append("invalid_palette")
    if logo_variant not in {"light", "dark"}:
        reasons.append("invalid_logo_variant")
    if logo_variant == background:
        reasons.append("logo_background_mismatch")

    return {
        "validation_passed": not reasons,
        "skip_reason": ",".join(reasons) or None,
        "crop_resize_plan": crop_and_resize_plan(),
    }


if __name__ == "__main__":
    sample = {
        "image_url": "https://image.test/generated.png",
        "final_width": 1050,
        "final_height": 613,
        "palette": ["#0A4777", "#F1F8F8", "#FFFFFF"],
        "logo_variant": "light",
        "background": "dark",
    }
    print(validate_generated_image(sample))
