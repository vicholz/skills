"""Write a FreeShow .show file.

FreeShow stores a show as JSON. The app's own exporter writes ``[id, show]``
(see ``exportShow`` in ChurchApps/FreeShow ``src/electron/data/export.ts``).
The importer also accepts a bare show object (``importShow`` in
``src/frontend/converters/importHelpers.ts``). The field names match the
published format at https://freeshow.app/docs/format-show and ``src/types/Show.ts``:

* slide text lives in ``slides[id].items[].lines[].text[].value`` with CSS ``style``
* each layout cue is ``layouts[id].slides[].id`` plus optional ``background`` media id
* ``media[id].path`` is the background path relative to the .show file (``media/slide-01.png``)
* ``media[id].name`` is the file name, and ``media[id].base64`` is the PNG as a data URL
"""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from pathlib import Path

from .fit import text_blocks
from .fonts import family_name, font_file
from .model import DeckSpec, SlidePlan, SlideSpec
from .palette import to_hex


def write_show(
    spec: DeckSpec,
    plans: list[SlidePlan],
    media_files: list[Path],
    destination: Path,
) -> Path:
    show_id = uuid.uuid4().hex
    layout_id = _uid()
    now = int(time.time() * 1000)
    slides: dict = {}
    layout_slides: list = []
    media: dict = {}
    for slide, plan, media_path in zip(spec.slides, plans, media_files):
        slide_id = _uid()
        media_id = _uid()
        slides[slide_id] = _slide(spec, slide, plan, media_path)
        layout_slides.append({"id": slide_id, "background": media_id})
        encoded = base64.b64encode(media_path.read_bytes()).decode("ascii")
        media[media_id] = {
            "name": media_path.name,
            "path": _show_relative(media_path, destination),
            "type": "image",
            "videoType": "background",
            "base64": f"data:image/png;base64,{encoded}",
        }
    show = {
        "name": spec.title,
        "category": None,
        "settings": {
            "activeLayout": layout_id,
            "template": None,
            "customFonts": [
                {"type": "local", "name": family_name(), "path": str(font_file("regular"))},
                {"type": "local", "name": family_name(), "path": str(font_file("bold"))},
            ],
        },
        "timestamps": {"created": now, "modified": now, "used": None},
        "meta": {"title": spec.title, "author": spec.author},
        "slides": slides,
        "layouts": {layout_id: {"name": "Default", "notes": "", "slides": layout_slides}},
        "media": media,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps([show_id, show], indent=2, ensure_ascii=False), encoding="utf-8")
    return destination


def _show_relative(media_path: Path, show_file: Path) -> str:
    """Path of a background relative to the .show file, with forward slashes.

    Copying the show and its media folder together keeps this path valid.
    The image is also stored in media.base64 for machines that do not resolve it.
    """
    relative = Path(os.path.relpath(media_path.resolve(), show_file.parent.resolve()))
    return relative.as_posix()


def load_show(path: Path) -> tuple[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list) and len(data) == 2 and isinstance(data[1], dict):
        return str(data[0]), data[1]
    if isinstance(data, dict):
        return "", data
    raise ValueError("FreeShow file is neither a show object nor a [id, show] pair.")


