"""Draw fitted text onto a background. Text is flat: no shadow, outline, or glow."""

from __future__ import annotations

from PIL import Image, ImageDraw

from .fonts import TRACKING_EM, load_font
from .model import SlidePlan


def render_slide(background: Image.Image, plan: SlidePlan) -> Image.Image:
    base = background.convert("RGBA")
    layer = render_text_layer(plan, base.size)
    return Image.alpha_composite(base, layer).convert("RGB")


def render_text_layer(plan: SlidePlan, size: tuple[int, int]) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if plan.rule is not None:
        rule = plan.rule
        draw.rectangle([rule.x, rule.y, rule.right, rule.bottom], fill=(*plan.style.rule, 255))
    for line in plan.lines:
        role_font = load_font(line.weight, line.font_px)
        ascent, descent = role_font.getmetrics()
        pad = max(0, (line.height - (ascent + descent)) // 2)
        baseline = line.y + pad + ascent
        cursor = float(line.x)
        runs = line.runs or [(line.text, "text")]
        pieces = [(ch, kind, font) for text, kind in runs for ch in text for font in (_run_font(line, kind),)]
        gap = line.font_px * TRACKING_EM
        for index, (char, kind, font) in enumerate(pieces):
            fill = (*_run_color(plan, kind), 255)
            draw.text((cursor, baseline), char, font=font, fill=fill, anchor="ls")
            cursor += float(font.getlength(char))
            if index < len(pieces) - 1:
                cursor += gap
    return layer


def _run_font(line, kind: str):
    if kind == "emphasis":
        return load_font("brush", line.font_px)
    return load_font(line.weight, line.font_px)


def _run_color(plan: SlidePlan, kind: str) -> tuple[int, int, int]:
    if kind == "bullet":
        return plan.style.bullet
    if kind == "emphasis":
        return plan.style.emphasis
    return plan.style.color

