"""Write an ODP package LibreOffice and OpenOffice can open.

The package is the standard ODF zip: uncompressed ``mimetype`` first, then
manifest, styles, content, and the background PNGs.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from .fit import text_blocks
from .fonts import family_name
from .model import DeckSpec, SlidePlan, SlideSpec
from .palette import to_hex

_MIME = "application/vnd.oasis.opendocument.presentation"


def write_odp(spec: DeckSpec, plans: list[SlidePlan], slides: list[SlideSpec], media_files: list[Path], destination: Path) -> Path:
    width_cm = spec.width / 96 * 2.54
    height_cm = spec.height / 96 * 2.54
    content = _content(spec, plans, slides, width_cm, height_cm)
    styles = _styles(width_cm, height_cm)
    manifest = _manifest(len(media_files))
    meta = _meta(spec.title)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w") as package:
        info = zipfile.ZipInfo("mimetype")
        info.compress_type = zipfile.ZIP_STORED
        package.writestr(info, _MIME)
        package.writestr("META-INF/manifest.xml", manifest)
        package.writestr("content.xml", content)
        package.writestr("styles.xml", styles)
        package.writestr("meta.xml", meta)
        for index, media in enumerate(media_files):
            package.write(media, f"Pictures/slide-{index + 1:02d}.png")
    return destination


def _content(spec: DeckSpec, plans: list[SlidePlan], slides: list[SlideSpec], width_cm: float, height_cm: float) -> str:
    family = escape(family_name())
    automatic: list[str] = []
    pages: list[str] = []
    for index, (plan, slide) in enumerate(zip(plans, slides)):
        picture = f"Pictures/slide-{index + 1:02d}.png"
        automatic.append(
            f'<style:style style:name="bg{index}" style:family="graphic"><style:graphic-properties fo:padding="0cm"/></style:style>'
        )
        frames: list[str] = []
        for block_index, (role, rect, align_name) in enumerate(text_blocks(plan)):
            lines = plan.lines_for(role)
            paragraphs: list[str] = []
            for line_index, line in enumerate(lines):
                style = f"t{index}_{block_index}_{line_index}"
                gap_px = 0 if line_index == 0 else max(0, line.y - lines[line_index - 1].bottom)
                automatic.append(_text_style(style, line.font_px, plan, role == "title", gap_px, align_name))
                spans: list[str] = []
                for run_index, (part, kind) in enumerate(line.runs or [(line.text, "text")]):
                    span = f"s{index}_{block_index}_{line_index}_{run_index}"
                    automatic.append(_span_style(span, line.font_px, plan, role == "title" or kind == "emphasis", kind))
                    spans.append(f'<text:span text:style-name="{span}">{escape(part)}</text:span>')
                paragraphs.append(f'<text:p text:style-name="{style}">{"".join(spans)}</text:p>')
            frame_style = f"tx{index}_{block_index}"
            automatic.append(
                f'<style:style style:name="{frame_style}" style:family="graphic"><style:graphic-properties '
                'fo:padding="0cm" draw:textarea-vertical-align="top"/></style:style>'
            )
            frames.append(
                f'<draw:frame draw:style-name="{frame_style}" svg:x="{_cm(rect.x)}" svg:y="{_cm(rect.y)}" '
                f'svg:width="{_cm(rect.w)}" svg:height="{_cm(rect.h)}">'
                f"<draw:text-box>{''.join(paragraphs)}</draw:text-box></draw:frame>"
            )
        if plan.rule is not None:
            rule = plan.rule
            rule_style = f"rule{index}"
            automatic.append(
                f'<style:style style:name="{rule_style}" style:family="graphic"><style:graphic-properties '
                f'draw:fill="solid" draw:fill-color="{to_hex(plan.style.rule)}" fo:padding="0cm"/></style:style>'
            )
            frames.append(
                f'<draw:rect draw:style-name="{rule_style}" svg:x="{_cm(rule.x)}" svg:y="{_cm(rule.y)}" '
                f'svg:width="{_cm(rule.w)}" svg:height="{_cm(rule.h)}"/>'
            )
        text_frame = "".join(frames)
        note = ""
        if slide.notes:
            note = f"<presentation:notes><draw:text-box><text:p>{escape(slide.notes)}</text:p></draw:text-box></presentation:notes>"
        pages.append(
            f'<draw:page draw:name="{escape(slide.title or f"Slide {index + 1}")}" draw:master-page-name="Default">'
            f'<draw:frame draw:style-name="bg{index}" svg:x="0cm" svg:y="0cm" svg:width="{width_cm:.4f}cm" svg:height="{height_cm:.4f}cm">'
            f'<draw:image xlink:href="{picture}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
            f"</draw:frame>{text_frame}{note}</draw:page>"
        )
    font_decls = f'<office:font-face-decls><style:font-face style:name="{family}" svg:font-family="\'{family}\'"/></office:font-face-decls>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
        'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
        'office:version="1.2">'
        f"{font_decls}<office:automatic-styles>{''.join(automatic)}</office:automatic-styles>"
        f"<office:body><office:presentation>{''.join(pages)}</office:presentation></office:body>"
        "</office:document-content>"
    )


def _text_style(name: str, font_px: int, plan: SlidePlan, bold: bool, gap_px: int, align_name: str) -> str:
    family = escape(family_name())
    points = font_px * 72 / 96
    weight = "bold" if bold else "normal"
    align = {"left": "start", "center": "center", "right": "end"}[align_name]
    color = to_hex(plan.style.color)
    margin = _cm(gap_px)
    shadow = ""
    if plan.style.shadow != "none":
        shadow = f' fo:text-shadow="{to_hex(plan.style.support)} 0.06cm 0.08cm"'
    return (
        f'<style:style style:name="{name}" style:family="paragraph">'
        f'<style:paragraph-properties fo:text-align="{align}" fo:margin-top="{margin}" fo:margin-bottom="0cm"/>'
        f'<style:text-properties fo:font-family="{family}" fo:font-size="{points:.2f}pt" fo:font-weight="{weight}" '
        f'fo:color="{color}"{shadow}/>'
        "</style:style>"
    )


def _span_style(name: str, font_px: int, plan: SlidePlan, bold: bool, kind: str) -> str:
    family = escape(family_name())
    points = font_px * 72 / 96
    weight = "bold" if bold else "normal"
    color = {"bullet": plan.style.bullet, "emphasis": plan.style.emphasis}.get(kind, plan.style.color)
    return (
        f'<style:style style:name="{name}" style:family="text">'
        f'<style:text-properties fo:font-family="{family}" fo:font-size="{points:.2f}pt" '
        f'fo:font-weight="{weight}" fo:color="{to_hex(color)}"/>'
        "</style:style>"
    )


def _styles(width_cm: float, height_cm: float) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
        'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
        'office:version="1.2"><office:styles>'
        '<style:style style:name="Default" style:family="presentation">'
        "</style:style></office:styles><office:automatic-styles>"
        '<style:page-layout style:name="PM1"><style:page-layout-properties '
        f'fo:page-width="{width_cm:.4f}cm" fo:page-height="{height_cm:.4f}cm" '
        'style:print-orientation="landscape"/></style:page-layout>'
        "</office:automatic-styles><office:master-styles>"
        '<style:master-page style:name="Default" style:page-layout-name="PM1" draw:style-name="Default"/>'
        "</office:master-styles></office:document-styles>"
    )


def _manifest(count: int) -> str:
    files = [
        '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/>',
        '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>',
        '<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>',
        '<manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>',
    ]
    for index in range(count):
        files.append(
            f'<manifest:file-entry manifest:full-path="Pictures/slide-{index + 1:02d}.png" manifest:media-type="image/png"/>'
        )
    body = "".join(files)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
        f"{body}</manifest:manifest>"
    )


def _meta(title: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<office:document-meta xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" '
        'office:version="1.2"><office:meta>'
        f"<dc:title>{escape(title)}</dc:title><meta:generator>presentation-slides</meta:generator>"
        "</office:meta></office:document-meta>"
    )


def _cm(pixels: float) -> str:
    return f"{pixels / 96 * 2.54:.4f}cm"
