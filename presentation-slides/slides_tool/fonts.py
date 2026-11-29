"""Locate the bundled OFL font, then common system fonts."""

from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

_BUNDLED = Path(__file__).resolve().parent.parent / "fonts"
_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

_SYSTEM = {
    "regular": [
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/Library/Fonts/Arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ],
    "bold": [
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        Path("/Library/Fonts/Arial Bold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ],
}


class FontError(RuntimeError):
    """No usable TrueType font was found."""


def font_file(weight: str) -> Path:
    bundled = _BUNDLED / ("SourceSans3-Bold.ttf" if weight == "bold" else "SourceSans3-Regular.ttf")
    if bundled.is_file():
        return bundled
    for candidate in _SYSTEM[weight]:
        if candidate.is_file():
            return candidate
    regular = _BUNDLED / "SourceSans3-Regular.ttf"
    if weight == "bold" and regular.is_file():
        return regular
    raise FontError(
        "No font found. Expected the bundled Source Sans 3 files in fonts/, "
        "or Arial / Liberation Sans / DejaVu Sans on the system."
    )


def load_font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    cached = _CACHE.get(key)
    if cached is None:
        cached = ImageFont.truetype(str(font_file(weight)), size)
        _CACHE[key] = cached
    return cached


def family_name() -> str:
    return load_font("regular", 12).getname()[0]
