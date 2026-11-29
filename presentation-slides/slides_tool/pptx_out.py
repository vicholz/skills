"""Write a widescreen PPTX that PowerPoint and Google Slides can open.

The slide is standard 16:9 (13.333in by 7.5in, scaled if the canvas is not 16:9).
Each slide is one picture plus editable text boxes. No SmartArt or embedded macros.
"""

from __future__ import annotations

from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from .fit import text_blocks
from .fonts import TRACKING_EM, load_font, office_face, office_top_shift
from .model import DeckSpec, SlidePlan, SlideSpec

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_SLIDE_WIDTH_IN = 13.333333


def write_pptx(spec: DeckSpec, plans: list[SlidePlan], slides: list[SlideSpec], media_files: list[Path], destination: Path) -> Path:
    presentation = Presentation()
    presentation.slide_width = Emu(_emu(spec.width, spec.width, _SLIDE_WIDTH_IN))
    slide_height_in = _SLIDE_WIDTH_IN * spec.height / spec.width
    presentation.slide_height = Emu(_emu(spec.height, spec.height, slide_height_in))
    presentation.core_properties.title = spec.title
    if spec.author:
        presentation.core_properties.author = spec.author
    blank = presentation.slide_layouts[6]
    for slide, plan, media in zip(slides, plans, media_files):
        page = presentation.slides.add_slide(blank)
        page.shapes.add_picture(str(media), Emu(0), Emu(0), presentation.slide_width, presentation.slide_height)
        _add_text(page, spec, plan, slide_height_in)
        if slide.notes:
            page.notes_slide.notes_text_frame.text = slide.notes
    destination.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(destination)
    return destination


def _add_text(page, spec: DeckSpec, plan: SlidePlan, slide_height_in: float) -> None:
    aligns = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
    for role, rect, align_name in text_blocks(plan):
        lines = plan.lines_for(role)
        pad = office_top_shift(lines[0].weight, lines[0].font_px)
        shape = page.shapes.add_textbox(
            Emu(_emu(rect.x, spec.width, _SLIDE_WIDTH_IN)),
            Emu(_emu(rect.y + pad, spec.height, slide_height_in)),
            Emu(_emu(rect.w, spec.width, _SLIDE_WIDTH_IN)),
            Emu(_emu(max(1, rect.h - pad), spec.height, slide_height_in)),
        )
        frame = shape.text_frame
        frame.word_wrap = True
        frame.auto_size = None
        frame.margin_left = Emu(0)
        frame.margin_right = Emu(0)
        frame.margin_top = Emu(0)
        frame.margin_bottom = Emu(0)
        _lock_text_frame(frame)
        align = aligns[align_name]
        for index, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.alignment = align
            paragraph.space_before = Pt(0)
            font_pt = _points(line.font_px, spec.height, slide_height_in)
            # An exact line box of 2× the font size sinks the glyphs to the
            # bottom of that box in LibreOffice and PowerPoint. Keep the
            # font's own em as the line box (glyphs sit where the PNG does,
            # once the box is shifted by glyph_pad) and put the rest of the
            # 2× leading in space-after, so baselines stay 2× apart.
            ascent, descent = load_font(line.weight, line.font_px).getmetrics()
            em_pt = _points(ascent + descent, spec.height, slide_height_in)
            extra_pt = max(0.0, font_pt * 2 - em_pt)
            paragraph.line_spacing = Pt(em_pt)
            paragraph.space_after = Pt(extra_pt if index < len(lines) - 1 else 0)
            for part, kind in line.runs or [(line.text, "text")]:
                run = paragraph.add_run()
                run.text = part
                family, bold = ("Caveat Brush", False) if kind == "emphasis" else office_face(line.weight)
                run.font.bold = bold
                run.font.italic = False
                run.font.name = family
                _set_typeface(run, family)
                run.font.size = Pt(font_pt)
                run.font.color.rgb = RGBColor(*_kind_color(plan, kind))
                _set_tracking(run, font_pt)
                _apply_shadow(run, plan)
    if plan.rule is not None:
        rule = plan.rule
        shape = page.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Emu(_emu(rule.x, spec.width, _SLIDE_WIDTH_IN)),
            Emu(_emu(rule.y, spec.height, slide_height_in)),
            Emu(_emu(rule.w, spec.width, _SLIDE_WIDTH_IN)),
            Emu(_emu(rule.h, spec.height, slide_height_in)),
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(*plan.style.rule)
        shape.line.fill.background()


def _lock_text_frame(frame) -> None:
    frame.word_wrap = True
    frame.auto_size = None
    frame.margin_left = Emu(0)
    frame.margin_right = Emu(0)
    frame.margin_top = Emu(0)
    frame.margin_bottom = Emu(0)
    body = frame._txBody.bodyPr
    body.set("anchor", "t")
    body.set("lIns", "0")
    body.set("tIns", "0")
    body.set("rIns", "0")
    body.set("bIns", "0")
    for child in list(body):
        if child.tag.endswith("Autofit") or child.tag.endswith("spAutoFit") or child.tag.endswith("normAutofit"):
            body.remove(child)
    etree.SubElement(body, qn("a:noAutofit"))


def _set_typeface(run, family: str) -> None:
    # latin, ea, and cs all name the bundled face so a missing script fallback
    # does not swap in Calibri or Liberation Sans for part of the line.
    props = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        node = props.find(qn(tag))
        if node is None:
            node = etree.SubElement(props, qn(tag))
        node.set("typeface", family)


def _set_tracking(run, font_pt: float) -> None:
    # OOXML spc is in hundredths of a point. 25/1000 em = 0.025 * font size.
    run._r.get_or_add_rPr().set("spc", str(int(round(font_pt * TRACKING_EM * 100))))


def _kind_color(plan: SlidePlan, kind: str):
    if kind == "bullet":
        return plan.style.bullet
    if kind == "emphasis":
        return plan.style.emphasis
    return plan.style.color


def _apply_shadow(run, plan: SlidePlan) -> None:
    if plan.style.shadow == "none":
        return
    shade = "{:02X}{:02X}{:02X}".format(*plan.style.support)
    alpha = "55000" if plan.style.shadow == "outline" else "35000"
    effect = etree.SubElement(run._r.get_or_add_rPr(), qn("a:effectLst"))
    shadow = etree.SubElement(
        effect,
        f"{{{_A_NS}}}outerShdw",
        blurRad="50800" if plan.style.shadow == "subtle" else "25400",
        dist="25400",
        dir="2700000",
        algn="tl",
    )
    color = etree.SubElement(shadow, f"{{{_A_NS}}}srgbClr", val=shade)
    etree.SubElement(color, f"{{{_A_NS}}}alpha", val=alpha)


def _emu(pixels: float, canvas: int, inches: float) -> int:
    return int(round(pixels / canvas * inches * 914400))


def _points(pixels: float, canvas: int, inches: float) -> float:
    return pixels / canvas * inches * 72
