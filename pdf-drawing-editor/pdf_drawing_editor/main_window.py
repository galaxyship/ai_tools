from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from pdf_drawing_editor.fonts import (
    available_font_names,
    default_font_name,
    resolve_font_file,
    validate_text_supported_by_font,
)
from pdf_drawing_editor import __version__
from pdf_drawing_editor.models import PdfRect, ToolMode
from pdf_drawing_editor.pdf_canvas import PdfCanvas
from pdf_drawing_editor.pdf_service import PdfDocumentService


class TextInputDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("输入新文字")
        layout = QFormLayout(self)

        self.text_edit = QLineEdit()
        self.font_combo = QComboBox()
        self.font_combo.addItems(available_font_names())
        self.font_combo.setCurrentText(default_font_name())
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 72)
        self.font_size_spin.setValue(12)

        layout.addRow("文字内容", self.text_edit)
        layout.addRow("字体", self.font_combo)
        layout.addRow("字号", self.font_size_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def text(self) -> str:
        return self.text_edit.text()

    def font_size(self) -> float:
        return float(self.font_size_spin.value())

    def font_name(self) -> str:
        return self.font_combo.currentText()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"PDF Drawing Editor v{__version__}")
        self.resize(1100, 800)

        self._service = PdfDocumentService()
        self._current_page = 0
        self._zoom = 1.5

        self._canvas = PdfCanvas()
        self._canvas.selection_finished.connect(self._on_selection_finished)

        scroll_host = QWidget()
        scroll_layout = QVBoxLayout(scroll_host)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.addWidget(self._canvas, alignment=Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(scroll_host)

        self._page_label = QLabel("页码: - / -")
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.addPermanentWidget(self._page_label)

        self._build_menus()
        self._build_toolbar()
        self._update_actions_enabled(False)

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("文件")

        self.open_action = QAction("打开 PDF...", self)
        self.open_action.setToolTip("打开 PDF")
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.triggered.connect(self._open_pdf)
        file_menu.addAction(self.open_action)

        self.export_action = QAction("导出 PDF / 保存副本...", self)
        self.export_action.setToolTip("导出 PDF / 保存副本")
        self.export_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.export_action.triggered.connect(self._export_pdf)
        file_menu.addAction(self.export_action)

        file_menu.addSeparator()
        exit_action = QAction("退出", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        edit_menu = self.menuBar().addMenu("编辑")

        self.undo_action = QAction("撤销", self)
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.undo_action.triggered.connect(self._undo_last_edit)
        self.undo_action.setEnabled(False)
        edit_menu.addAction(self.undo_action)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("工具")
        self.addToolBar(toolbar)

        toolbar.addAction(self.open_action)
        toolbar.addAction(self.export_action)
        toolbar.addSeparator()

        self.prev_action = QAction("上一页", self)
        self.prev_action.triggered.connect(lambda: self._change_page(-1))
        toolbar.addAction(self.prev_action)

        self.next_action = QAction("下一页", self)
        self.next_action.triggered.connect(lambda: self._change_page(1))
        toolbar.addAction(self.next_action)

        toolbar.addSeparator()

        self.rotate_90_action = QAction("旋转 90°", self)
        self.rotate_90_action.setToolTip("顺时针旋转 90°")
        self.rotate_90_action.triggered.connect(lambda: self._rotate_page(90))
        toolbar.addAction(self.rotate_90_action)

        self.rotate_180_action = QAction("旋转 180°", self)
        self.rotate_180_action.triggered.connect(lambda: self._rotate_page(180))
        toolbar.addAction(self.rotate_180_action)

        self.rotate_270_action = QAction("旋转 270°", self)
        self.rotate_270_action.setToolTip("逆时针旋转 90°")
        self.rotate_270_action.triggered.connect(lambda: self._rotate_page(270))
        toolbar.addAction(self.rotate_270_action)

        toolbar.addSeparator()

        self.white_rect_action = QAction("白色覆盖", self)
        self.white_rect_action.setCheckable(True)
        self.white_rect_action.triggered.connect(lambda: self._set_tool(ToolMode.WHITE_RECT))
        toolbar.addAction(self.white_rect_action)

        self.text_action = QAction("添加文字", self)
        self.text_action.setCheckable(True)
        self.text_action.triggered.connect(lambda: self._set_tool(ToolMode.TEXT))
        toolbar.addAction(self.text_action)

        self.select_action = QAction("选择", self)
        self.select_action.setCheckable(True)
        self.select_action.setChecked(True)
        self.select_action.triggered.connect(lambda: self._set_tool(ToolMode.SELECT))
        toolbar.addAction(self.select_action)

        toolbar.addSeparator()

        zoom_out = QPushButton("缩小")
        zoom_out.clicked.connect(lambda: self._change_zoom(-0.25))
        toolbar.addWidget(zoom_out)

        zoom_in = QPushButton("放大")
        zoom_in.clicked.connect(lambda: self._change_zoom(0.25))
        toolbar.addWidget(zoom_in)

    def _update_actions_enabled(self, enabled: bool) -> None:
        for action in (
            self.export_action,
            self.prev_action,
            self.next_action,
            self.rotate_90_action,
            self.rotate_180_action,
            self.rotate_270_action,
            self.white_rect_action,
            self.text_action,
            self.select_action,
        ):
            action.setEnabled(enabled)
        self._update_undo_enabled()

    def _update_undo_enabled(self) -> None:
        if not self._service.is_open:
            self.undo_action.setEnabled(False)
            return
        self.undo_action.setEnabled(self._service.can_undo(self._current_page))

    def _set_tool(self, mode: ToolMode) -> None:
        self.white_rect_action.setChecked(mode == ToolMode.WHITE_RECT)
        self.text_action.setChecked(mode == ToolMode.TEXT)
        self.select_action.setChecked(mode == ToolMode.SELECT)
        self._canvas.set_tool_mode(mode)

        if mode == ToolMode.WHITE_RECT:
            self._status.showMessage("框选区域以添加白色矩形覆盖", 5000)
        elif mode == ToolMode.TEXT:
            self._status.showMessage("框选区域后输入新文字", 5000)
        else:
            self._status.clearMessage()

    def _open_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "打开 PDF",
            "",
            "PDF 文件 (*.pdf)",
        )
        if not path:
            return

        try:
            self._service.open(path)
        except Exception as exc:
            QMessageBox.critical(self, "打开失败", str(exc))
            return

        self._current_page = 0
        self._update_actions_enabled(True)
        self._set_tool(ToolMode.SELECT)
        self._refresh_page()
        self.setWindowTitle(f"PDF Drawing Editor v{__version__} - {Path(path).name}")

    def _export_pdf(self) -> None:
        if not self._service.is_open:
            return

        default_name = "edited.pdf"
        if self._service.path:
            default_name = str(
                self._service.path.with_name(f"{self._service.path.stem}_edited.pdf")
            )

        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出 PDF",
            default_name,
            "PDF 文件 (*.pdf)",
        )
        if not path:
            return
        if self._service.path and Path(path).resolve() == self._service.path.resolve():
            QMessageBox.warning(self, "不能覆盖原文件", "请另存为新的 PDF 文件。")
            return

        try:
            self._service.export(path)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
            return

        self._status.showMessage(f"已导出: {path}", 5000)
        QMessageBox.information(self, "导出成功", f"PDF 已保存到:\n{path}")

    def _change_page(self, delta: int) -> None:
        if not self._service.is_open:
            return
        new_page = self._current_page + delta
        if 0 <= new_page < self._service.page_count:
            self._current_page = new_page
            self._refresh_page()

    def _rotate_page(self, degrees: int) -> None:
        if not self._service.is_open:
            return
        self._service.rotate_page(self._current_page, degrees)
        self._refresh_page()
        self._status.showMessage(f"当前页已旋转 {degrees}°", 3000)

    def _change_zoom(self, delta: float) -> None:
        self._zoom = max(0.5, min(4.0, self._zoom + delta))
        self._refresh_page()

    def _refresh_page(self) -> None:
        if not self._service.is_open:
            self._canvas.clear()
            self._page_label.setText("页码: - / -")
            return

        try:
            png_bytes, _, _ = self._service.render_page(self._current_page, self._zoom)
        except Exception as exc:
            QMessageBox.critical(self, "渲染失败", str(exc))
            return

        self._canvas.set_page_image(png_bytes, 0, 0, self._zoom)

        edits = self._service.get_page_edits(self._current_page)
        white_overlays: list[PdfRect] = []
        text_overlays: list[tuple[PdfRect, str, float, str]] = []
        for white in edits.white_rects:
            white_overlays.append(
                self._service.page_to_display_rect(self._current_page, white.rect, self._zoom)
            )
        for text_ann in edits.texts:
            display_rect = self._service.page_to_display_rect(
                self._current_page, text_ann.rect, self._zoom
            )
            text_overlays.append(
                (display_rect, text_ann.text, text_ann.font_size, text_ann.font_name)
            )
        self._canvas.set_overlays(white_overlays, text_overlays)
        self._update_undo_enabled()

        total = self._service.page_count
        rotation = self._service.page_rotation(self._current_page)
        base_rotation = self._service.base_page_rotation(self._current_page)
        edit_rotation = self._service.edit_page_rotation(self._current_page)
        self._page_label.setText(
            f"页码: {self._current_page + 1} / {total}  |  原始: {base_rotation}°  |  编辑: {edit_rotation}°  |  导出: {rotation}°  |  缩放: {int(self._zoom * 100)}%"
        )

    def _on_selection_finished(self, display_rect: PdfRect) -> None:
        if not self._service.is_open:
            return

        page_rect = self._service.display_to_page_rect(
            self._current_page,
            display_rect,
            self._zoom,
        )

        if self._canvas.tool_mode == ToolMode.WHITE_RECT:
            self._service.add_white_rect(self._current_page, page_rect)
            self._refresh_page()
            self._status.showMessage("已添加白色覆盖", 3000)
            return

        if self._canvas.tool_mode == ToolMode.TEXT:
            dialog = TextInputDialog(self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            text = dialog.text().strip()
            if not text:
                return
            try:
                resolve_font_file(dialog.font_name())
                validate_text_supported_by_font(dialog.font_name(), text)
            except Exception as exc:
                QMessageBox.critical(self, "字体不可用", str(exc))
                return
            self._service.add_text(
                self._current_page,
                page_rect,
                text,
                dialog.font_size(),
                dialog.font_name(),
            )
            self._refresh_page()
            self._status.showMessage("已添加文字", 3000)

    def _undo_last_edit(self) -> None:
        if not self._service.is_open:
            return
        if not self._service.undo_last_edit(self._current_page):
            self._status.showMessage("当前页没有可撤销的操作", 3000)
            return
        self._refresh_page()
        self._status.showMessage("已撤销上一步操作", 3000)
