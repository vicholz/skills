"""Bundled type.

Proxima Nova is a commercial face and cannot be shipped here. Montserrat
(SIL OFL) is the stand-in: a geometric grotesque with the same weight range
(Thin through Black). Body copy uses Light. Titles use Bold. SemiBold is
available when a slide asks for it. Thin, Light, and Regular are the quiet
weights. ExtraBold and Black are only used when a slide asks for them.

Opulent is not published under an open licence we can bundle. Caveat Brush
(SIL OFL) is the accent face: a brush script with a swift painted stroke,
used for a slide title when `title_style` is `brush`, and for `*emphasis*`.

Tracking is 25/1000 em on every glyph. Line spacing is twice the font size.
"""

from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

TRACKING_EM = 0.025
LINE_HEIGHT_EM = 2

_BUNDLED = Path(__file__).resolve().parent.parent / "fonts"
_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

_FILES = {
    "thin": "Montserrat-Thin.ttf",
    "light": "Montserrat-Light.ttf",
    "regular": "Montserrat-Regular.ttf",
    "semibold": "Montserrat-SemiBold.ttf",
    "bold": "Montserrat-Bold.ttf",
    "extrabold": "Montserrat-ExtraBold.ttf",
    "black": "Montserrat-Black.ttf",
    "brush": "CaveatBrush-Regular.ttf",
}

_FACE = {
    "thin": "Montserrat Thin",
    "light": "Montserrat Light",
    "regular": "Montserrat",
    "semibold": "Montserrat SemiBold",
    "bold": "Montserrat Bold",
    "extrabold": "Montserrat ExtraBold",
    "black": "Montserrat Black",
    "brush": "Caveat Brush",
}

_CSS_WEIGHT = {
    "thin": "100",
    "light": "300",
    "regular": "400",
    "semibold": "600",
    "bold": "700",
    "extrabold": "800",
    "black": "900",
    "brush": "400",
}

_TITLE_WEIGHTS = {"thin", "light", "regular", "semibold", "bold", "extrabold", "black", "brush"}


class FontError(RuntimeError):
    """No usable TrueType font was found."""


def font_file(weight: str) -> Path:
    name = _FILES.get(weight, _FILES["regular"])
    bundled = _BUNDLED / name
    if bundled.is_file():
        return bundled
    raise FontError(f"Missing bundled font for '{weight}' at {bundled}.")


def load_font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    cached = _CACHE.get(key)
    if cached is None:
        cached = ImageFont.truetype(str(font_file(weight)), size)
        _CACHE[key] = cached
    return cached


def face_name(weight: str) -> str:
    return _FACE.get(weight, _FACE["regular"])


def office_face(weight: str) -> tuple[str, bool]:
    """Family name and bold bit that PowerPoint and LibreOffice resolve.

    The bold file's family is ``Montserrat`` with style Bold (its full name
    ``Montserrat Bold`` is not a family). The bold bit selects that face.
    Light, Thin, SemiBold, ExtraBold, and Black are separate families.
    """
    if weight == "bold":
        return ("Montserrat", True)
    return (face_name(weight), False)


# LibreOffice and PowerPoint paint the cap about this far below Pillow.
OFFICE_CAP_NUDGE_EM = 0.05


def glyph_pad(weight: str, size: int) -> int:
    """Space above the em box inside the 2× line box.

    The PNG centres the glyphs in that box. Office apps sit the baseline one
    ascent below the top of the text box, so the box has to start this far
    below the line's top for the two to share a baseline.
    """
    font = load_font(weight, size)
    ascent, descent = font.getmetrics()
    return max(0, (line_box(size) - ascent - descent) // 2)


def office_top_shift(weight: str, size: int) -> int:
    """How far below the PNG line top an office text box should start."""
    return glyph_pad(weight, size) - int(round(size * OFFICE_CAP_NUDGE_EM))


def css_weight(weight: str) -> str:
    return _CSS_WEIGHT.get(weight, "400")


def report_name() -> str:
    """Face names written into layout reports and import notes."""
    return "Montserrat, Caveat Brush"


def family_name(weight: str = "regular") -> str:
    if weight == "brush":
        return "Caveat Brush"
    return "Montserrat"


def freeshow_face(weight: str, kind: str = "text") -> tuple[str, str]:
    """Family and font-weight for a FreeShow text style.

    ``loadLocalFont`` registers ``FontFace(name, file, {weight})`` using the
    file's OS/2 weight (``fonts.ts``). Slide text is a CSS style string
    (``TextboxLines.svelte``), the same shape as ``font-family:Arial`` in
    ``createData.ts``. Every Montserrat file is registered as the family
    ``Montserrat``; ``font-weight`` selects Light (300) or Bold (700).
    """
    if kind == "emphasis" or weight == "brush":
        return "Caveat Brush", "400"
    return "Montserrat", css_weight(weight)


def freeshow_family_css(family: str) -> str:
    """Quote a family only when it contains a space, matching FreeShow's own shows."""
    if " " in family or "'" in family:
        return f"'{family}'"
    return family


def title_weight(style: str | None) -> str:
    name = (style or "bold").strip().lower().replace("-", "").replace(" ", "")
    aliases = {"semibold": "semibold", "extrabold": "extrabold", "extrablack": "black"}
    name = aliases.get(name, name)
    if name in _TITLE_WEIGHTS:
        return name
    if name in {"script", "opulent"}:
        return "brush"
    return "bold"


def body_weight() -> str:
    return "light"


def tracked_width(font: ImageFont.FreeTypeFont, text: str) -> float:
    """Advance width including 25/1000 em tracking between characters."""
    if not text:
        return 0.0
    size = int(getattr(font, "size", 0) or 0)
    return float(font.getlength(text)) + max(0, len(text) - 1) * size * TRACKING_EM


def line_box(size: int) -> int:
    """Line box height. Leading is twice the font size."""
    return size * LINE_HEIGHT_EM


def letter_spacing_css() -> str:
    return "0.025em"


def line_height_px(size: int) -> int:
    return size * LINE_HEIGHT_EM
