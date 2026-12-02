"""Compare a LibreOffice render of the PPTX with the PNG slide.

LibreOffice has to be on PATH (`soffice`) along with `pdftoppm`. The check
is skipped when either is missing. Montserrat and Caveat Brush must be
installed for the render to use the same faces as the PNG.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

from slides_tool.build import build
from slides_tool.platform import find_soffice
from slides_tool.spec import load_deck

pytest.importorskip("pptx")


def test_long_title_does_not_gain_a_wrap_in_libreoffice(tmp_path):
    soffice_path = find_soffice()
    pdftoppm = shutil.which("pdftoppm")
    if soffice_path is None or not pdftoppm:
        pytest.skip("soffice and pdftoppm are required to compare the PPTX with the PNG")
    soffice = str(soffice_path)

    background = tmp_path / "flat.png"
    Image.new("RGB", (1920, 1080), (255, 255, 255)).save(background)
    title = "Announcements for everyone gathered here this Christmas Eve"
    deck = tmp_path / "deck.json"
    deck.write_text(
        """
        {
          "title": "Long title",
          "date": "2026-12-25",
          "width": 1920,
          "height": 1080,
          "slides": [
            {
              "title": "%s",
              "points": ["One short line"],
              "background": "%s"
            }
          ]
        }
        """
        % (title, background.as_posix()),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build(load_deck(deck), out, {"png", "pptx"})
    png = Image.open(next((out / "slides").glob("*.png"))).convert("RGB")
    rendered = _render_pptx(next(out.glob("*.pptx")), tmp_path / "lo-title", soffice, pdftoppm)
    if rendered.size != png.size:
        rendered = rendered.resize(png.size, Image.Resampling.LANCZOS)
    png_bands = _ink_bands(png, (255, 255, 255))
    pptx_bands = _ink_bands(rendered, (255, 255, 255))
    assert len(png_bands) >= 2
    assert len(pptx_bands) == len(png_bands)


def test_pptx_render_lines_up_with_the_png(tmp_path):
    soffice_path = find_soffice()
    pdftoppm = shutil.which("pdftoppm")
    if soffice_path is None or not pdftoppm:
        pytest.skip("soffice and pdftoppm are required to compare the PPTX with the PNG")
    soffice = str(soffice_path)

    width, height = 1920, 1080
    background = tmp_path / "flat.png"
    Image.new("RGB", (width, height), (255, 255, 255)).save(background)
    deck = tmp_path / "deck.json"
    deck.write_text(
        """
        {
          "title": "Align",
          "date": "2026-11-29",
          "width": 1920,
          "height": 1080,
          "slides": [
            {
              "title": "Seasonal Notes",
              "points": ["No background was supplied", "The edges carry the season"],
              "background": "%s"
            }
          ]
        }
        """
        % background.as_posix(),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build(load_deck(deck), out, {"png", "pptx"})
    png = Image.open(next((out / "slides").glob("*.png"))).convert("RGB")
    rendered = _render_pptx(next(out.glob("*.pptx")), tmp_path / "lo", soffice, pdftoppm)
    if rendered.size != png.size:
        rendered = rendered.resize(png.size, Image.Resampling.LANCZOS)

    mean = sum(ImageStat.Stat(ImageChops.difference(png, rendered)).mean) / 3
    assert mean < 8, f"PPTX render differs from the PNG by mean {mean:.2f}"

    png_xy = _centroid(png, (255, 255, 255))
    pptx_xy = _centroid(rendered, (255, 255, 255))
    assert abs(png_xy[0] - pptx_xy[0]) < 20
    assert abs(png_xy[1] - pptx_xy[1]) < 12


def _render_pptx(pptx: Path, dest: Path, soffice: str, pdftoppm: str) -> Image.Image:
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(
        [soffice, "--headless", "--norestore", "--convert-to", "pdf", "--outdir", str(dest), str(pptx)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    pdf = next(dest.glob("*.pdf"))
    subprocess.check_call([pdftoppm, "-png", "-r", "144", str(pdf), str(dest / "slide")], stdout=subprocess.DEVNULL)
    return Image.open(dest / "slide-1.png").convert("RGB")


def _ink_bands(image: Image.Image, background: tuple[int, int, int]) -> list[tuple[int, int]]:
    pixels = image.load()
    width, height = image.size
    hits = []
    for y in range(height):
        dark = 0
        for x in range(0, width, 2):
            red, green, blue = pixels[x, y]
            if abs(red - background[0]) + abs(green - background[1]) + abs(blue - background[2]) > 80:
                dark += 1
        if dark > 8:
            hits.append(y)
    groups: list[tuple[int, int]] = []
    start = previous = None
    for y in hits:
        if start is None:
            start = previous = y
        elif y <= previous + 3:
            previous = y
        else:
            groups.append((start, previous))
            start = previous = y
    if start is not None:
        groups.append((start, previous))
    return groups


def _centroid(image: Image.Image, background: tuple[int, int, int]) -> tuple[float, float]:
    pixels = image.load()
    width, height = image.size
    mass = 0
    total_x = 0
    total_y = 0
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            red, green, blue = pixels[x, y]
            if abs(red - background[0]) + abs(green - background[1]) + abs(blue - background[2]) > 80:
                mass += 1
                total_x += x
                total_y += y
    assert mass > 100
    return total_x / mass, total_y / mass
