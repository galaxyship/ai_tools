from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from pdf_drawing_editor.models import PdfRect, ToolMode


class PdfCanvas(QWidget):
    """Displays a PDF page preview and handles box selection."""

    selection_finished = Signal(PdfRect)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._tool_mode = ToolMode.SELECT
        self._zoom = 1.0
        self._white_rects: list[PdfRect] = []
        self._text_items: list[tuple[PdfRect, str, float, str]] = []
        self._selecting = False
        self._start_point = QPoint()
        self._current_point = QPoint()
        self.setMinimumSize(400, 300)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @property
    def tool_mode(self) -> ToolMode:
        return self._tool_mode

    def set_overlays(
        self,
        white_rects: list[PdfRect],
        text_items: list[tuple[PdfRect, str, float, str]],
    ) -> None:
        self._white_rects = white_rects
        self._text_items = text_items
        self.update()

    def set_tool_mode(self, mode: ToolMode) -> None:
        self._tool_mode = mode
        if mode == ToolMode.SELECT:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def set_page_image(self, png_bytes: bytes, width: int, height: int, zoom: float = 1.0) -> None:
        self._zoom = zoom
        image = QImage.fromData(png_bytes, "PNG")
        if image.isNull():
            self._pixmap = None
        else:
            self._pixmap = QPixmap.fromImage(image)
        self._selecting = False
        self.updateGeometry()
        self.update()

    def clear(self) -> None:
        self._pixmap = None
        self._selecting = False
        self.update()

    def sizeHint(self):
        if self._pixmap is not None:
            return self._pixmap.size()
        return super().sizeHint()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.darkGray)

        if self._pixmap is None:
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "打开 PDF 后在此预览")
            return

        x = (self.width() - self._pixmap.width()) // 2
        y = (self.height() - self._pixmap.height()) // 2
        painter.drawPixmap(x, y, self._pixmap)

        for rect in self._white_rects:
            painter.fillRect(
                int(rect.x0) + x,
                int(rect.y0) + y,
                int(rect.width),
                int(rect.height),
                Qt.GlobalColor.white,
            )

        for rect, text, font_size, font_name in self._text_items:
            painter.fillRect(
                int(rect.x0) + x,
                int(rect.y0) + y,
                int(rect.width),
                int(rect.height),
                Qt.GlobalColor.white,
            )
            font = painter.font()
            font.setFamily(font_name)
            font.setPointSizeF(font_size * self._zoom / 1.5)
            painter.setFont(font)
            painter.setPen(Qt.GlobalColor.black)
            painter.drawText(
                int(rect.x0) + x + 2,
                int(rect.y0) + y + int(font_size * self._zoom / 1.5),
                text,
            )

        if self._selecting and self._tool_mode != ToolMode.SELECT:
            rect = self._selection_rect().translated(x, y)
            pen = QPen(Qt.GlobalColor.red, 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(rect)

    def _page_offset(self) -> QPoint:
        if self._pixmap is None:
            return QPoint(0, 0)
        return QPoint(
            (self.width() - self._pixmap.width()) // 2,
            (self.height() - self._pixmap.height()) // 2,
        )

    def _selection_rect(self) -> QRect:
        return QRect(self._start_point, self._current_point).normalized()

    def _to_page_coords(self, point: QPoint) -> QPoint:
        offset = self._page_offset()
        return point - offset

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._pixmap is None:
            return
        if self._tool_mode == ToolMode.SELECT:
            return

        page_point = self._to_page_coords(event.position().toPoint())
        if not self._pixmap.rect().contains(page_point):
            return

        self._selecting = True
        self._start_point = page_point
        self._current_point = page_point
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._selecting:
            return
        page_point = self._to_page_coords(event.position().toPoint())
        self._current_point = page_point
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or not self._selecting:
            return

        self._selecting = False
        rect = self._selection_rect()
        self.update()

        if rect.width() < 4 or rect.height() < 4:
            return

        pdf_rect = PdfRect(
            float(rect.left()),
            float(rect.top()),
            float(rect.right()),
            float(rect.bottom()),
        )
        self.selection_finished.emit(pdf_rect)
