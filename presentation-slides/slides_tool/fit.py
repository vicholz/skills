"""Fit one title size and one body size for the whole deck, then place each line."""

from __future__ import annotations

from PIL import ImageFont

from .fonts import TRACKING_EM, body_weight, line_box, load_font, title_weight, tracked_width
from .model import DeckSpec, InkLine, Rect, SlidePlan, SlideSpec, TextStyle
from .region import choose_text_style, safe_margins, sample_colors

_WRAP_RATIO = 0.92


def layout_deck(spec: DeckSpec, backgrounds, regions: list[Rect]) -> list[SlidePlan]:
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    styles = [choose_text_style(sample_colors(backgrounds[index], regions[index]), spec.palette) for index in range(len(spec.slides))]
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
        for slide, box in zip(spec.slides, boxes):
            if not slide.has_title:
                continue
            font = load_font(title_weight(slide.title_style), size)
            lines = _wrap(_plain(slide.title), font, box.w * _WRAP_RATIO)
            if lines is None or len(lines) > 4:
                return False
            used = _stack_height(font, size, len(lines))
            limit = box.h if not slide.has_body else box.h * 0.42
            if used > limit:
                return False
        return True

    size = _largest(floor, cap, ok)
    if ok(size):
        return size
    # A long single word must still fit. Keep shrinking past the usual floor
    # instead of breaking the word.
    for smaller in range(floor - 1, 7, -1):
        if ok(smaller):
            return smaller
    return size


def _body_size(spec: DeckSpec, boxes: list[Rect], title_px: int) -> int:
    if not any(slide.has_body for slide in spec.slides):
        return 0
    cap = min(84, max(28, int(spec.height * 0.055)))
    cap = min(cap, title_px - 4) if title_px else cap
    floor = 16
    cap = max(cap, floor)

    def ok(size: int) -> bool:
        body_font = load_font(body_weight(), size)
        for slide, box in zip(spec.slides, boxes):
            if not slide.has_body:
                continue
            used = 0
            if slide.has_title and title_px:
                title_font = load_font(title_weight(slide.title_style), title_px)
                title_lines = _wrap(_plain(slide.title), title_font, box.w * _WRAP_RATIO)
                if title_lines is None:
                    return False
                used += _stack_height(title_font, title_px, len(title_lines))
                used += int(title_px * 0.42)
            body_count = 0
            for text, bullet in slide.body_lines():
                wrapped = _wrap_item(text, body_font, box.w * _WRAP_RATIO, bullet)
                if wrapped is None:
                    return False
                body_count += len(wrapped)
            used += _stack_height(body_font, size, body_count)
            if used > box.h:
                return False
        return True

    biggest = _largest(floor, cap, ok)
    if not ok(biggest):
        for smaller in range(floor - 1, 7, -1):
            if ok(smaller):
                biggest = smaller
                break
    # If a modestly smaller shared size keeps a body line in one piece, use it.
    # Floor, not round: round(56 * 0.85) is 48, and a bulleted line can be
    # a few pixels over at 48 while 47 fits. The loop has to be allowed to
    # reach that size.
    modest = max(floor, int(biggest * 0.85))
    best = biggest
    best_wraps = _body_wraps(spec, boxes, biggest)
    for size in range(biggest - 1, modest - 1, -1):
        if not ok(size):
            continue
        wraps = _body_wraps(spec, boxes, size)
        if wraps < best_wraps:
            best = size
            best_wraps = wraps
            if wraps == 0:
                break
    # One more step when the bullet and its indent still poke a line over the
    # column at the cutoff.
    if best_wraps and best - 1 >= max(8, modest - 1) and ok(best - 1):
        wraps = _body_wraps(spec, boxes, best - 1)
        if wraps < best_wraps:
            best = best - 1
    return best


