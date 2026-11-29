"""Default slide colours. Every other module reads them from here.

Text is not fixed to one entry. The contrast check picks the palette colour
that reads best on the text region, which is usually white or dark grey.
Bullets, the title rule, and emphasised words use the other entries.
"""

from __future__ import annotations

from dataclasses import dataclass

_NAMES = ("white", "yellow", "tan", "red", "blue", "dark_grey")
# Neutrals win a tie so body text stays white or dark grey.
_TEXT_TIE = ("dark_grey", "white", "blue", "red", "tan", "yellow")
_BULLET = ("yellow", "blue", "red", "tan", "white", "dark_grey")
_RULE = ("blue", "yellow", "red", "tan", "white", "dark_grey")
_EMPHASIS = ("red", "yellow", "blue", "tan", "white", "dark_grey")


@dataclass(frozen=True)
class Palette:
    white: tuple[int, int, int] = (0xFF, 0xFF, 0xFF)
    yellow: tuple[int, int, int] = (0xFD, 0xE4, 0x30)
    tan: tuple[int, int, int] = (0xCE, 0xB8, 0x93)
    red: tuple[int, int, int] = (0xF3, 0x48, 0x3E)
    blue: tuple[int, int, int] = (0x42, 0xA0, 0xD9)
    dark_grey: tuple[int, int, int] = (0x4F, 0x4E, 0x4E)

    def as_dict(self) -> dict[str, tuple[int, int, int]]:
        return {name: getattr(self, name) for name in _NAMES}

    def rgb(self, name: str) -> tuple[int, int, int]:
        key = _normalize_name(name)
        if key not in _NAMES:
            known = ", ".join(_NAMES)
            raise ValueError(f"Unknown palette colour '{name}'. Known names: {known}.")
        return getattr(self, key)

    def values(self) -> set[tuple[int, int, int]]:
        return set(self.as_dict().values())

    def override(self, updates: dict) -> Palette:
        current = self.as_dict()
        for raw_name, raw_value in updates.items():
            key = _normalize_name(str(raw_name))
            if key not in _NAMES:
                known = ", ".join(_NAMES)
                raise ValueError(f"Unknown palette colour '{raw_name}'. Known names: {known}.")
            current[key] = parse_hex(raw_value)
        return Palette(**current)

    def hex_map(self) -> dict[str, str]:
        return {name: to_hex(color) for name, color in self.as_dict().items()}


DEFAULT_PALETTE = Palette()


def parse_hex(value: object) -> tuple[int, int, int]:
    text = str(value).strip().lstrip("#")
    if len(text) != 6:
        raise ValueError(f"Palette colour '{value}' must be a 6-digit hex value such as FDE430.")
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError as exc:
        raise ValueError(f"Palette colour '{value}' must be a 6-digit hex value such as FDE430.") from exc


def to_hex(color: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


def accents_for(palette: Palette, text_color: tuple[int, int, int]) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    """Bullet, title rule, emphasis, and the shadow/outline colour.

    None of the first three is the text colour. The support colour is the
    neutral (white or dark grey) that contrasts with the text.
    """
    by_color = {color: name for name, color in palette.as_dict().items()}
    text_name = by_color.get(text_color, "")

    def pick(order: tuple[str, ...]) -> tuple[int, int, int]:
        for name in order:
            if name != text_name:
                return palette.rgb(name)
        return palette.rgb(order[0])

    text_luminance = _luminance(text_color)
    support = palette.dark_grey if text_luminance > 0.5 else palette.white
    return pick(_BULLET), pick(_RULE), pick(_EMPHASIS), support


def text_rank(name: str) -> int:
    return _TEXT_TIE.index(name) if name in _TEXT_TIE else len(_TEXT_TIE)


def _normalize_name(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


def _luminance(color: tuple[int, int, int]) -> float:
    def channel(value: int) -> float:
        scaled = value / 255
        if scaled <= 0.04045:
            return scaled / 12.92
        return ((scaled + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(color[0]), channel(color[1]), channel(color[2]))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue
