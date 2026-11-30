import base64
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from odf.opendocument import load
from PIL import Image, ImageChops
from pptx import Presentation

from slides_tool.build import build
from slides_tool.freeshow import load_show, relink_show, validate_show
from slides_tool.spec import load_deck

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "deck.json"
PREVIEW = ROOT / "examples" / "preview"


def test_example_deck_writes_every_format(tmp_path):
    spec = load_deck(EXAMPLE)
    result = build(spec, tmp_path / "out")
    assert result.theme == "thanksgiving"
    allowed = spec.palette.values()
    for plan in result.plans:
        assert {plan.style.color, plan.style.bullet, plan.style.rule, plan.style.emphasis, plan.style.support} <= allowed
        assert plan.rule is not None
    assert result.when.isoformat() == "2026-11-29"
    assert len({plan.title_px for plan in result.plans}) == 1
    assert len({plan.body_px for plan in result.plans}) == 1

    pngs = sorted((tmp_path / "out" / "slides").glob("*.png"))
    assert len(pngs) == 3
    for png in pngs:
        with Image.open(png) as image:
            assert image.size == (1920, 1080)

    _assert_freeshow(tmp_path / "out" / "seasonal-notes.show", spec)
    _assert_pptx(tmp_path / "out" / "seasonal-notes.pptx", spec)
    _assert_odp(tmp_path / "out" / "seasonal-notes.odp", spec)
    _assert_project(tmp_path / "out" / "seasonal-notes.project")
    notes = (tmp_path / "out" / "GOOGLE-SLIDES.txt").read_text(encoding="utf-8")
    assert "Import" in notes
    assert "Montserrat" in notes and "Caveat Brush" in notes
    assert "Source Sans" not in notes
    layout = json.loads((tmp_path / "out" / "layout.json").read_text(encoding="utf-8"))
    assert layout["font"] == "Montserrat, Caveat Brush"
    assert "Source Sans" not in json.dumps(layout)
    for slide in layout["slides"]:
        assert slide["shadow"] == "none"
        assert slide["box"]["w"] == slide["region"]["w"]
        assert slide["box"]["x"] == slide["region"]["x"]
    _assert_no_text_effect(tmp_path / "out")


def test_committed_previews_match_a_fresh_render(tmp_path):
    spec = load_deck(EXAMPLE)
    result = build(spec, tmp_path / "out", {"png"})
    for index in range(1, 4):
        fresh = Image.open(result.files[f"png:{index}"])
        committed = Image.open(PREVIEW / f"{index:02d}.png")
        assert fresh.size == committed.size
        assert ImageChops.difference(fresh, committed).getbbox() is None
    background = Image.open(tmp_path / "out" / "media" / "slide-01.png")
    committed_background = Image.open(PREVIEW / "background.png")
    assert ImageChops.difference(background, committed_background).getbbox() is None


def _assert_freeshow(path: Path, spec):
    show_id, show = load_show(path)
    assert show_id
    assert validate_show(show) == []
    assert show["name"] == spec.title
    assert show["settings"]["activeLayout"] in show["layouts"]
    layout = show["layouts"][show["settings"]["activeLayout"]]
    assert len(layout["slides"]) == len(spec.slides)
    title_sizes: set[int] = set()
    body_sizes: set[int] = set()
    for cue, slide_spec in zip(layout["slides"], spec.slides):
        slide = show["slides"][cue["id"]]
        assert slide["settings"]["resolution"] == {"width": spec.width, "height": spec.height}
        media = show["media"][cue["background"]]
        assert media["type"] == "image"
        assert media["videoType"] == "background"
        assert str(media["path"]).startswith("data:image/png;base64,")
        assert str(media["base64"]).startswith("data:image/png;base64,")
        assert media["name"].endswith(".png")
        show_text = path.read_text(encoding="utf-8")
        assert "letter-spacing:0.025em" in show_text
        assert "font-family:Montserrat" in show_text
        assert "font-weight:300" in show_text
        assert "font-weight:700" in show_text
        assert "font-family:'Caveat Brush'" in show_text
        fonts = show["settings"]["customFonts"]
        assert fonts
        for font in fonts:
            assert font["name"] in {"Montserrat", "Caveat Brush"}
            assert font["type"] == "local"
            linked = Path(font["path"])
            assert linked.is_absolute()
            assert linked.is_file()
            assert linked.suffix == ".ttf"
        blob = media["base64"].split(",", 1)[1]
        with Image.open(io.BytesIO(base64.b64decode(blob))) as image:
            assert image.size == (spec.width, spec.height)
        values = [
            chunk["value"]
            for item in slide["items"]
            for line in item["lines"]
            for chunk in line["text"]
        ]
        joined = " ".join("\n".join(values).split())
        assert _plain(slide_spec.title) in joined
        for point in slide_spec.points:
            assert _plain(point) in joined
        for item in slide["items"]:
            for line in item["lines"]:
                style = line["text"][0]["style"]
                size = int(style.split("font-size:")[1].split("px")[0])
                if size < 8:
                    continue
                if "font-weight:700" in style:
                    title_sizes.add(size)
                else:
                    body_sizes.add(size)
    assert len(title_sizes) == 1
    assert len(body_sizes) == 1
    painted = {color.lower() for color in re.findall(r"#[0-9a-fA-F]{6}", path.read_text(encoding="utf-8"))}
    # The region fallback colour is sampled from the flat centre, which is itself a palette colour.
    assert painted <= {color.lower() for color in spec.palette.hex_map().values()}


