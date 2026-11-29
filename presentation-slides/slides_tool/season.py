"""Season and nearby-holiday themes. Backgrounds drawn from these never include words."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .palette import DEFAULT_PALETTE, Palette


@dataclass(frozen=True)
class Theme:
    name: str
    center: str
    edge: str
    decorations: tuple[str, ...]
    motif: str


# Centres and edges are palette names. The centre is stamped as one flat colour.
# Decorations use the other palette colours and stay outside that field.
THEMES: dict[str, Theme] = {
    "winter": Theme("winter", "white", "dark_grey", ("blue", "white", "yellow"), "snow"),
    "spring": Theme("spring", "white", "dark_grey", ("yellow", "blue", "tan", "red"), "blossom"),
    "summer": Theme("summer", "white", "dark_grey", ("yellow", "blue", "red"), "sun"),
    "autumn": Theme("autumn", "tan", "dark_grey", ("yellow", "red", "tan", "blue"), "leaf"),
    "christmas": Theme("christmas", "white", "dark_grey", ("red", "yellow", "tan", "blue"), "holly"),
    "halloween": Theme("halloween", "tan", "dark_grey", ("yellow", "red", "blue"), "moon"),
    "thanksgiving": Theme("thanksgiving", "tan", "dark_grey", ("yellow", "red", "tan", "blue"), "harvest"),
    "valentine": Theme("valentine", "white", "dark_grey", ("red", "yellow", "tan"), "hearts"),
    "easter": Theme("easter", "white", "dark_grey", ("yellow", "blue", "tan", "red"), "blossom"),
    "new_year": Theme("new_year", "white", "dark_grey", ("yellow", "blue", "white"), "spark"),
    "st_patrick": Theme("st_patrick", "white", "dark_grey", ("yellow", "blue", "tan"), "shamrock"),
}


def resolve_theme(when: date, hemisphere: str = "north", override: str | None = None) -> Theme:
    if override:
        key = override.strip().lower().replace("-", "_").replace(" ", "_")
        if key not in THEMES:
            known = ", ".join(sorted(THEMES))
            raise ValueError(f"Unknown theme '{override}'. Known themes: {known}.")
        return THEMES[key]
    holiday = _holiday(when)
    if holiday:
        return THEMES[holiday]
    return THEMES[_season(when, hemisphere)]


def image_prompt(width: int, height: int, description: str, palette: Palette | None = None) -> str:
    book = palette or DEFAULT_PALETTE
    swatches = ", ".join(f"{name.replace('_', ' ')} {color.upper()}" for name, color in book.hex_map().items())
    subject = description.strip() or "a seasonal theme chosen from the date"
    return (
        f"Create a {width}x{height} pixel 16:9 presentation background. "
        f"Subject: {subject}. "
        "Paint one large perfectly flat single-colour field across the centre, "
        "about 70 percent of the width and height, with no texture, no gradient, "
        "no vignette, and no objects. "
        "Keep every illustration, pattern, and decoration in the outer edges and corners only. "
        "Do not include any words, letters, numbers, logos, or watermarks. "
        "The centre must stay empty so slide text can sit on one colour. "
        f"Use only these colours: {swatches}. "
        "The flat centre is one of those colours, with nothing else mixed into it."
    )


def _season(when: date, hemisphere: str) -> str:
    month = when.month
    if hemisphere == "south":
        month = (month + 5) % 12 + 1
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _holiday(when: date) -> str | None:
    month, day = when.month, when.day
    if (month == 12 and day >= 15 and day <= 26):
        return "christmas"
    if (month == 12 and day >= 31) or (month == 1 and day <= 2):
        return "new_year"
    if month == 2 and 10 <= day <= 16:
        return "valentine"
    if month == 3 and 14 <= day <= 18:
        return "st_patrick"
    thanksgiving = _nth_weekday(when.year, 11, 3, 4)
    if thanksgiving <= when <= thanksgiving + timedelta(days=3):
        return "thanksgiving"
    if (month == 10 and day >= 25) or (month == 11 and day == 1):
        return "halloween"
    easter = _easter(when.year)
    if easter - timedelta(days=2) <= when <= easter:
        return "easter"
    return None


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    return date(year, month, 1 + shift + 7 * (n - 1))


def _easter(year: int) -> date:
    """Anonymous Gregorian algorithm."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)
