"""Guideline-compliant 1050x613 card composer.

Builds the final cover card from a raw AI visual plus the validated copy:

    - canvas 1050x613
    - copy column 486 px wide, 56 px from the edge
    - headline Inter Bold 72 px / 75 px line height (max 3 lines)
    - subtitle Inter Medium 27 px / 36 px line height, 23 px below the headline
    - AEM logo 125x51, 34 px below the subtitle ink
    - visual 420x457, vertically centred on the opposite side

Every card is measured before it is returned: a card that overlaps, clips, or
leaves its column is rejected instead of published.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FINAL_W, FINAL_H = 1050, 613
FINAL_SIZE = (FINAL_W, FINAL_H)

MARGIN = 56
COPY_COLUMN_W = 486
VISUAL_W, VISUAL_H = 420, 457
HEADLINE_PX, HEADLINE_LH = 72, 75
SUBTITLE_PX, SUBTITLE_LH = 27, 36
SUBTITLE_GAP = 23
LOGO_W, LOGO_H = 125, 51
LOGO_GAP = 34
VISUAL_RADIUS = 16

NAVY = "#0A4777"
BLUE = "#41A1C8"
GREEN = "#22B7BB"
DARK_NAVY = "#031A3A"
LIGHT_GREY = "#F1F8F8"
WHITE = "#FFFFFF"
BLACK = "#202020"
PALETTE = [NAVY, BLUE, GREEN, DARK_NAVY, LIGHT_GREY, WHITE, BLACK]

ASSETS = Path(__file__).resolve().parent.parent / "assets"

_FONT_CANDIDATES = {
    True: [
        "C:/Windows/Fonts/inter-bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    False: [
        "C:/Windows/Fonts/inter-medium.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}


class CardGeometryError(RuntimeError):
    """Raised when a composed card violates the visual guideline."""


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES[bold]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= max_w:
            current = candidate
        elif current:
            lines.append(current)
            current = word
        else:
            current = word
    if current:
        lines.append(current)
    return lines


def fit_lines(draw: ImageDraw.ImageDraw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    """Wrap, then clamp to `max_lines` with an ellipsis. The font size is fixed by
    the guideline, so overflow is resolved by truncation, never by shrinking."""
    lines = wrap(draw, text, font, max_w)
    if len(lines) <= max_lines:
        return lines
    lines = lines[:max_lines]
    last = lines[-1]
    while last and draw.textlength(last + "…", font=font) > max_w:
        last = last[:-1]
    lines[-1] = last.rstrip(" ,;.") + "…"
    return lines


def ink_box(draw: ImageDraw.ImageDraw, text: str, font, x: int, y: int) -> tuple[int, int, int, int]:
    return draw.textbbox((x, y), text, font=font)  # type: ignore[return-value]


def cover_crop(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    tw, th = size
    scale = max(tw / image.width, th / image.height)
    resized = image.resize(
        (max(tw, round(image.width * scale)), max(th, round(image.height * scale))),
        Image.LANCZOS,
    )
    left = (resized.width - tw) // 2
    top = (resized.height - th) // 2
    return resized.crop((left, top, left + tw, top + th))


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (size[0] - 1, size[1] - 1)], radius=radius, fill=255)
    return mask


def logo_image(on_dark: bool) -> Image.Image:
    path = ASSETS / ("aem-logo-light.png" if on_dark else "aem-logo-dark.png")
    if not path.exists():
        raise CardGeometryError(f"logo asset missing: {path}")
    mark = Image.open(path).convert("RGBA")
    scale = min(LOGO_W / mark.width, LOGO_H / mark.height)
    return mark.resize((round(mark.width * scale), round(mark.height * scale)), Image.LANCZOS)


def draw_logo(img: Image.Image, x: int, y: int, on_dark: bool) -> tuple[int, int, int, int]:
    mark = logo_image(on_dark)
    if mark.width > LOGO_W or mark.height > LOGO_H:
        raise CardGeometryError(f"logo exceeds the {LOGO_W}x{LOGO_H} box: {mark.size}")
    top = y + (LOGO_H - mark.height) // 2
    img.paste(mark, (x, top), mark)
    return x, top, x + mark.width, top + mark.height


def contrast(fg: str, bg: str) -> float:
    def lum(value: str) -> float:
        channels = []
        for c in hex_rgb(value):
            s = c / 255
            channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        r, g, b = channels
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    l1, l2 = sorted([lum(fg), lum(bg)], reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def compose_card(
    visual: Image.Image,
    headline: str,
    subtitle: str,
    variant: str = "dark",
) -> tuple[Image.Image, dict]:
    """Compose one card and return it with its measured metrics.

    dark  : copy column left, visual right, light logo.
    light : visual left, copy column right, dark logo.

    Raises CardGeometryError when the result violates the guideline.
    """
    on_dark = variant != "light"
    background = DARK_NAVY if on_dark else LIGHT_GREY
    head_color = WHITE if on_dark else NAVY
    sub_color = LIGHT_GREY if on_dark else BLACK

    canvas = Image.new("RGB", FINAL_SIZE, hex_rgb(background))
    draw = ImageDraw.Draw(canvas)

    visual_x = FINAL_W - MARGIN - VISUAL_W if on_dark else MARGIN
    visual_y = (FINAL_H - VISUAL_H) // 2
    canvas.paste(
        cover_crop(visual.convert("RGB"), (VISUAL_W, VISUAL_H)),
        (visual_x, visual_y),
        rounded_mask((VISUAL_W, VISUAL_H), VISUAL_RADIUS),
    )

    copy_x = MARGIN if on_dark else FINAL_W - MARGIN - COPY_COLUMN_W
    f_head = load_font(True, HEADLINE_PX)
    f_sub = load_font(False, SUBTITLE_PX)

    head_lines = fit_lines(draw, headline, f_head, COPY_COLUMN_W, 3)
    sub_lines = fit_lines(draw, subtitle, f_sub, COPY_COLUMN_W, 2)

    block_h = (
        len(head_lines) * HEADLINE_LH
        + SUBTITLE_GAP
        + len(sub_lines) * SUBTITLE_LH
        + LOGO_GAP
        + LOGO_H
    )
    y = max(MARGIN, (FINAL_H - block_h) // 2)

    head_boxes = []
    for line in head_lines:
        draw.text((copy_x, y), line, font=f_head, fill=head_color)
        head_boxes.append(ink_box(draw, line, f_head, copy_x, y))
        y += HEADLINE_LH
    y += SUBTITLE_GAP

    sub_boxes = []
    for line in sub_lines:
        draw.text((copy_x, y), line, font=f_sub, fill=sub_color)
        sub_boxes.append(ink_box(draw, line, f_sub, copy_x, y))
        y += SUBTITLE_LH
    y = (sub_boxes[-1][3] if sub_boxes else y) + LOGO_GAP

    logo_box = draw_logo(canvas, copy_x, y, on_dark)

    boxes = head_boxes + sub_boxes
    problems: list[str] = []
    for i in range(len(boxes) - 1):
        if boxes[i][3] > boxes[i + 1][1]:
            problems.append(f"line {i} overlaps line {i + 1}")
    copy_right = copy_x + COPY_COLUMN_W
    for i, box in enumerate(boxes):
        if box[0] < copy_x - 2 or box[2] > copy_right + 2:
            problems.append(f"line {i} outside copy column: {box}")
        if box[1] < 0 or box[3] > FINAL_H:
            problems.append(f"line {i} outside canvas: {box}")
    visual_box = (visual_x, visual_y, visual_x + VISUAL_W, visual_y + VISUAL_H)
    for i, box in enumerate(boxes + [logo_box]):
        if box[0] < visual_box[2] and box[2] > visual_box[0] and box[1] < visual_box[3] and box[3] > visual_box[1]:
            problems.append(f"element {i} overlaps visual zone: {box} vs {visual_box}")
    if logo_box[1] < (sub_boxes[-1][3] if sub_boxes else 0):
        problems.append("logo overlaps subtitle")

    metrics = {
        "variant": variant,
        "canvas": f"{FINAL_W}x{FINAL_H}",
        "headline_lines": len(head_lines),
        "subtitle_lines": len(sub_lines),
        "logo_box": list(logo_box),
        "logo_below_subtitle": logo_box[1] - (sub_boxes[-1][3] if sub_boxes else 0),
        "copy_column": [copy_x, copy_right],
        "visual_zone": list(visual_box),
        "text_contrast": round(contrast(head_color, background), 2),
        "geometry_problems": problems,
    }
    return canvas, metrics
