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
    fill = (*plan.style.color, 255)
    for line in plan.lines:
        font = load_font(_WEIGHT[line.role], line.font_px)
        ascent, _descent = font.getmetrics()
        origin = (line.x, line.y + ascent)
        _draw_support(draw, origin, line.text, font, plan)
        draw.text(origin, line.text, font=font, fill=fill, anchor="ls")
    return layer


def _draw_support(draw: ImageDraw.ImageDraw, origin: tuple[int, int], text: str, font, plan: SlidePlan) -> None:
    shadow = plan.style.shadow
    if shadow == "none":
        return
    light_text = plan.style.color[0] > 160
    if shadow == "subtle":
        tint = (0, 0, 0, 110) if light_text else (255, 255, 255, 100)
        draw.text((origin[0] + 2, origin[1] + 3), text, font=font, fill=tint, anchor="ls")
        return
    outline = (255, 255, 255, 220) if not light_text else (0, 0, 0, 220)
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if dx or dy:
                draw.text((origin[0] + dx, origin[1] + dy), text, font=font, fill=outline, anchor="ls")
