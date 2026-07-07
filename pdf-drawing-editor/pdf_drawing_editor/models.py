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
    _edit_history: list[tuple[str, WhiteRectAnnotation | TextAnnotation]] = field(
        default_factory=list
    )

    def add_rotation(self, degrees: int) -> None:
        self.extra_rotation = (self.extra_rotation + degrees) % 360

    def record_white(self, annotation: WhiteRectAnnotation) -> None:
        self.white_rects.append(annotation)
        self._edit_history.append(("white", annotation))

    def record_text(self, annotation: TextAnnotation) -> None:
        self.texts.append(annotation)
        self._edit_history.append(("text", annotation))

    def undo_last(self) -> bool:
        if not self._edit_history:
            return False
        kind, annotation = self._edit_history.pop()
        if kind == "white":
            self.white_rects.remove(annotation)
        else:
            self.texts.remove(annotation)
        return True

    def has_undo(self) -> bool:
        return bool(self._edit_history)
