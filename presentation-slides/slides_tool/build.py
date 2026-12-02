"""Turn a deck spec into PNG slides, a FreeShow show, a PPTX, and an ODP."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from PIL import Image

from .background import load_cover, seasonal_background
from .fit import layout_deck
from .freeshow import write_project, write_show
from .model import DeckSpec, SlidePlan
from .odp_out import write_odp
from .pptx_out import write_pptx
from .fonts import report_name
from .region import find_region, safe_margins
from .palette import to_hex
from .render import render_slide
from .season import image_prompt, resolve_theme
from .spec import DeckError

FORMATS = ("png", "freeshow", "pptx", "odp")
_ALIASES = {"show": "freeshow", "ppt": "pptx", "images": "png"}


@dataclass
class BuildResult:
    output: Path
    theme: str
    when: date
    plans: list[SlidePlan]
    files: dict[str, Path] = field(default_factory=dict)
    prompts: list[str] = field(default_factory=list)


def parse_formats(value: str | None) -> set[str]:
    if not value or value.strip().lower() in {"all", "*"}:
        return set(FORMATS)
    chosen: set[str] = set()
    for part in value.split(","):
        name = _ALIASES.get(part.strip().lower(), part.strip().lower())
        if name not in FORMATS:
            known = ", ".join(FORMATS)
            raise DeckError(f"Unknown format '{part.strip()}'. Choose from: {known}.")
        chosen.add(name)
    if not chosen:
        raise DeckError("Pick at least one format.")
    return chosen


def build(spec: DeckSpec, output: str | Path, formats: set[str] | None = None, media_root: str | Path | None = None) -> BuildResult:
    chosen = formats or set(FORMATS)
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    when = spec.when or date.today()
    theme = resolve_theme(when, spec.hemisphere, spec.theme)
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    backgrounds: list[Image.Image] = []
    prompts: list[str] = []
    deck_prompt_used = False
    for index, slide in enumerate(spec.slides):
        image_path = slide.background or spec.background
        if image_path:
            backgrounds.append(load_cover(image_path, spec.width, spec.height))
            continue
        if slide.background_prompt:
            prompts.append(f"Slide {index + 1}: {image_prompt(spec.width, spec.height, slide.background_prompt, spec.palette)}")
        elif spec.background_prompt and not deck_prompt_used:
            prompts.append(image_prompt(spec.width, spec.height, spec.background_prompt, spec.palette))
            deck_prompt_used = True
        backgrounds.append(
            seasonal_background(spec.width, spec.height, theme, seed=int(when.strftime("%Y%m%d")) + index, palette=spec.palette)
        )
    regions = [find_region(image, margin_x, margin_y) for image in backgrounds]
    plans = layout_deck(spec, backgrounds, regions)
    media_dir = out / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    media_files: list[Path] = []
    for index, image in enumerate(backgrounds):
        path = media_dir / f"slide-{index + 1:02d}.png"
        image.save(path, "PNG", optimize=True)
        # Same file beside the .show, not only inside media/ or the .project zip.
        sibling = out / path.name
        if sibling.resolve() != path.resolve():
            sibling.write_bytes(path.read_bytes())
        media_files.append(path)
    files: dict[str, Path] = {}
    if "png" in chosen:
        slide_dir = out / "slides"
        slide_dir.mkdir(parents=True, exist_ok=True)
        for index, (image, plan) in enumerate(zip(backgrounds, plans)):
            path = slide_dir / f"{index + 1:02d}.png"
            render_slide(image, plan).save(path, "PNG", optimize=True)
            files[f"png:{index + 1}"] = path
    stem = _stem(spec.title)
    if "freeshow" in chosen:
        show_path = out / f"{stem}.show"
        files["freeshow"] = write_show(spec, plans, media_files, show_path, media_root=Path(media_root) if media_root else None)
        files["project"] = write_project(show_path, media_files, out / f"{stem}.project")
    if "pptx" in chosen:
        files["pptx"] = write_pptx(spec, plans, spec.slides, media_files, out / f"{stem}.pptx")
        files["google"] = _write_google_notes(out / "GOOGLE-SLIDES.txt", spec.title)
    if "odp" in chosen:
        files["odp"] = write_odp(spec, plans, spec.slides, media_files, out / f"{stem}.odp")
    if prompts:
        prompt_path = out / "PROMPTS.txt"
        prompt_path.write_text("\n\n".join(prompts) + "\n", encoding="utf-8")
        files["prompts"] = prompt_path
    layout_path = out / "layout.json"
    layout_path.write_text(json.dumps(_layout_report(spec, theme.name, when, plans, margin_x, margin_y), indent=2), encoding="utf-8")
    files["layout"] = layout_path
    return BuildResult(output=out, theme=theme.name, when=when, plans=plans, files=files, prompts=prompts)


def _layout_report(spec: DeckSpec, theme: str, when: date, plans: list[SlidePlan], margin_x: int, margin_y: int) -> dict:
    return {
        "title": spec.title,
        "theme": theme,
        "date": when.isoformat(),
        "width": spec.width,
        "height": spec.height,
        "safe_margin": {"x": margin_x, "y": margin_y},
        "title_px": plans[0].title_px if plans else 0,
        "body_px": plans[0].body_px if plans else 0,
        "font": report_name(),
        "palette": spec.palette.hex_map(),
        "slides": [
            {
                "title": spec.slides[plan.index].title,
                "align": plan.align,
                "valign": plan.valign,
                "title_px": plan.title_px,
                "body_px": plan.body_px,
                "contrast": round(plan.style.contrast, 2),
                "shadow": plan.style.shadow,
                "text_color": to_hex(plan.style.color),
                "bullet_color": to_hex(plan.style.bullet),
                "rule_color": to_hex(plan.style.rule),
                "emphasis_color": to_hex(plan.style.emphasis),
                "region_color": to_hex(plan.style.region_color),
                "region": {"x": plan.region.x, "y": plan.region.y, "w": plan.region.w, "h": plan.region.h},
                "box": {"x": plan.box.x, "y": plan.box.y, "w": plan.box.w, "h": plan.box.h},
            }
            for plan in plans
        ],
    }


def _write_google_notes(path: Path, title: str) -> Path:
    path.write_text(
        "\n".join(
            [
                "Google Slides",
                "",
                f"The PowerPoint file for \"{title}\" is a standard 16:9 deck: one picture per slide and editable text boxes.",
                "Import it with File > Import slides > Upload, or upload the .pptx to Google Drive and open it with Google Slides.",
                "",
                "Optional Drive API conversion (a .pptx that Google turns into a presentation):",
                "POST https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
                'metadata: {"name": "' + title.replace('"', "") + '", "mimeType": "application/vnd.google-apps.presentation"}',
                "media: the .pptx file as application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "The Drive API has to be enabled on the Google Cloud project, and the call needs an OAuth token with drive.file scope.",
                "",
                "Text is set in Montserrat (Light for body, Bold for titles). Emphasis uses Caveat Brush.",
                "Install those faces to match the PNG. The files and their SIL OFL licences are in fonts/ next to this tool, and a copy is written next to the FreeShow show.",
                "If they are missing, Google Slides substitutes another face and the line breaks can move.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _stem(title: str) -> str:
    cleaned = "".join(char.lower() if char.isalnum() else "-" for char in title).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned or "deck"
