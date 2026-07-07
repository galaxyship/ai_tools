from __future__ import annotations
from pathlib import Path

import fitz

from pdf_drawing_editor.fonts import (
    DEFAULT_FONT_NAME,
    resolve_font_file,
    resolve_font_option,
    validate_text_supported_by_font,
)
from pdf_drawing_editor.models import PageEdits, PdfRect, TextAnnotation, WhiteRectAnnotation

MIN_AUTO_FONT_SIZE = 6.0
FONT_SIZE_STEP = 0.5
TEXTBOX_TOLERANCE = 2.0


class PdfDocumentService:
    """Wraps PyMuPDF for open, preview render, and export."""

    def __init__(self) -> None:
        self._doc: fitz.Document | None = None
        self._path: Path | None = None
        self._page_edits: dict[int, PageEdits] = {}

    @property
    def is_open(self) -> bool:
        return self._doc is not None

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def page_count(self) -> int:
        return len(self._doc) if self._doc else 0

    def open(self, path: str | Path) -> None:
        self.close()
        self._path = Path(path)
        self._doc = fitz.open(self._path)
        self._page_edits = {i: PageEdits() for i in range(len(self._doc))}

    def close(self) -> None:
        if self._doc is not None:
            self._doc.close()
        self._doc = None
        self._path = None
        self._page_edits = {}

    def get_page_edits(self, page_index: int) -> PageEdits:
        return self._page_edits.setdefault(page_index, PageEdits())

    def page_rotation(self, page_index: int) -> int:
        return (self.base_page_rotation(page_index) + self.edit_page_rotation(page_index)) % 360

    def base_page_rotation(self, page_index: int) -> int:
        if not self._doc:
            return 0
        page = self._doc[page_index]
        return int(page.rotation or 0) % 360

    def edit_page_rotation(self, page_index: int) -> int:
        return self.get_page_edits(page_index).extra_rotation % 360

    def rotate_page(self, page_index: int, degrees: int) -> None:
        edits = self.get_page_edits(page_index)
        old_rotation = self.page_rotation(page_index)
        edits.add_rotation(degrees)
        new_rotation = self.page_rotation(page_index)
        if old_rotation == new_rotation:
            return

        page = self._require_page(page_index)
        for white in edits.white_rects:
            white.rect = self._transform_current_rect_between_rotations(
                page, white.rect, old_rotation, new_rotation
            )
        for text in edits.texts:
            text.rect = self._transform_current_rect_between_rotations(
                page, text.rect, old_rotation, new_rotation
            )

    def add_white_rect(self, page_index: int, rect: PdfRect) -> None:
        annotation = WhiteRectAnnotation(rect=rect.normalized())
        self.get_page_edits(page_index).record_white(annotation)

    def add_text(
        self,
        page_index: int,
        rect: PdfRect,
        text: str,
        font_size: float,
        font_name: str = DEFAULT_FONT_NAME,
    ) -> None:
        validate_text_supported_by_font(font_name, text)
        annotation = TextAnnotation(
            rect=rect.normalized(),
            text=text,
            font_size=font_size,
            font_name=font_name,
        )
        self.get_page_edits(page_index).record_text(annotation)

    def can_undo(self, page_index: int) -> bool:
        return self.get_page_edits(page_index).has_undo()

    def undo_last_edit(self, page_index: int) -> bool:
        return self.get_page_edits(page_index).undo_last()

    def native_page_size(self, page_index: int) -> tuple[float, float]:
        page = self._require_page(page_index)
        return page.rect.width, page.rect.height

    def current_page_size(self, page_index: int) -> tuple[float, float]:
        _, bounds = self._page_display_transform(page_index, 1.0)
        return bounds.width, bounds.height

    def render_page(
        self,
        page_index: int,
        zoom: float = 1.0,
    ) -> tuple[bytes, int, int]:
        """Return PNG bytes and pixmap width/height for preview."""
        page = self._require_page(page_index)
        rotation = self.edit_page_rotation(page_index)
        matrix = fitz.Matrix(zoom, zoom).prerotate(rotation)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        return pix.tobytes("png"), pix.width, pix.height

    def pdf_to_display_rect(
        self,
        page_index: int,
        pdf_rect: PdfRect,
        zoom: float,
    ) -> PdfRect:
        return self.page_to_display_rect(page_index, pdf_rect, zoom)

    def page_to_display_rect(
        self,
        page_index: int,
        page_rect: PdfRect,
        zoom: float,
    ) -> PdfRect:
        """Convert current-page coordinates to preview coordinates."""
        return PdfRect(
            page_rect.x0 * zoom,
            page_rect.y0 * zoom,
            page_rect.x1 * zoom,
            page_rect.y1 * zoom,
        ).normalized()

    def display_to_pdf_rect(
        self,
        page_index: int,
        display_rect: PdfRect,
        zoom: float,
    ) -> PdfRect:
        return self.display_to_page_rect(page_index, display_rect, zoom)

    def display_to_page_rect(
        self,
        page_index: int,
        display_rect: PdfRect,
        zoom: float,
    ) -> PdfRect:
        """Convert selection on preview to current-page coordinates."""
        return PdfRect(
            display_rect.x0 / zoom,
            display_rect.y0 / zoom,
            display_rect.x1 / zoom,
            display_rect.y1 / zoom,
        ).normalized()

    def export(self, output_path: str | Path) -> None:
        if not self._doc:
            raise RuntimeError("No document open")
        if self._path is None:
            raise RuntimeError("No source document path")

        doc = fitz.open(self._path)
        try:
            for page_index in range(len(doc)):
                page = doc[page_index]
                edits = self.get_page_edits(page_index)
                base_rotation = int(page.rotation or 0) % 360
                edit_rotation = edits.extra_rotation % 360
                target_rotation = (base_rotation + edit_rotation) % 360
                page.set_rotation(target_rotation)

                for white in edits.white_rects:
                    rect = self._page_rect_to_pdf_rect_for_export(page, white.rect)
                    page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1), overlay=True)

                for text_ann in edits.texts:
                    validate_text_supported_by_font(text_ann.font_name, text_ann.text)
                    font_option = resolve_font_option(text_ann.font_name)
                    font_file = resolve_font_file(text_ann.font_name)
                    font_xref = page.insert_font(
                        fontname=font_option.pdf_name,
                        fontfile=str(font_file),
                    )
                    if font_xref <= 0:
                        raise RuntimeError(
                            f"字体加载失败: {text_ann.font_name} ({font_file})"
                        )
                    rect = self._page_rect_to_pdf_rect_for_export(page, text_ann.rect)
                    self._insert_textbox_with_auto_fit(
                        page=page,
                        rect=rect,
                        text_ann=text_ann,
                        font_pdf_name=font_option.pdf_name,
                        font_file=font_file,
                        rotate=target_rotation,
                    )

            doc.save(output_path, garbage=4, deflate=True)
        finally:
            doc.close()

    def _require_page(self, page_index: int) -> fitz.Page:
        if not self._doc:
            raise RuntimeError("No document open")
        if page_index < 0 or page_index >= len(self._doc):
            raise IndexError(f"Page index out of range: {page_index}")
        return self._doc[page_index]

    def _page_display_transform(
        self,
        page_index: int,
        zoom: float,
    ) -> tuple[fitz.Matrix, fitz.Rect]:
        page = self._require_page(page_index)
        matrix = fitz.Matrix(zoom, zoom).prerotate(self.edit_page_rotation(page_index))
        bounds = page.rect * matrix
        return matrix, bounds

    def _page_rect_to_pdf_rect_for_export(
        self,
        page: fitz.Page,
        page_rect: PdfRect,
    ) -> fitz.Rect:
        rect = fitz.Rect(page_rect.x0, page_rect.y0, page_rect.x1, page_rect.y1)
        return rect * page.derotation_matrix

    def _insert_textbox_with_auto_fit(
        self,
        page: fitz.Page,
        rect: fitz.Rect,
        text_ann: TextAnnotation,
        font_pdf_name: str,
        font_file: Path,
        rotate: int,
    ) -> float:
        fit_rect = self._expand_rect_for_text(rect, rotate, TEXTBOX_TOLERANCE)
        start_size = float(text_ann.font_size)
        font_size = start_size

        while font_size >= MIN_AUTO_FONT_SIZE - 0.001:
            remaining_height = page.insert_textbox(
                fit_rect,
                text_ann.text,
                fontname=font_pdf_name,
                fontfile=str(font_file),
                fontsize=font_size,
                color=(0, 0, 0),
                align=fitz.TEXT_ALIGN_LEFT,
                rotate=rotate,
            )
            if remaining_height >= 0:
                return font_size
            font_size = round(font_size - FONT_SIZE_STEP, 2)

        raise RuntimeError(
            "文字写入失败: 当前字号太大，已尝试自动缩小 "
            f"{start_size:g} -> {MIN_AUTO_FONT_SIZE:g}，仍然放不下。"
            f"字体={text_ann.font_name}, "
            f"文本框={text_ann.rect.width:g}x{text_ann.rect.height:g}。"
            "请增大框选区域、减少文字或手动降低字号。"
        )

    def _expand_rect_for_text(
        self,
        rect: fitz.Rect,
        rotate: int,
        tolerance: float,
    ) -> fitz.Rect:
        expanded = fitz.Rect(rect)
        expanded.x0 -= tolerance
        expanded.y0 -= tolerance
        expanded.x1 += tolerance
        expanded.y1 += tolerance
        return expanded

    def _transform_current_rect_between_rotations(
        self,
        page: fitz.Page,
        rect: PdfRect,
        old_rotation: int,
        new_rotation: int,
    ) -> PdfRect:
        pdf_rect = self._transform_rect_with_page_rotation(
            page,
            rect,
            old_rotation,
            use_derotation=True,
        )
        new_rect = self._transform_rect_with_page_rotation(
            page,
            PdfRect(pdf_rect.x0, pdf_rect.y0, pdf_rect.x1, pdf_rect.y1),
            new_rotation,
            use_derotation=False,
        )
        return PdfRect(new_rect.x0, new_rect.y0, new_rect.x1, new_rect.y1).normalized()

    def _transform_rect_with_page_rotation(
        self,
        page: fitz.Page,
        rect: PdfRect,
        rotation: int,
        use_derotation: bool,
    ) -> fitz.Rect:
        original_rotation = int(page.rotation or 0)
        page.set_rotation(rotation)
        try:
            matrix = page.derotation_matrix if use_derotation else page.rotation_matrix
            return fitz.Rect(rect.x0, rect.y0, rect.x1, rect.y1) * matrix
        finally:
            page.set_rotation(original_rotation)
