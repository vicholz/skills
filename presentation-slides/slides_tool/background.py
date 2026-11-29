"""Procedural seasonal backgrounds and cover-fit of a supplied image.

Decorations stay in the outer band. A hard stamp then paints the centre a
single colour so text has a uniform field and the picture contains no words.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

from .palette import DEFAULT_PALETTE, Palette
from .season import Theme


def load_cover(path: str, width: int, height: int) -> Image.Image:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Background image not found: {file_path}")
    with Image.open(file_path) as source:
        image = source.convert("RGB")
    scale = max(width / image.width, height / image.height)
    resized = image.resize((max(width, round(image.width * scale)), max(height, round(image.height * scale))), Image.Resampling.LANCZOS)
    left = max(0, (resized.width - width) // 2)
    top = max(0, (resized.height - height) // 2)
    return resized.crop((left, top, left + width, top + height))


def seasonal_background(width: int, height: int, theme: Theme, seed: int, palette: Palette | None = None) -> Image.Image:
    book = palette or DEFAULT_PALETTE
    rng = random.Random(seed)
    edge = book.rgb(theme.edge)
    center = book.rgb(theme.center)
    colors = [book.rgb(name) for name in theme.decorations]
    image = Image.new("RGB", (width, height), edge)
    draw = ImageDraw.Draw(image)
    _draw_motifs(draw, width, height, theme.motif, colors, edge, book.red, book.yellow, rng)
    _stamp_center(image, center)
    return image


def _stamp_center(image: Image.Image, color: tuple[int, int, int]) -> None:
    width, height = image.size
    inset_x = int(width * 0.145)
    inset_y = int(height * 0.125)
    radius = max(8, int(min(width, height) * 0.035))
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [inset_x, inset_y, width - 1 - inset_x, height - 1 - inset_y],
        radius=radius,
        fill=255,
    )
    # Drop the antialiased fringe so the centre is one colour and every pixel stays in the palette.
    mask = mask.point(lambda value: 255 if value >= 128 else 0)
    solid = Image.new("RGB", (width, height), color)
    image.paste(solid, mask=mask)


def _draw_motifs(draw: ImageDraw.ImageDraw, width: int, height: int, motif: str, colors: list[tuple[int, int, int]], edge, berry, core, rng: random.Random) -> None:
    band = int(min(width, height) * 0.18)
    count = max(36, (width * height) // 28000)
    for _ in range(count):
        x, y = _edge_point(rng, width, height, band)
        size = rng.randint(max(10, band // 6), max(12, int(band * 0.72)))
        _motif(draw, motif, x, y, size, rng.choice(colors), edge, berry, core, rng)
    for cx, cy in ((band // 2, band // 2), (width - band // 2, band // 2), (band // 2, height - band // 2), (width - band // 2, height - band // 2)):
        _motif(draw, motif, cx, cy, int(band * 0.85), colors[0], edge, berry, core, rng)


def _edge_point(rng: random.Random, width: int, height: int, band: int) -> tuple[int, int]:
    side = rng.choice(("left", "right", "top", "bottom"))
    if side == "left":
        return rng.randint(0, band), rng.randint(0, height)
    if side == "right":
        return rng.randint(width - band, width), rng.randint(0, height)
    if side == "top":
        return rng.randint(0, width), rng.randint(0, band)
    return rng.randint(0, width), rng.randint(height - band, height)


def _motif(draw, motif: str, x: int, y: int, size: int, color, hole, berry, core, rng: random.Random) -> None:
    if motif == "snow":
        _snowflake(draw, x, y, size, color)
    elif motif == "sun":
        _burst(draw, x, y, size, color)
    elif motif == "hearts":
        _heart(draw, x, y, size, color)
    elif motif == "moon":
        _moon(draw, x, y, size, color, hole)
    elif motif == "shamrock":
        _shamrock(draw, x, y, size, color)
    elif motif == "spark":
        _spark(draw, x, y, size, color)
    elif motif == "harvest":
        _harvest(draw, x, y, size, color, rng)
    elif motif == "holly":
        _holly(draw, x, y, size, color, berry, rng)
    else:
        _blossom(draw, x, y, size, color, core, rng)


def _snowflake(draw, x: int, y: int, size: int, color) -> None:
    width = max(2, size // 10)
    for step in range(6):
        angle = math.radians(step * 60)
        draw.line([(x, y), (x + size * math.cos(angle), y + size * math.sin(angle))], fill=color, width=width)
    dot = max(3, size // 6)
    draw.ellipse([x - dot, y - dot, x + dot, y + dot], fill=color)


def _burst(draw, x: int, y: int, size: int, color) -> None:
    for step in range(12):
        angle = math.radians(step * 30)
        tip = (x + size * math.cos(angle), y + size * math.sin(angle))
        left = (x + size * 0.28 * math.cos(angle - 0.22), y + size * 0.28 * math.sin(angle - 0.22))
        right = (x + size * 0.28 * math.cos(angle + 0.22), y + size * 0.28 * math.sin(angle + 0.22))
        draw.polygon([tip, left, (x, y), right], fill=color)
    core = size // 3
    draw.ellipse([x - core, y - core, x + core, y + core], fill=color)


def _heart(draw, x: int, y: int, size: int, color) -> None:
    radius = size // 2
    draw.ellipse([x - size, y - radius, x, y + radius], fill=color)
    draw.ellipse([x, y - radius, x + size, y + radius], fill=color)
    draw.polygon([(x - size + 2, y + 2), (x + size - 2, y + 2), (x, y + int(size * 1.25))], fill=color)


def _moon(draw, x: int, y: int, size: int, color, hole) -> None:
    draw.ellipse([x - size, y - size, x + size, y + size], fill=color)
    shift = int(size * 0.55)
    draw.ellipse([x - size + shift, y - size, x + size + shift, y + size], fill=hole)


def _shamrock(draw, x: int, y: int, size: int, color) -> None:
    radius = max(4, size // 3)
    for dx, dy in ((-radius, 0), (radius, 0), (0, -radius)):
        draw.ellipse([x + dx - radius, y + dy - radius, x + dx + radius, y + dy + radius], fill=color)
    draw.line([(x, y), (x, y + size)], fill=color, width=max(2, size // 10))


def _spark(draw, x: int, y: int, size: int, color) -> None:
    draw.polygon([(x, y - size), (x + size // 2, y), (x, y + size), (x - size // 2, y)], fill=color)
    arm = max(2, size // 12)
    draw.line([(x - size, y), (x + size, y)], fill=color, width=arm)
    draw.line([(x, y - size), (x, y + size)], fill=color, width=arm)


def _harvest(draw, x: int, y: int, size: int, color, rng: random.Random) -> None:
    angle = rng.uniform(-0.8, 0.8)
    x2 = x + size * 1.6 * math.cos(angle)
    y2 = y + size * 1.6 * math.sin(angle)
    draw.line([(x, y), (x2, y2)], fill=color, width=max(2, size // 12))
    for step in range(4):
        t = (step + 1) / 5
        cx = x + (x2 - x) * t
        cy = y + (y2 - y) * t
        grain = max(4, size // 5)
        draw.ellipse([cx - grain, cy - grain // 2, cx + grain, cy + grain // 2], fill=color)


def _holly(draw, x: int, y: int, size: int, color, berry, rng: random.Random) -> None:
    _leaf(draw, x - size // 3, y, size, color, rng)
    _leaf(draw, x + size // 3, y, size, color, rng)
    radius = max(4, size // 5)
    draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=berry)


def _blossom(draw, x: int, y: int, size: int, color, core, rng: random.Random) -> None:
    petals = 5
    radius = max(4, size // 3)
    for step in range(petals):
        angle = math.radians(step * (360 / petals) + rng.randint(-6, 6))
        cx = x + math.cos(angle) * radius
        cy = y + math.sin(angle) * radius
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color)
    dot = max(3, radius // 2)
    draw.ellipse([x - dot, y - dot, x + dot, y + dot], fill=core)


def _leaf(draw, x: int, y: int, size: int, color, rng: random.Random) -> None:
    angle = rng.random() * math.tau
    points = []
    for step in range(4):
        arm = size if step % 2 == 0 else size * 0.42
        theta = angle + step * math.pi / 2
        points.append((x + math.cos(theta) * arm, y + math.sin(theta) * arm))
    draw.polygon(points, fill=color)

