"""Deck specification and layout records."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .palette import DEFAULT_PALETTE, Palette


@dataclass
class SlideSpec:
    title: str = ""
    points: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    notes: str = ""
    background: str | None = None
    background_prompt: str | None = None
    group: str | None = None
    title_style: str = "bold"

    def body_lines(self) -> list[tuple[str, bool]]:
        """Return (text, is_bullet) in reading order."""
        rows: list[tuple[str, bool]] = [(point, True) for point in self.points]
        rows.extend((paragraph, False) for paragraph in self.paragraphs)
        return rows

    @property
    def has_title(self) -> bool:
        return bool(self.title.strip())

    @property
    def has_body(self) -> bool:
        return any(text.strip() for text, _ in self.body_lines())


@dataclass
class DeckSpec:
    title: str
    slides: list[SlideSpec]
    width: int = 1920
    height: int = 1080
    when: date | None = None
    hemisphere: str = "north"
    theme: str | None = None
    background: str | None = None
    background_prompt: str | None = None
    author: str = ""
    source: str = ""
    palette: Palette = field(default_factory=lambda: DEFAULT_PALETTE)


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


@dataclass(frozen=True)
class TextStyle:
    color: tuple[int, int, int]
    contrast: float
    shadow: str  # always "none"; text has no shadow, outline, or glow
    region_color: tuple[int, int, int]
    bullet: tuple[int, int, int]
    rule: tuple[int, int, int]
    emphasis: tuple[int, int, int]
    support: tuple[int, int, int]


@dataclass
class InkLine:
    text: str
    x: int
    y: int
    width: int
    height: int
    role: str
    font_px: int
    weight: str = "light"
    # (text, kind) where kind is "text", "bullet", or "emphasis".
    runs: list[tuple[str, str]] = field(default_factory=list)

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass
class SlidePlan:
    index: int
    region: Rect
    box: Rect
    align: str
    valign: str
    style: TextStyle
    title_px: int
    body_px: int
    lines: list[InkLine] = field(default_factory=list)
    rule: Rect | None = None

    def lines_for(self, role: str) -> list[InkLine]:
        return [line for line in self.lines if line.role == role]
