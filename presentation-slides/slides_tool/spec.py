"""Load a deck from JSON, YAML, or Markdown."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import yaml

from .model import DeckSpec, SlideSpec
from .palette import DEFAULT_PALETTE

_SLIDE_KEYS = ("notes", "background", "background_prompt", "group")


class DeckError(ValueError):
    """The deck file is missing or not usable."""


def load_deck(path: str | Path) -> DeckSpec:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise DeckError(f"Deck file not found: {source}")
    text = source.read_text(encoding="utf-8")
    suffix = source.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        raw = yaml.safe_load(text)
    elif suffix == ".json":
        raw = json.loads(text)
    elif suffix in {".md", ".markdown"}:
        raw = _parse_markdown(text)
    else:
        raise DeckError(f"Unsupported deck type '{suffix}'. Use .json, .yaml, .yml, or .md.")
    if not isinstance(raw, dict):
        raise DeckError("Deck file must be an object with a slides list.")
    deck = _deck_from_mapping(raw, source)
    _resolve_backgrounds(deck, source.parent)
    return deck


def _deck_from_mapping(raw: dict, source: Path) -> DeckSpec:
    slides_raw = raw.get("slides")
    if not isinstance(slides_raw, list) or not slides_raw:
        raise DeckError("Deck needs a non-empty 'slides' list.")
    slides = [_slide_from_mapping(item, index) for index, item in enumerate(slides_raw, start=1)]
    width = int(raw.get("width") or 1920)
    height = int(raw.get("height") or 1080)
    if raw.get("width") and not raw.get("height"):
        height = round(width * 9 / 16)
    elif raw.get("height") and not raw.get("width"):
        width = round(height * 16 / 9)
    if width < 320 or height < 180:
        raise DeckError("Canvas must be at least 320 by 180 pixels.")
    hemisphere = str(raw.get("hemisphere") or "north").strip().lower()
    if hemisphere not in {"north", "south"}:
        raise DeckError("hemisphere must be 'north' or 'south'.")
    return DeckSpec(
        title=str(raw.get("title") or source.stem).strip() or source.stem,
        slides=slides,
        width=width,
        height=height,
        when=_as_date(raw.get("date")),
        hemisphere=hemisphere,
        theme=_optional_str(raw.get("theme")),
        background=_optional_str(raw.get("background") or raw.get("background_image")),
        background_prompt=_optional_str(raw.get("background_prompt")),
        author=str(raw.get("author") or "").strip(),
        source=str(source),
        palette=_palette(raw.get("palette")),
    )


def _slide_from_mapping(item: object, index: int) -> SlideSpec:
    if isinstance(item, str):
        item = {"title": item}
    if not isinstance(item, dict):
        raise DeckError(f"Slide {index} must be an object or a title string.")
    title = str(item.get("title") or "").strip()
    points = _as_str_list(item.get("points") if item.get("points") is not None else item.get("bullets"))
    paragraphs = _as_str_list(item.get("paragraphs"))
    body = item.get("body")
    if isinstance(body, str) and body.strip():
        paragraphs.extend(line.strip() for line in body.splitlines() if line.strip())
    elif isinstance(body, list):
        paragraphs.extend(_as_str_list(body))
    notes = str(item.get("notes") or "").strip()
    if not title and not points and not paragraphs:
        raise DeckError(f"Slide {index} has no title or text.")
    return SlideSpec(
        title=title,
        points=points,
        paragraphs=paragraphs,
        notes=notes,
        background=_optional_str(item.get("background") or item.get("background_image")),
        background_prompt=_optional_str(item.get("background_prompt")),
        group=_optional_str(item.get("group")),
        title_style=str(item.get("title_style") or item.get("title_font") or "bold"),
    )


def _parse_markdown(text: str) -> dict:
    raw: dict = {}
    body = text.lstrip()
    if body.startswith("---"):
        end = body.find("\n---", 3)
        if end == -1:
            raise DeckError("Markdown front matter is missing its closing '---'.")
        loaded = yaml.safe_load(body[3:end]) or {}
        if not isinstance(loaded, dict):
            raise DeckError("Markdown front matter must be a mapping.")
        raw.update(loaded)
        body = body[end + 4 :]
    slides: list[dict] = []
    current: dict | None = None
    for line in body.splitlines():
        if line.startswith("# "):
            current = {"title": line[2:].strip(), "points": [], "paragraphs": []}
            slides.append(current)
            continue
        if current is None:
            if line.strip():
                raise DeckError("Markdown slides must start with a '# Title' heading.")
            continue
        stripped = line.strip()
        if not stripped:
            continue
        key, value = _directive(stripped)
        if key == "notes":
            current["notes"] = (current.get("notes", "") + " " + value).strip()
        elif key:
            current[key] = value
        elif stripped.startswith(("- ", "* ")):
            current["points"].append(stripped[2:].strip())
        else:
            current["paragraphs"].append(stripped)
    if not slides:
        raise DeckError("Markdown deck has no '# Title' slides.")
    raw["slides"] = slides
    return raw


def _directive(line: str) -> tuple[str, str]:
    lower = line.lower()
    for key in _SLIDE_KEYS:
        prefix = key + ":"
        if lower.startswith(prefix):
            return key, line.split(":", 1)[1].strip()
    return "", ""


def _as_str_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    raise DeckError("Points and paragraphs must be a string or a list of strings.")


def _palette(value: object):
    if value is None:
        return DEFAULT_PALETTE
    if not isinstance(value, dict):
        raise DeckError("palette must be a mapping of colour names to hex values.")
    try:
        return DEFAULT_PALETTE.override(value)
    except ValueError as exc:
        raise DeckError(str(exc)) from exc


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _as_date(value: object) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise DeckError(f"Could not read date '{value}'. Use YYYY-MM-DD.") from exc


def _resolve_backgrounds(deck: DeckSpec, base: Path) -> None:
    deck.background = _resolve_path(deck.background, base)
    for slide in deck.slides:
        slide.background = _resolve_path(slide.background, base)


def _resolve_path(value: str | None, base: Path) -> str | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = (base / path).resolve()
    return str(path)