def _place(index: int, slide: SlideSpec, region: Rect, box: Rect, align: tuple[str, str], style: TextStyle, title_px: int, body_px: int) -> SlidePlan:
    horizontal, vertical = align
    rows: list[tuple[str, str, int, ImageFont.FreeTypeFont, list[tuple[str, str]]]] = []
    if slide.has_title and title_px:
        font = load_font(title_weight(slide.title_style), title_px)
        for line, runs in _wrap_item(slide.title, font, box.w * _WRAP_RATIO, bullet=False):
            rows.append((line, "title", title_px, font, runs))
    if slide.has_body and body_px:
        font = load_font(body_weight(), body_px)
        for text, bullet in slide.body_lines():
            for line, runs in _wrap_item(text, font, box.w * _WRAP_RATIO, bullet):
                rows.append((line, "body", body_px, font, runs))

    gap = int(title_px * 0.42) if any(role == "title" for _, role, _, _, _ in rows) and any(role == "body" for _, role, _, _, _ in rows) else 0
    heights = [line_box(size) for _text, _role, size, _font, _runs in rows]
    spacers = _spacers(rows, title_px, body_px, gap)
    total = sum(heights) + sum(spacers)
    if vertical == "top":
        y = box.y
    elif vertical == "bottom":
        y = box.y + box.h - total
    else:
        y = box.y + (box.h - total) // 2

    body_advances = [tracked_width(font, text) for text, role, _size, font, _runs in rows if role == "body"]
    # A centred calm region still gets a centred title. Bullets share one left edge
    # inside a column that is itself centred, so the markers line up.
    body_column_x = None
    if horizontal == "center" and body_advances:
        body_column_x = int(box.x + (box.w - max(body_advances)) / 2)
    lines: list[InkLine] = []
    for line_index, ((text, role, size, font, runs), height) in enumerate(zip(rows, heights)):
        advance = tracked_width(font, text)
        if role == "body" and body_column_x is not None:
            x = body_column_x
        elif horizontal == "left":
            x = box.x
        elif horizontal == "right":
            x = int(box.right - advance)
        else:
            x = int(box.x + (box.w - advance) / 2)
        weight = title_weight(slide.title_style) if role == "title" else body_weight()
        lines.append(
            InkLine(
                text=text,
                x=x,
                y=int(y),
                width=math_ceil(advance),
                height=height,
                role=role,
                font_px=size,
                weight=weight,
                runs=runs,
            )
        )
        y += height
        if line_index < len(spacers):
            y += spacers[line_index]
    rule = _title_rule(lines, box, horizontal, title_px)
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
        rule=rule,
    )


def _bullet_indent(font: ImageFont.FreeTypeFont) -> float:
    """Width of the marker, the gap after it, and the tracking step that joins them to the words."""
    prefix = "•  "
    return tracked_width(font, prefix) + int(getattr(font, "size", 0) or 0) * TRACKING_EM


def _wrap_item(text: str, font: ImageFont.FreeTypeFont, max_width: float, bullet: bool) -> list[tuple[str, list[tuple[str, str]]]]:
    prefix = "•  " if bullet else ""
    # Continuation lines use the same indent so they line up under the words,
    # not under the marker. The first line spends that width on the marker.
    indent = _bullet_indent(font) if prefix else 0.0
    usable = max_width if not prefix else max(max_width - indent, max_width * 0.5)
    marked = _wrap_marked(text, font, usable)
    if marked is None:
        return None
    if not marked:
        return []
    composed: list[tuple[str, list[tuple[str, str]]]] = []
    for index, (line, flags) in enumerate(marked):
        runs = _runs(line, flags, prefix if index == 0 else "")
        composed.append(("".join(part for part, _kind in runs), runs))
    return composed


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str] | None:
    """Wrap on spaces only. Return None when a single word is wider than the column."""
    words = text.split()
    if not words:
        return []
    if any(tracked_width(font, word) > max_width for word in words):
        return None
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if tracked_width(font, trial) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _body_wraps(spec: DeckSpec, boxes: list[Rect], size: int) -> int:
    """How many extra body lines wrapping adds, across the deck."""
    font = load_font(body_weight(), size)
    extra = 0
    for slide, box in zip(spec.slides, boxes):
        for text, bullet in slide.body_lines():
            limit = box.w * _WRAP_RATIO
            wrapped = _wrap_item(text, font, limit, bullet)
            if not wrapped:
                continue
            extra += max(0, len(wrapped) - 1)
            # A single line that still hangs past the column (the marker was
            # left out of the budget) is not "one piece".
            if len(wrapped) == 1 and tracked_width(font, wrapped[0][0]) > limit + 0.5:
                extra += 1
    return extra


