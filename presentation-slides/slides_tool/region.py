"""Find the calmest part of a background and a text colour that reads on it."""

from __future__ import annotations

import math

from PIL import Image

from .model import Rect, TextStyle
from .palette import DEFAULT_PALETTE, Palette, accents_for, text_rank

# WCAG contrast. Strong text needs no help; marginal text gets a shadow; weaker text gets an outline.
STRONG_CONTRAST = 7.0
MIN_CONTRAST = 4.5


def safe_margins(width: int, height: int) -> tuple[int, int]:
    return (max(64, round(width * 0.06)), max(48, round(height * 0.06)))


def find_region(image: Image.Image, margin_x: int, margin_y: int) -> Rect:
    """Return the largest low-detail rectangle inside the safe area.

    Detail is a local luminance-difference map, so a flat field beats a busy one.
    """
    width, height = image.size
    grid_w = 36
    grid_h = max(18, round(grid_w * height / width))
    small = image.resize((grid_w, grid_h), Image.Resampling.BOX).convert("RGB")
    pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
    luminance = [0.2126 * pixel[0] + 0.7152 * pixel[1] + 0.0722 * pixel[2] for pixel in pixels]
    detail = [0.0] * len(luminance)
    for y in range(grid_h):
        for x in range(grid_w):
            index = y * grid_w + x
            total = 0.0
            count = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < grid_w and 0 <= yy < grid_h:
                        total += abs(luminance[yy * grid_w + xx] - luminance[index])
                        count += 1
            # Treat a near-uniform cell as flat. Antialiasing leaves sub-unit noise
            # that would otherwise make a tiny quiet box beat the large calm field.
            measured = total / count
            detail[index] = 0.0 if measured < 1.5 else measured

    integral = _integral(detail, grid_w, grid_h)
    x_start = min(grid_w - 2, max(0, math.ceil(margin_x / width * grid_w)))
    y_start = min(grid_h - 2, max(0, math.ceil(margin_y / height * grid_h)))
    x_end = max(x_start + 2, math.floor((width - margin_x) / width * grid_w))
    y_end = max(y_start + 2, math.floor((height - margin_y) / height * grid_h))
    min_w = max(3, int((x_end - x_start) * 0.46))
    min_h = max(3, int((y_end - y_start) * 0.42))

    best: tuple[tuple[float, int, float], int, int, int, int] | None = None
    for y0 in range(y_start, y_end):
        for x0 in range(x_start, x_end):
            for y1 in range(y0 + min_h, y_end + 1):
                for x1 in range(x0 + min_w, x_end + 1):
                    area = (x1 - x0) * (y1 - y0)
                    score = round(_rect_sum(integral, grid_w, x0, y0, x1, y1) / area, 2)
                    cx = (x0 + x1) / 2 - grid_w / 2
                    cy = (y0 + y1) / 2 - grid_h / 2
                    key = (score, -area, cx * cx + cy * cy)
                    if best is None or key < best[0]:
                        best = (key, x0, y0, x1, y1)
    assert best is not None
    _, x0, y0, x1, y1 = best
    left = max(margin_x, round(x0 / grid_w * width))
    top = max(margin_y, round(y0 / grid_h * height))
    right = min(width - margin_x, round(x1 / grid_w * width))
    bottom = min(height - margin_y, round(y1 / grid_h * height))
    return Rect(left, top, max(1, right - left), max(1, bottom - top))


def sample_colors(image: Image.Image, region: Rect) -> list[tuple[int, int, int]]:
    crop = image.crop((region.x, region.y, region.right, region.bottom)).convert("RGB")
    width, height = crop.size
    inset_x = max(0, int(width * 0.08))
    inset_y = max(0, int(height * 0.08))
    samples: list[tuple[int, int, int]] = []
    for gy in range(5):
        for gx in range(5):
            x = inset_x + (width - 2 * inset_x - 1) * gx // 4
            y = inset_y + (height - 2 * inset_y - 1) * gy // 4
            samples.append(crop.getpixel((x, y)))
    return samples


def choose_text_style(samples: list[tuple[int, int, int]], palette: Palette | None = None) -> TextStyle:
    """Pick the palette colour with the strongest contrast on this region.

    White and dark grey win ties, so body text stays one of those two unless
    another palette colour is genuinely easier to read.
    """
    book = palette or DEFAULT_PALETTE
    if not samples:
        samples = [(255, 255, 255)]
    mean = tuple(round(sum(sample[channel] for sample in samples) / len(samples)) for channel in range(3))
    ranked = []
    for name, color in book.as_dict().items():
        ranked.append((_worst_contrast(color, samples), -text_rank(name), name, color))
    ratio, _tie, _name, color = max(ranked)
    if ratio >= STRONG_CONTRAST:
        shadow = "none"
    elif ratio >= MIN_CONTRAST:
        shadow = "subtle"
    else:
        shadow = "outline"
    bullet, rule, emphasis, support = accents_for(book, color)
    return TextStyle(
        color=color,
        contrast=ratio,
        shadow=shadow,
        region_color=mean,
        bullet=bullet,
        rule=rule,
        emphasis=emphasis,
        support=support,
    )


def contrast_ratio(first: tuple[int, int, int], second: tuple[int, int, int]) -> float:
    lighter, darker = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _worst_contrast(color: tuple[int, int, int], samples: list[tuple[int, int, int]]) -> float:
    return min(contrast_ratio(color, sample) for sample in samples)


def _relative_luminance(color: tuple[int, int, int]) -> float:
    def channel(value: int) -> float:
        scaled = value / 255
        if scaled <= 0.04045:
            return scaled / 12.92
        return ((scaled + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(color[0]), channel(color[1]), channel(color[2]))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _integral(values: list[float], grid_w: int, grid_h: int) -> list[float]:
    table = [0.0] * ((grid_w + 1) * (grid_h + 1))
    stride = grid_w + 1
    for y in range(1, grid_h + 1):
        row = 0.0
        for x in range(1, grid_w + 1):
            row += values[(y - 1) * grid_w + (x - 1)]
            table[y * stride + x] = row + table[(y - 1) * stride + x]
    return table


def _rect_sum(table: list[float], grid_w: int, x0: int, y0: int, x1: int, y1: int) -> float:
    stride = grid_w + 1

    def at(x: int, y: int) -> float:
        return table[y * stride + x]

    return at(x1, y1) - at(x0, y1) - at(x1, y0) + at(x0, y0)
