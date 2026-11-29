"""Fit one title size and one body size for the whole deck, then place each line."""

from __future__ import annotations

from PIL import ImageFont

from .fonts import load_font
from .model import DeckSpec, InkLine, Rect, SlidePlan, SlideSpec, TextStyle
from .region import choose_text_style, safe_margins, sample_colors

_WRAP_RATIO = 0.92


def layout_deck(spec: DeckSpec, backgrounds, regions: list[Rect]) -> list[SlidePlan]:
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    styles = [choose_text_style(sample_colors(backgrounds[index], regions[index])) for index in range(len(spec.slides))]
    boxes = [_fit_box(regions[index], styles[index], margin_x, margin_y, spec.width, spec.height) for index in range(len(spec.slides))]
    aligns = [_alignment(regions[index], spec.width, spec.height) for index in range(len(spec.slides))]
    title_px = _title_size(spec, boxes)
    body_px = _body_size(spec, boxes, title_px)
    plans: list[SlidePlan] = []
    for index, slide in enumerate(spec.slides):
        plans.append(
            _place(
                index,
                slide,
                regions[index],
                boxes[index],
                aligns[index],
                styles[index],
                title_px,
                body_px,
            )
        )
    return plans


def _fit_box(region: Rect, style: TextStyle, margin_x: int, margin_y: int, width: int, height: int) -> Rect:
    pad = 12 if style.shadow == "outline" else 8 if style.shadow == "subtle" else 4
    x = max(region.x + pad, margin_x)
    y = max(region.y + pad, margin_y)
    right = min(region.right - pad, width - margin_x)
    bottom = min(region.bottom - pad, height - margin_y)
    return Rect(x, y, max(40, right - x), max(40, bottom - y))


def _alignment(region: Rect, width: int, height: int) -> tuple[str, str]:
    center_x = region.x + region.w / 2
    center_y = region.y + region.h / 2
    if center_x < width * 0.40:
        align = "left"
    elif center_x > width * 0.60:
        align = "right"
    else:
        align = "center"
    if center_y < height * 0.40:
        valign = "top"
    elif center_y > height * 0.62:
        valign = "bottom"
    else:
        valign = "center"
    return align, valign


def _title_size(spec: DeckSpec, boxes: list[Rect]) -> int:
    if not any(slide.has_title for slide in spec.slides):
        return 0
    cap = min(180, max(48, int(spec.height * 0.12)))
    floor = 22

    def ok(size: int) -> bool:
        font = load_font("bold", size)
        for slide, box in zip(spec.slides, boxes):
            if not slide.has_title:
                continue
            lines = _wrap(slide.title, font, box.w * _WRAP_RATIO)
            if len(lines) > 4:
                return False
            used = _stack_height(font, size, len(lines))
            limit = box.h if not slide.has_body else box.h * 0.42
            if used > limit:
                return False
        return True

    return _largest(floor, cap, ok)


def _body_size(spec: DeckSpec, boxes: list[Rect], title_px: int) -> int:
    if not any(slide.has_body for slide in spec.slides):
        return 0
    cap = min(84, max(28, int(spec.height * 0.055)))
    cap = min(cap, title_px - 4) if title_px else cap
    floor = 16
    cap = max(cap, floor)

    def ok(size: int) -> bool:
        body_font = load_font("regular", size)
        title_font = load_font("bold", title_px) if title_px else None
        for slide, box in zip(spec.slides, boxes):
            if not slide.has_body:
                continue
            used = 0
            if slide.has_title and title_font is not None:
                title_lines = _wrap(slide.title, title_font, box.w * _WRAP_RATIO)
                used += _stack_height(title_font, title_px, len(title_lines))
                used += int(title_px * 0.42)
            body_count = 0
            for text, bullet in slide.body_lines():
                body_count += len(_wrap_item(text, body_font, box.w * _WRAP_RATIO, bullet))
            used += _stack_height(body_font, size, body_count)
            if used > box.h:
                return False
        return True

    return _largest(floor, cap, ok)


