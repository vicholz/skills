"""Draw fitted text onto a background. Shadow or outline is added only when contrast is marginal."""

from __future__ import annotations

from PIL import Image, ImageDraw

from .fonts import load_font
from .model import SlidePlan

_WEIGHT = {"title": "bold", "body": "regular"}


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
        font = load_font(_WEIGHT[line.role], line.font_px)
        ascent, _descent = font.getmetrics()
        cursor = float(line.x)
        baseline = line.y + ascent
        for text, kind in line.runs or [(line.text, "text")]:
            fill = (*_run_color(plan, kind), 255)
            _draw_support(draw, (cursor, baseline), text, font, plan)
            draw.text((cursor, baseline), text, font=font, fill=fill, anchor="ls")
            cursor += font.getlength(text)
    return layer


def _run_color(plan: SlidePlan, kind: str) -> tuple[int, int, int]:
    if kind == "bullet":
        return plan.style.bullet
    if kind == "emphasis":
        return plan.style.emphasis
    return plan.style.color


def _draw_support(draw: ImageDraw.ImageDraw, origin: tuple[float, int], text: str, font, plan: SlidePlan) -> None:
    shadow = plan.style.shadow
    if shadow == "none":
        return
    support = (*plan.style.support, 150 if shadow == "subtle" else 220)
    if shadow == "subtle":
        draw.text((origin[0] + 2, origin[1] + 3), text, font=font, fill=support, anchor="ls")
        return
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if dx or dy:
                draw.text((origin[0] + dx, origin[1] + dy), text, font=font, fill=support, anchor="ls")