def validate_show(show: dict) -> list[str]:
    """Return schema problems. An empty list means the show matches the FreeShow shape."""
    problems: list[str] = []
    for key in ("name", "category", "settings", "timestamps", "meta", "slides", "layouts", "media"):
        if key not in show:
            problems.append(f"missing {key}")
    settings = show.get("settings") or {}
    layouts = show.get("layouts") or {}
    slides = show.get("slides") or {}
    media = show.get("media") or {}
    active = settings.get("activeLayout")
    if not active or active not in layouts:
        problems.append("settings.activeLayout does not match a layout")
    if settings.get("template") is not None:
        problems.append("settings.template should be null when no template is applied")
    timestamps = show.get("timestamps") or {}
    for key in ("created", "modified"):
        if not isinstance(timestamps.get(key), (int, float)):
            problems.append(f"timestamps.{key} must be a number")
    if "used" not in timestamps:
        problems.append("timestamps.used is missing")
    if not layouts:
        problems.append("at least one layout is required")
    referenced: list[str] = []
    for layout in layouts.values():
        if "name" not in layout or "slides" not in layout or "notes" not in layout:
            problems.append("layout is missing name, notes, or slides")
            continue
        for cue in layout.get("slides") or []:
            slide_id = cue.get("id")
            referenced.append(slide_id)
            if slide_id not in slides:
                problems.append(f"layout references unknown slide {slide_id}")
            background = cue.get("background")
            if background and background not in media:
                problems.append(f"layout background {background} is not in media")
    if referenced and len(referenced) != len(slides):
        problems.append("layout slide count does not match the slide map")
    for slide_id, slide in slides.items():
        if "group" not in slide or "notes" not in slide or "items" not in slide:
            problems.append(f"slide {slide_id} is missing group, notes, or items")
        resolution = (slide.get("settings") or {}).get("resolution") or {}
        if not resolution.get("width") or not resolution.get("height"):
            problems.append(f"slide {slide_id} is missing settings.resolution")
        for item in slide.get("items") or []:
            if item.get("type") != "text":
                problems.append("text item is missing type 'text'")
            if "style" not in item:
                problems.append("text item is missing a CSS position style")
            for line in item.get("lines") or []:
                chunks = line.get("text")
                if not isinstance(chunks, list) or not chunks:
                    problems.append("line has no text runs")
                    continue
                for chunk in chunks:
                    if "value" not in chunk or "style" not in chunk:
                        problems.append("text run needs value and style")
                    elif "font-size:" not in chunk.get("style", ""):
                        problems.append("text style is missing font-size")
    for media_id, entry in media.items():
        if not entry.get("name") or not entry.get("path"):
            problems.append(f"media {media_id} needs name and path")
        if entry.get("type") not in (None, "image"):
            problems.append(f"media {media_id} type should be image")
        blob = entry.get("base64") or ""
        if not str(blob).startswith("data:image/"):
            problems.append(f"media {media_id} is missing embedded image data")
    return problems


def _slide(spec: DeckSpec, slide: SlideSpec, plan: SlidePlan, _media_path: Path) -> dict:
    color = to_hex(plan.style.region_color)
    return {
        "group": slide.group or slide.title or f"Slide {plan.index + 1}",
        "color": to_hex(plan.style.bullet),
        "settings": {
            "color": color,
            "resolution": {"width": spec.width, "height": spec.height},
        },
        "notes": slide.notes,
        "items": _items(plan),
    }


def _items(plan: SlidePlan) -> list[dict]:
    items = []
    weights = {"title": "700", "body": "400"}
    for role, rect, align in text_blocks(plan):
        lines = plan.lines_for(role)
        items.append(
            {
                "type": "text",
                "style": f"top:{rect.y}px;left:{rect.x}px;width:{rect.w}px;height:{rect.h}px;padding:0px;",
                "align": "align-items:flex-start;",
                "lines": [
                    {"align": _HORIZONTAL[align], "text": _line_runs(line, weights[role], plan)}
                    for line in lines
                ],
            }
        )
    if plan.rule is not None:
        rule = plan.rule
        items.append(
            {
                "type": "text",
                "style": (
                    f"top:{rule.y}px;left:{rule.x}px;width:{rule.w}px;height:{rule.h}px;"
                    f"background-color:{to_hex(plan.style.rule)};"
                ),
                "align": "align-items:flex-start;",
                "lines": [{"align": "text-align:left;", "text": [{"value": "", "style": "font-size:2px;"}]}],
            }
        )
    return items


def _line_runs(line, weight: str, plan: SlidePlan) -> list[dict]:
    return [
        {"value": part, "style": _text_css(line.font_px, weight, plan, kind)}
        for part, kind in (line.runs or [(line.text, "text")])
    ]


def _text_css(size: int, weight: str, plan: SlidePlan, kind: str) -> str:
    color = {"bullet": plan.style.bullet, "emphasis": plan.style.emphasis}.get(kind, plan.style.color)
    parts = [
        f"font-size:{size}px",
        f"line-height:{size}px",
        f"font-family:'{family_name()}'",
        f"font-weight:{weight}",
        f"color:{to_hex(color)}",
    ]
    shade = to_hex(plan.style.support)
    if plan.style.shadow == "subtle":
        red, green, blue = plan.style.support
        parts.append(f"text-shadow:0px 3px 8px rgba({red},{green},{blue},0.45)")
    elif plan.style.shadow == "outline":
        parts.append(f"-webkit-text-stroke:2px {shade}")
    return ";".join(parts) + ";"


def _uid() -> str:
    return uuid.uuid4().hex[:11]


_HORIZONTAL = {"left": "text-align:left;", "center": "text-align:center;", "right": "text-align:right;"}
