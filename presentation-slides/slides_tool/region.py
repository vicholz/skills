"""Find the calmest part of a background and a text colour that reads on it."""

from __future__ import annotations

import math

from PIL import Image

from .model import Rect, TextStyle
from .palette import DEFAULT_PALETTE, Palette, accents_for, text_rank

# WCAG contrast. Text sits on the flat field with no shadow or outline.
STRONG_CONTRAST = 7.0
MIN_CONTRAST = 4.5


def safe_margins(width: int, height: int) -> tuple[int, int]:
    return (max(64, round(width * 0.06)), max(48, round(height * 0.06)))


# A cell is calm when its own pixels barely change. Neighbour cells are not
# consulted, so artwork in a corner does not paint the flat centre as busy.
_CELL = 24
_FLAT_RANGE = 18.0
# Crisp gap between the text and the first non-flat pixel of the artwork.
_VISUAL_MARGIN = 28


def find_region(image: Image.Image, margin_x: int, margin_y: int) -> Rect:
    """Return the largest calm rectangle, grown out to the artwork.

    Detail is the luminance range inside each cell. Among cells that are
    actually flat, the widest large rectangle wins. That box is then expanded
    in pixel space to the true edge of the flat field, leaving a small margin
    before the graphics and staying inside the safe slide margin.
    """
    rgb = image.convert("RGB")
    width, height = rgb.size
    pixels = rgb.load()
    grid_w = max(8, width // _CELL)
    grid_h = max(8, height // _CELL)
    detail = _cell_ranges(pixels, width, height, grid_w, grid_h)
    blocked = [0.0 if value <= _FLAT_RANGE else 1.0 for value in detail]
    integral = _integral(blocked, grid_w, grid_h)
    mean_table = _integral(detail, grid_w, grid_h)

    x_start = min(grid_w - 2, max(0, math.ceil(margin_x / width * grid_w)))
    y_start = min(grid_h - 2, max(0, math.ceil(margin_y / height * grid_h)))
    x_end = max(x_start + 2, math.floor((width - margin_x) / width * grid_w))
    y_end = max(y_start + 2, math.floor((height - margin_y) / height * grid_h))
    min_w = max(3, int((x_end - x_start) * 0.46))
    min_h = max(3, int((y_end - y_start) * 0.42))

    calm = _best_rect(integral, grid_w, grid_h, x_start, y_start, x_end, y_end, min_w, min_h, flat_only=True)
    if calm is None:
        calm = _best_rect(mean_table, grid_w, grid_h, x_start, y_start, x_end, y_end, min_w, min_h, flat_only=False)
    assert calm is not None
    x0, y0, x1, y1 = calm
    left = x0 * width // grid_w
    top = y0 * height // grid_h
    right = x1 * width // grid_w
    bottom = y1 * height // grid_h
    left, top, right, bottom = _expand_to_artwork(pixels, width, height, left, top, right, bottom, margin_x, margin_y)
    return Rect(left, top, max(1, right - left), max(1, bottom - top))


def _cell_ranges(pixels, width: int, height: int, grid_w: int, grid_h: int) -> list[float]:
    """Luminance max-minus-min inside each cell. Flat cells next to art stay flat."""
    ranges = [0.0] * (grid_w * grid_h)
    for gy in range(grid_h):
        y0 = gy * height // grid_h
        y1 = max(y0 + 1, (gy + 1) * height // grid_h)
        for gx in range(grid_w):
            x0 = gx * width // grid_w
            x1 = max(x0 + 1, (gx + 1) * width // grid_w)
            lo = 255.0
            hi = 0.0
            for step_y in range(5):
                y = y0 + (y1 - y0 - 1) * step_y // 4
                for step_x in range(5):
                    x = x0 + (x1 - x0 - 1) * step_x // 4
                    red, green, blue = pixels[x, y]
                    value = 0.2126 * red + 0.7152 * green + 0.0722 * blue
                    lo = min(lo, value)
                    hi = max(hi, value)
            ranges[gy * grid_w + gx] = hi - lo
    return ranges


def _best_rect(table, grid_w, grid_h, x_start, y_start, x_end, y_end, min_w, min_h, flat_only: bool):
    """Largest calm rectangle. Wider boxes win ties; then ones nearer the centre."""
    best = None
    best_key = None
    for y0 in range(y_start, y_end):
        for x0 in range(x_start, x_end):
            for y1 in range(y0 + min_h, y_end + 1):
                for x1 in range(x0 + min_w, x_end + 1):
                    area = (x1 - x0) * (y1 - y0)
                    total = _rect_sum(table, grid_w, x0, y0, x1, y1)
                    if flat_only and total > 0:
                        continue
                    score = 0.0 if flat_only else round(total / area, 2)
                    cx = (x0 + x1) / 2 - grid_w / 2
                    cy = (y0 + y1) / 2 - grid_h / 2
                    # Area first, then width, then proximity to centre.
                    key = (score, -area, -(x1 - x0), cx * cx + cy * cy)
                    if best_key is None or key < best_key:
                        best_key = key
                        best = (x0, y0, x1, y1)
    return best


def _expand_to_artwork(pixels, width, height, left, top, right, bottom, margin_x, margin_y):
    """Grow each edge to the flat field, then leave a crisp gap before the art."""

    def lum(x: int, y: int) -> float:
        red, green, blue = pixels[x, y]
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    reference = lum((left + right) // 2, (top + bottom) // 2)

    def strip_is_calm(x0: int, x1: int, y0: int, y1: int) -> bool:
        """True when the strip is uniform and the same colour as the centre."""
        lo = 255.0
        hi = 0.0
        total = 0.0
        count = 0
        step_x = max(1, (x1 - x0) // 40)
        step_y = max(1, (y1 - y0) // 12)
        y = y0
        while y < y1:
            x = x0
            while x < x1:
                value = lum(min(x, width - 1), min(y, height - 1))
                lo = min(lo, value)
                hi = max(hi, value)
                total += value
                count += 1
                x += step_x
            y += step_y
        if count == 0:
            return False
        return (hi - lo) <= _FLAT_RANGE and abs(total / count - reference) <= _FLAT_RANGE

    def grow(edge: str) -> bool:
        nonlocal left, top, right, bottom
        if edge == "left" and left > 0:
            if not strip_is_calm(left - 1, left, top, bottom):
                return False
            left -= 1
            return True
        if edge == "right" and right < width:
            if not strip_is_calm(right, right + 1, top, bottom):
                return False
            right += 1
            return True
        if edge == "top" and top > 0:
            if not strip_is_calm(left, right, top - 1, top):
                return False
            top -= 1
            return True
        if edge == "bottom" and bottom < height:
            if not strip_is_calm(left, right, bottom, bottom + 1):
                return False
            bottom += 1
            return True
        return False

    hit = {edge: False for edge in ("left", "right", "top", "bottom")}
    for edge in hit:
        while True:
            before = (left, top, right, bottom)
            if not grow(edge):
                if (left, top, right, bottom) == before and (
                    (edge == "left" and left > 0)
                    or (edge == "right" and right < width)
                    or (edge == "top" and top > 0)
                    or (edge == "bottom" and bottom < height)
                ):
                    hit[edge] = True
                break
    if hit["left"]:
        left += _VISUAL_MARGIN
    if hit["right"]:
        right -= _VISUAL_MARGIN
    if hit["top"]:
        top += _VISUAL_MARGIN
    if hit["bottom"]:
        bottom -= _VISUAL_MARGIN
    left = min(max(left, margin_x), width - margin_x - 1)
    right = max(min(right, width - margin_x), left + 1)
    top = min(max(top, margin_y), height - margin_y - 1)
    bottom = max(min(bottom, height - margin_y), top + 1)
    return left, top, right, bottom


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
    bullet, rule, emphasis, support = accents_for(book, color)
    return TextStyle(
        color=color,
        contrast=ratio,
        shadow="none",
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
