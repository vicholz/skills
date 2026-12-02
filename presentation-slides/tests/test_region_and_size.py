"""Calm regions keep the flat centre, and type grows to fill it."""

from datetime import date

from PIL import Image, ImageDraw

from slides_tool.build import build
from slides_tool.fit import layout_deck
from slides_tool.model import DeckSpec, SlideSpec
from slides_tool.region import find_region, safe_margins
from slides_tool.spec import load_deck


def _decorated(width=1920, height=1080, band=150) -> Image.Image:
    """Flat dark-grey centre with hard colour in the corners and along the edges."""
    image = Image.new("RGB", (width, height), (0x4F, 0x4E, 0x4E))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, band], fill=(0xF3, 0x48, 0x3E))
    draw.rectangle([0, height - band, width, height], fill=(0x42, 0xA0, 0xD9))
    draw.rectangle([0, 0, band, height], fill=(0xFD, 0xE4, 0x30))
    draw.rectangle([width - band, 0, width, height], fill=(0xCE, 0xB8, 0x93))
    return image


def test_find_region_keeps_the_wide_flat_centre():
    image = _decorated()
    margin_x, margin_y = safe_margins(1920, 1080)
    region = find_region(image, margin_x, margin_y)
    # Artwork occupies 150 px. The box should stop about 28 px inside that,
    # not a coarse-grid cell (~50 px) further in.
    assert region.x <= 150 + 28 + 16
    assert region.right >= 1920 - (150 + 28 + 16)
    assert region.y <= 150 + 28 + 16
    assert region.bottom >= 1080 - (150 + 28 + 16)
    assert region.w >= 1500
    assert region.h >= 700
    # The box itself is the flat grey, not the coloured band.
    assert image.getpixel((region.x + 8, region.y + 8)) == (0x4F, 0x4E, 0x4E)
    assert image.getpixel((region.right - 8, region.bottom - 8)) == (0x4F, 0x4E, 0x4E)


def test_type_grows_to_fill_the_calm_region_in_every_format(tmp_path):
    image = _decorated()
    background = tmp_path / "winter.png"
    image.save(background)
    deck = {
        "title": "Winter Notes",
        "date": "2026-01-15",
        "width": 1920,
        "height": 1080,
        "slides": [
            {
                "title": "Winter Notes",
                "points": ["A flat grey centre", "Art only at the edges", "Type fills the field"],
                "background": str(background),
            },
            {
                "title": "Welcome",
                "points": ["One idea, said plainly"],
                "background": str(background),
            },
        ],
    }
    path = tmp_path / "deck.json"
    path.write_text(__import__("json").dumps(deck), encoding="utf-8")
    spec = load_deck(path)
    out = tmp_path / "out"
    result = build(spec, out)
    assert len({plan.title_px for plan in result.plans}) == 1
    assert len({plan.body_px for plan in result.plans}) == 1
    plan = result.plans[0]
    # A 150 px band used to leave a small box and ~32 px body type.
    assert plan.region.w >= 1500
    assert plan.body_px >= 64
    assert plan.title_px >= int(plan.body_px * 1.3)
    assert plan.title_px > plan.body_px
    show = __import__("json").loads((next(out.glob("*.show"))).read_text(encoding="utf-8"))[1]
    layout = show["layouts"][show["settings"]["activeLayout"]]
    slide = show["slides"][layout["slides"][0]["id"]]
    sizes = []
    for item in slide["items"]:
        for line in item["lines"]:
            style = line["text"][0]["style"]
            if "font-size:" not in style:
                continue
            size = int(style.split("font-size:")[1].split("px")[0])
            if size >= 8:
                sizes.append(size)
    assert plan.title_px in sizes
    assert plan.body_px in sizes
    from pptx import Presentation

    presentation = Presentation(next(out.glob("*.pptx")))
    xml = presentation.slides[0]._element.xml
    height_in = presentation.slide_height / 914400
    from slides_tool.pptx_out import _points

    for pixels in (plan.title_px, plan.body_px):
        hundredths = int(round(_points(pixels, spec.height, height_in) * 100))
        assert any(abs(int(value) - hundredths) <= 1 for value in __import__("re").findall(r'sz="(\d+)"', xml))
    odp = __import__("zipfile").ZipFile(next(out.glob("*.odp"))).read("content.xml").decode("utf-8")
    for pixels in (plan.title_px, plan.body_px):
        points = pixels * 72 / 96
        assert f'fo:font-size="{points:.2f}pt"' in odp