def _title_rule(lines: list[InkLine], box: Rect, align: str, title_px: int) -> Rect | None:
    titles = [line for line in lines if line.role == "title"]
    if not titles or title_px <= 0:
        return None
    bottom = max(line.bottom for line in titles)
    rule_h = max(4, title_px // 16)
    rule_w = max(36, min(int(title_px * 2.6), int(box.w * 0.34)))
    if align == "right":
        anchor = max(line.x + line.width for line in titles)
        left = anchor - rule_w
    elif align == "left":
        left = min(line.x for line in titles)
    else:
        title_left = min(line.x for line in titles)
        title_right = max(line.x + line.width for line in titles)
        left = (title_left + title_right - rule_w) // 2
    bodies = [line for line in lines if line.role == "body"]
    if bodies:
        space = min(line.y for line in bodies) - bottom
        top = bottom + max(2, (space - rule_h) // 2) if space > rule_h else bottom + 2
    else:
        top = bottom + max(6, title_px // 10)
    left = max(box.x, min(left, box.right - rule_w))
    top = max(box.y, min(top, box.bottom - rule_h))
    return Rect(left, top, rule_w, rule_h)


def _plain(text: str) -> str:
    return _strip_emphasis(text)[0]


def _strip_emphasis(text: str) -> tuple[str, list[bool]]:
    """Turn *emphasised words* into plain text plus a per-character flag. Asterisks are not drawn."""
    plain: list[str] = []
    marks: list[bool] = []
    index = 0
    while index < len(text):
        if text[index] == "*":
            end = text.find("*", index + 1)
            if end > index + 1:
                chunk = text[index + 1 : end]
                plain.append(chunk)
                marks.extend([True] * len(chunk))
                index = end + 1
                continue
        plain.append(text[index])
        marks.append(False)
        index += 1
    return "".join(plain), marks


def _wrap_marked(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[tuple[str, list[bool]]] | None:
    plain, marks = _strip_emphasis(text)
    lines = _wrap(plain, font, max_width)
    if lines is None:
        return None
    cursor = 0
    marked: list[tuple[str, list[bool]]] = []
    for line in lines:
        found = plain.find(line, cursor)
        start = found if found >= 0 else cursor
        flags = marks[start : start + len(line)]
        if len(flags) < len(line):
            flags.extend([False] * (len(line) - len(flags)))
        marked.append((line, flags))
        cursor = start + len(line)
    return marked


def _runs(line: str, flags: list[bool], prefix: str) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    if prefix:
        runs.append((prefix, "bullet"))
    if not line:
        return runs
    start = 0
    for index in range(1, len(line) + 1):
        if index == len(line) or flags[index] != flags[start]:
            kind = "emphasis" if flags[start] else "text"
            runs.append((line[start:index], kind))
            start = index
    return runs


def _spacers(rows, title_px: int, body_px: int, gap: int) -> list[int]:
    """Extra pixels after each line except the last. Same-role lines use leading; the title/body join uses the role gap."""
    spacers: list[int] = []
    for index in range(len(rows) - 1):
        role = rows[index][1]
        nxt = rows[index + 1][1]
        if role != nxt:
            spacers.append(gap)
        else:
            spacers.append(0)
    return spacers


def _em_height(font: ImageFont.FreeTypeFont) -> int:
    ascent, descent = font.getmetrics()
    return ascent + descent


def _stack_height(_font: ImageFont.FreeTypeFont, size: int, count: int) -> int:
    if count <= 0:
        return 0
    return count * line_box(size)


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
