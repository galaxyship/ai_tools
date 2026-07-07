from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class ToolMode(Enum):
    SELECT = auto()
    WHITE_RECT = auto()
    TEXT = auto()


@dataclass
class PdfRect:
    x0: float
    y0: float
    x1: float
    y1: float

    def normalized(self) -> PdfRect:
        return PdfRect(
            min(self.x0, self.x1),
            min(self.y0, self.y1),
            max(self.x0, self.x1),
            max(self.y0, self.y1),
        )

    @property
    def width(self) -> float:
        r = self.normalized()
        return r.x1 - r.x0

    @property
    def height(self) -> float:
        r = self.normalized()
        return r.y1 - r.y0


@dataclass
class WhiteRectAnnotation:
    rect: PdfRect


@dataclass
class TextAnnotation:
    rect: PdfRect
    text: str
    font_size: float = 12.0
    font_name: str = "宋体"


@dataclass
class PageEdits:
    extra_rotation: int = 0
    white_rects: list[WhiteRectAnnotation] = field(default_factory=list)
    texts: list[TextAnnotation] = field(default_factory=list)

    def add_rotation(self, degrees: int) -> None:
        self.extra_rotation = (self.extra_rotation + degrees) % 360