def _assert_pptx(path: Path, spec):
    presentation = Presentation(path)
    assert len(presentation.slides) == len(spec.slides)
    assert abs(presentation.slide_width / presentation.slide_height - spec.width / spec.height) < 0.01
    for ppt_slide, slide_spec in zip(presentation.slides, spec.slides):
        pictures = [shape for shape in ppt_slide.shapes if shape.shape_type is not None and shape.width == presentation.slide_width]
        assert pictures
        text = " ".join(
            "\n".join(shape.text_frame.text for shape in ppt_slide.shapes if shape.has_text_frame).split()
        )
        assert _plain(slide_spec.title) in text
        for point in slide_spec.points:
            assert _plain(point) in text
    notes = presentation.slides[1].notes_slide.notes_text_frame.text
    assert "empty centre" in notes
    with zipfile.ZipFile(path) as package:
        slides = [name for name in package.namelist() if name.startswith("ppt/slides/slide")]
        xml = b"\n".join(package.read(name) for name in slides)
    assert b"noAutofit" in xml
    assert b"normAutofit" not in xml
    assert b"Montserrat Light" in xml
    assert b"Caveat Brush" in xml
    assert b"spc=" in xml


def _assert_odp(path: Path, spec):
    with zipfile.ZipFile(path) as package:
        names = package.namelist()
        assert names[0] == "mimetype"
        assert package.read("mimetype") == b"application/vnd.oasis.opendocument.presentation"
        root = ElementTree.fromstring(package.read("content.xml"))
        pages = [element for element in root.iter() if element.tag.endswith("}page")]
        assert len(pages) == len(spec.slides)
        text = " ".join(piece.strip() for piece in root.itertext() if piece.strip())
        for slide in spec.slides:
            assert _plain(slide.title) in text
            for point in slide.points:
                assert _plain(point) in text
        for index in range(len(spec.slides)):
            picture = f"Pictures/slide-{index + 1:02d}.png"
            assert picture in names
            with Image.open(io.BytesIO(package.read(picture))) as image:
                assert image.size == (spec.width, spec.height)
    document = load(path)
    assert document is not None


def _assert_no_text_effect(output: Path) -> None:
    show = next(output.glob("*.show")).read_text(encoding="utf-8")
    assert "text-shadow" not in show
    assert "text-stroke" not in show
    odp = next(output.glob("*.odp"))
    with zipfile.ZipFile(odp) as package:
        content = package.read("content.xml").decode("utf-8")
    assert "text-shadow" not in content
    assert "fo:text-shadow" not in content
    pptx = next(output.glob("*.pptx"))
    with zipfile.ZipFile(pptx) as package:
        slides = [name for name in package.namelist() if name.startswith("ppt/slides/slide")]
        xml = b"\n".join(package.read(name) for name in slides)
    assert b"outerShdw" not in xml
    assert b"glow" not in xml
    assert b"innerShdw" not in xml


def _assert_project(path: Path):
    with zipfile.ZipFile(path) as package:
        names = package.namelist()
        assert "data.json" in names
        payload = json.loads(package.read("data.json"))
        files = payload["files"]
        assert files
        for name in files:
            assert Path(name).name in names
        show = next(iter(payload["shows"].values()))
        for entry in show["media"].values():
            assert entry["path"] in files
        fonts = show["settings"]["customFonts"]
        assert fonts
        for font in fonts:
            assert Path(font["path"]).is_absolute()
            assert Path(font["path"]).name in names
            assert font["name"] in {"Montserrat", "Caveat Brush"}
            assert font["path"] in files


def test_relink_writes_absolute_paths(tmp_path):
    spec = load_deck(EXAMPLE)
    out = tmp_path / "out"
    build(spec, out, {"freeshow"})
    show = next(out.glob("*.show"))
    root = tmp_path / "linked"
    _before_id, before = load_show(show)
    for font in before["settings"]["customFonts"]:
        assert Path(font["path"]).is_absolute()
        assert Path(font["path"]).is_file()
    # A show whose font paths were left relative (an older export) is rewritten
    # to the copies beside the show.
    for font in before["settings"]["customFonts"]:
        font["path"] = f"fonts/{Path(font['path']).name}"
    show.write_text(json.dumps(["id", before], indent=2), encoding="utf-8")
    relink_show(show, root)
    _show_id, data = load_show(show)
    for font in data["settings"]["customFonts"]:
        linked = Path(font["path"])
        assert linked.is_absolute()
        assert linked.is_file()
        assert linked.parent == (show.parent / "fonts").resolve()
        assert "Source Sans" not in linked.name
    for entry in data["media"].values():
        linked = Path(entry["path"])
        assert linked.is_absolute()
        assert linked.is_file()
        assert linked.parent == root.resolve()


def _plain(text: str) -> str:
    return text.replace("*", "")
