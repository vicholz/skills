"""The same type, colour, box, and alignment in the show, PNG, PPTX, and ODP."""

import re
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation

from slides_tool.build import build
from slides_tool.freeshow import load_show
from slides_tool.palette import DEFAULT_PALETTE, to_hex
from slides_tool.spec import load_deck

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "deck.json"


def test_background_pngs_sit_beside_the_show(tmp_path):
    spec = load_deck(EXAMPLE)
    out = tmp_path / "out"
    build(spec, out, {"freeshow"})
    show_path = next(out.glob("*.show"))
    _show_id, show = load_show(show_path)
    layout = show["layouts"][show["settings"]["activeLayout"]]
    names = []
    for cue in layout["slides"]:
        media = show["media"][cue["background"]]
        names.append(media["name"])
        png = show_path.parent / media["name"]
        assert png.is_file()
        assert png.parent == show_path.parent
        folder = show_path.parent / "media" / media["name"]
        assert folder.is_file()
        assert png.read_bytes() == folder.read_bytes()
        with Image.open(png) as image:
            assert image.size == (spec.width, spec.height)
    assert names == [f"slide-{index:02d}.png" for index in range(1, len(spec.slides) + 1)]


def test_type_and_boxes_match_across_formats(tmp_path):
    spec = load_deck(EXAMPLE)
    out = tmp_path / "out"
    result = build(spec, out)
    _show_id, show = load_show(next(out.glob("*.show")))
    layout_id = show["settings"]["activeLayout"]
    presentation = Presentation(next(out.glob("*.pptx")))
    odp_text = _odp_content(next(out.glob("*.odp")))
    allowed = {color.lower() for color in DEFAULT_PALETTE.hex_map().values()}

    for index, (plan, cue) in enumerate(zip(result.plans, show["layouts"][layout_id]["slides"])):
        assert plan.style.shadow == "none"
        assert plan.box.w == plan.region.w
        assert plan.box.x == plan.region.x
        assert plan.align == "center"
        slide = show["slides"][cue["id"]]
        _assert_show_slide(slide, plan, allowed)
        _assert_pptx_slide(presentation, index, plan, spec)
        with Image.open(out / "slides" / f"{index + 1:02d}.png") as image:
            assert image.size == (spec.width, spec.height)

    assert "text-shadow" not in odp_text
    assert "fo:text-shadow" not in odp_text
    assert 'fo:font-family="Montserrat Light"' in odp_text
    assert 'fo:font-family="Montserrat"' in odp_text
    assert 'fo:font-weight="bold"' in odp_text
    assert "Caveat Brush" in odp_text
    for size in {plan.title_px for plan in result.plans} | {plan.body_px for plan in result.plans}:
        points = size * 72 / 96
        assert f'fo:font-size="{points:.2f}pt"' in odp_text
        assert f'fo:letter-spacing="{points * 0.025:.3f}pt"' in odp_text


def _assert_show_slide(slide, plan, allowed) -> None:
    text_items = [item for item in slide["items"] if item["lines"][0]["text"][0].get("value")]
    assert text_items
    for item in text_items:
        box = _px_style(item["style"])
        assert box["left"] == plan.region.x
        assert box["width"] == plan.region.w
        assert "text-shadow" not in item["style"]
        for line in item["lines"]:
            assert line["align"] == "text-align:center;"
            for chunk in line["text"]:
                style = chunk["style"]
                assert "text-shadow" not in style
                assert "-webkit-text-stroke" not in style
                assert "letter-spacing:0.025em" in style
                size = int(style.split("font-size:")[1].split("px")[0])
                assert f"line-height:{size * 2}px" in style
                if "font-weight:700" in style:
                    assert size == plan.title_px
                    assert "font-family:Montserrat;" in style or style.endswith("font-family:Montserrat")
                elif "font-weight:300" in style:
                    assert size == plan.body_px
                    assert "font-family:Montserrat" in style
                elif "Caveat Brush" in style:
                    assert "font-weight:400" in style
                color = style.split("color:")[1].split(";")[0].lower()
                assert color in allowed


def _assert_pptx_slide(presentation, index, plan, spec) -> None:
    ppt_slide = presentation.slides[index]
    expected = int(round(plan.region.w / spec.width * presentation.slide_width))
    frames = [shape for shape in ppt_slide.shapes if shape.has_text_frame and shape.text_frame.text.strip()]
    assert frames
    for shape in frames:
        assert abs(shape.width - expected) <= 2
        assert abs(shape.left - int(round(plan.region.x / spec.width * presentation.slide_width))) <= 2
    xml = ppt_slide._element.xml
    assert "outerShdw" not in xml
    assert "glow" not in xml
    assert "Montserrat Light" in xml
    assert 'b="1"' in xml
    height_in = presentation.slide_height / 914400
    _assert_point_size(xml, plan.title_px, spec.height, height_in)
    _assert_point_size(xml, plan.body_px, spec.height, height_in)


def _assert_point_size(xml: str, pixels: int, canvas: int, inches: float) -> None:
    from slides_tool.pptx_out import _points

    hundredths = int(round(_points(pixels, canvas, inches) * 100))
    sizes = [int(value) for value in re.findall(r'sz="(\d+)"', xml)]
    assert any(abs(size - hundredths) <= 1 for size in sizes)


def _px_style(style: str) -> dict[str, int]:
    found = {}
    for part in style.split(";"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        number = re.search(r"-?\d+", value)
        if number:
            found[key.strip()] = int(number.group())
    return found


def _odp_content(path: Path) -> str:
    with zipfile.ZipFile(path) as package:
        return package.read("content.xml").decode("utf-8")