def _place(index: int, slide: SlideSpec, region: Rect, box: Rect, align: tuple[str, str], style: TextStyle, title_px: int, body_px: int) -> SlidePlan:
    horizontal, vertical = align
    rows: list[tuple[str, str, int, ImageFont.FreeTypeFont]] = []
    if slide.has_title and title_px:
        font = load_font("bold", title_px)
        for line in _wrap(slide.title, font, box.w * _WRAP_RATIO):
            rows.append((line, "title", title_px, font))
    if slide.has_body and body_px:
        font = load_font("regular", body_px)
        for text, bullet in slide.body_lines():
            for line in _wrap_item(text, font, box.w * _WRAP_RATIO, bullet):
                rows.append((line, "body", body_px, font))

    gap = int(title_px * 0.42) if any(role == "title" for _, role, _, _ in rows) and any(role == "body" for _, role, _, _ in rows) else 0
    heights = [_em_height(font) for *_, font in rows]
    spacers = _spacers(rows, title_px, body_px, gap)
    total = sum(heights) + sum(spacers)
    if vertical == "top":
        y = box.y
    elif vertical == "bottom":
        y = box.y + box.h - total
    else:
        y = box.y + (box.h - total) // 2

    body_advances = [font.getlength(text) for text, role, _size, font in rows if role == "body"]
    # A centred calm region still gets a centred title. Bullets share one left edge
    # inside a column that is itself centred, so the markers line up.
    body_column_x = None
    if horizontal == "center" and body_advances:
        body_column_x = int(box.x + (box.w - max(body_advances)) / 2)
    lines: list[InkLine] = []
    for line_index, ((text, role, size, font), height) in enumerate(zip(rows, heights)):
        advance = font.getlength(text)
        if role == "body" and body_column_x is not None:
            x = body_column_x
        elif horizontal == "left":
            x = box.x
        elif horizontal == "right":
            x = int(box.right - advance)
        else:
            x = int(box.x + (box.w - advance) / 2)
        lines.append(InkLine(text=text, x=x, y=int(y), width=math_ceil(advance), height=height, role=role, font_px=size))
        y += height
        if line_index < len(spacers):
            y += spacers[line_index]
    return SlidePlan(
        index=index,
        region=region,
        box=box,
        align=horizontal,
        valign=vertical,
        style=style,
        title_px=title_px,
        body_px=body_px,
        lines=lines,
    )


def _wrap_item(text: str, font: ImageFont.FreeTypeFont, max_width: float, bullet: bool) -> list[str]:
    prefix = "•  " if bullet else ""
    if not prefix:
        return _wrap(text, font, max_width)
    prefix_width = font.getlength(prefix)
    lines = _wrap(text, font, max(max_width - prefix_width, max_width * 0.5))
    if not lines:
        return []
    return [prefix + lines[0], *lines[1:]]


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for word in words:
        pieces = _break_word(word, font, max_width)
        for piece in pieces:
            trial = piece if not current else current + " " + piece
            if font.getlength(trial) <= max_width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = piece
    if current:
        lines.append(current)
    return lines


def _break_word(word: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    if font.getlength(word) <= max_width:
        return [word]
    parts: list[str] = []
    buffer = ""
    for char in word:
        trial = buffer + char
        if buffer and font.getlength(trial) > max_width:
            parts.append(buffer)
            buffer = char
        else:
            buffer = trial
    if buffer:
        parts.append(buffer)
    return parts


def _spacers(rows, title_px: int, body_px: int, gap: int) -> list[int]:
    """Extra pixels after each line except the last. Same-role lines use leading; the title/body join uses the role gap."""
    spacers: list[int] = []
    for index in range(len(rows) - 1):
        role = rows[index][1]
        nxt = rows[index + 1][1]
        if role != nxt:
            spacers.append(gap)
        else:
            size = title_px if role == "title" else body_px
            spacers.append(max(1, int(size * 0.12)))
    return spacers


def _em_height(font: ImageFont.FreeTypeFont) -> int:
    ascent, descent = font.getmetrics()
    return ascent + descent


def _stack_height(font: ImageFont.FreeTypeFont, size: int, count: int) -> int:
    if count <= 0:
        return 0
    line = _em_height(font)
    leading = max(1, int(size * 0.12))
    return count * line + (count - 1) * leading


def _largest(floor: int, cap: int, ok) -> int:
    if cap < floor:
        cap = floor
    best = floor
    low, high = floor, cap
    while low <= high:
        mid = (low + high) // 2
        if ok(mid):
            best = mid
            low = mid + 1
        else:
            high = mid - 1
    return best


def text_blocks(plan: SlidePlan) -> list[tuple[str, Rect, str]]:
    """One box per role: (role, rect, horizontal align).

    Lines that share a left edge become a left-aligned column of that width.
    Lines that do not (a centred title) keep the full fit box and its align.
    """
    blocks: list[tuple[str, Rect, str]] = []
    for role in ("title", "body"):
        grouped = plan.lines_for(role)
        if not grouped:
            continue
        top = min(line.y for line in grouped)
        height = max(line.bottom for line in grouped) - top
        if all(line.x == grouped[0].x for line in grouped):
            width = max(line.width for line in grouped) + 8
            blocks.append((role, Rect(grouped[0].x, top, width, height), "left"))
        else:
            blocks.append((role, Rect(plan.box.x, top, plan.box.w, height), plan.align))
    return blocks


def math_ceil(value: float) -> int:
    return int(value + 0.999) if value > 0 else 0
